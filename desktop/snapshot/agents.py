"""Agents screen data, read-only: one row per registered agent from its manifest plus file times.

Never counts rows in a database: count(*) on a001.db took over 90 s on this laptop's disk.
Age is the newest file the agent wrote; it shows the agent ran, not that its numbers are right.
"""
from __future__ import annotations

import os
import re
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path

import yaml

DAY = 86400
SKIP_DIRS = {"__pycache__", "tests", "node_modules", ".pytest_cache", ".ruff_cache"}
MAX_FILES = 20000  # per agent: a runaway data folder must not stall the screen
# Where an agent writes besides agents/<dir>/data and agents/<dir>/memory (relative to the repo root)
EXTRA_DATA = {"A005": ["data/market"], "A006": ["data/macro"], "A007": ["data/processed/a007.db"], "A013": ["data/arb"]}
TOOL_WORDS = {
    "rpc.call": "reads chain data", "http.get": "reads public web pages", "store.read": "reads its own store",
    "brain.query": "asks the shared brain", "brain.write": "writes to the brain",
}
SOURCE_WORDS = {"rpc.call": "chain RPC", "http.get": "public web data"}
STAGES = [("ingestion", "Ingestion", ("ingestion", "sensors")), ("validation", "Validation", ("validation",)),
          ("normalization", "Normalization", ("normalization",))]


def age_text(s: float) -> str:  # same wording as desktop/app/lib/age.js
    if s < 60:
        return f"{round(s)} s"
    if s < 3600:
        return f"{round(s / 60)} min"
    if s < DAY:
        return f"{round(s / 3600)} h"
    return re.sub(r"\.0$", "", f"{s / DAY:.1f}") + " d"


def led(age_s: float | None) -> str:
    if age_s is None:
        return "hollow"
    return "green" if age_s < DAY else "amber" if age_s <= 3 * DAY else "red"


def newest(paths: list[Path]) -> tuple[float, Path] | None:
    """Newest file under the given files/folders. Uses scandir so Windows gives each mtime with the listing (no extra disk read per file)."""
    best, seen, stack = None, 0, []
    for p in paths:
        if p.is_file():
            m = p.stat().st_mtime
            best = (m, p) if best is None or m > best[0] else best
        elif p.is_dir():
            stack.append(p)
    while stack and seen <= MAX_FILES:
        try:
            with os.scandir(stack.pop()) as it:
                for e in it:
                    if e.is_dir(follow_symlinks=False):
                        if e.name not in SKIP_DIRS:
                            stack.append(e.path)
                        continue
                    seen += 1
                    m = e.stat().st_mtime
                    if best is None or m > best[0]:
                        best = (m, Path(e.path))
        except OSError:
            continue
    return best


def size_text(n: int) -> str:
    return f"{n / 1048576:.0f} MB" if n >= 1048576 else f"{max(1, round(n / 1024))} KB"


def _load_manifest(root: Path, entry: dict) -> tuple[dict, str | None]:
    path = root / str(entry.get("manifest") or Path(str(entry.get("dir", ""))) / "agent.yaml")
    if not path.is_file():
        return {}, "manifest not found"
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (yaml.YAMLError, OSError, UnicodeDecodeError) as exc:
        return {}, f"manifest unreadable: {str(exc).splitlines()[0] if str(exc) else type(exc).__name__}"
    return (data, None) if isinstance(data, dict) else ({}, "manifest unreadable: not a mapping")


def _detectors(manifest: dict) -> list[dict]:
    ev = manifest.get("evidence")
    raw = ev.get("detectors") if isinstance(ev, dict) else None
    out = []
    for d in raw if isinstance(raw, list) else []:
        d = d if isinstance(d, dict) else {"id": str(d)}
        out.append({"id": str(d.get("id", "?")), "maturity": str(d.get("maturity", "unknown")), "ceiling": d.get("ceiling"),
                    "validatedFor": d.get("validated_for") or [], "note": str(d.get("note", ""))})
    return out


def _names(value) -> list[str]:
    return [str(v.get("name") if isinstance(v, dict) else v) for v in value] if isinstance(value, list) else []


def a001_block_age(db: Path, now: float) -> dict | None:
    """Age of the newest canonical block per chain among the last 500 stored (the honest freshness of A001). None when it cannot be read in 3 s."""
    try:
        con = sqlite3.connect(f"{db.resolve().as_uri()}?mode=ro", uri=True, timeout=2)
    except sqlite3.Error:
        return None
    deadline = time.time() + 3
    con.set_progress_handler(lambda: 1 if time.time() > deadline else 0, 1000)
    try:
        # The last 500 blocks stored (rowid order = a b-tree edge read, instant). DISTINCT/GROUP BY over the whole table took 8-30 s on this disk.
        rows = con.execute("SELECT chain, MAX(timestamp) FROM (SELECT chain, timestamp FROM blocks WHERE canonical = 1 ORDER BY rowid DESC LIMIT 500) GROUP BY chain").fetchall()
    except sqlite3.Error:
        return None
    finally:
        con.close()
    by = []
    for chain, ts in rows:
        if isinstance(ts, str):
            try:
                ts = datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp()
            except ValueError:
                continue
        if isinstance(ts, (int, float)):
            by.append({"chain": chain, "ageS": max(0, round(now - ts))})
    return {"newestBlockAgeS": min(b["ageS"] for b in by), "byChain": by} if by else None


def _path_boxes(agent_dir: Path, manifest: dict, dets: list[dict], newest_file, chain, now: float) -> list[dict]:
    tools = _names(manifest.get("tools"))
    sources = [SOURCE_WORDS.get(t, t) for t in tools if t in SOURCE_WORDS]
    boxes = [{"id": "sources", "label": "Sources", "detail": ", ".join(sources) or "none declared", "facts": [], "dashed": not sources}]
    for bid, label, folders in STAGES:
        found = next((f for f in folders if (agent_dir / f).is_dir()), None)
        boxes.append({"id": bid, "label": label, "detail": f"folder: {found}" if found else "no folder found", "facts": [], "dashed": not found})
    if newest_file:
        m, f = newest_file
        facts = [size_text(f.stat().st_size)] if f.exists() else []
        if chain:
            facts.append(f"newest block {age_text(chain['newestBlockAgeS'])} old")
        facts.append(f"written {age_text(max(0, now - m))} ago")
        boxes.append({"id": "store", "label": "Store", "detail": f.name, "facts": facts, "dashed": False})
    else:
        boxes.append({"id": "store", "label": "Store", "detail": "no data file", "facts": [], "dashed": True})
    v = sum(1 for d in dets if d["maturity"] == "validated")
    ceilings = [d["ceiling"] for d in dets if isinstance(d.get("ceiling"), (int, float))]
    boxes.append({"id": "detectors", "label": "Detectors", "dashed": not dets,
                  "detail": "none declared" if not dets else f"{len(dets)}, {v} validated" if v else f"{len(dets)}, all muted",
                  "facts": [] if not dets else [f"{v} may alert"] + ([f"ceiling {max(ceilings):.2f}"] if ceilings else [])})
    writes = _names((manifest.get("memory") or {}).get("writes")) if isinstance(manifest.get("memory"), dict) else []
    boxes.append({"id": "bus", "label": "Bus and brain", "detail": ", ".join(writes) or "writes nothing declared", "facts": ["declared, not seen live"], "dashed": False})
    return boxes


def _empty_folders(root: Path, registered: set[str]) -> list[dict]:
    out = []
    base = root / "agents"
    for d in sorted(base.iterdir()) if base.is_dir() else []:
        m = re.match(r"^([AT]\d{2,3})_(.+)$", d.name)
        if not d.is_dir() or not m or m.group(1) in registered:
            continue
        name = re.sub(r"_?Intelligence$", "", m.group(2)).replace("_", " ").strip()
        out.append({"id": m.group(1), "name": name})
    return out


def snapshot(root: Path, now: float) -> dict:
    reg = yaml.safe_load((root / "config" / "agents" / "registry.yaml").read_text(encoding="utf-8")) or {}
    rows = []
    for aid, entry in (reg.get("agents") or {}).items():
        entry = entry if isinstance(entry, dict) else {}
        manifest, error = _load_manifest(root, entry)
        agent_dir = root / str(entry.get("dir", f"agents/{aid}"))
        dets = _detectors(manifest)
        places = [agent_dir / "data", agent_dir / "memory"] + [root / p for p in EXTRA_DATA.get(aid, [])]
        found = newest(places)
        if found and re.search(r"-(shm|wal|journal)$", found[1].name):  # SQLite sidecar: its time counts as a write, but the store is the database itself
            db = found[1].with_name(re.sub(r"-(shm|wal|journal)$", "", found[1].name))
            found = (found[0], db) if db.is_file() else found
        age = max(0, now - found[0]) if found else None
        chain = a001_block_age(agent_dir / "data" / "a001.db", now) if aid == "A001" else None
        fresh = chain["newestBlockAgeS"] if chain else age  # A001: the newest block, not the file time, which overstates freshness
        trust = manifest.get("trust")
        inv = manifest.get("invariants") if isinstance(manifest.get("invariants"), dict) else {}
        mem = manifest.get("memory") if isinstance(manifest.get("memory"), dict) else {}
        row = {
            "id": aid, "name": entry.get("name", aid), "group": "trading" if aid.startswith("T") else "intelligence",
            "status": str(manifest.get("status", entry.get("status", "unknown"))),
            "role": " ".join(str(manifest.get("role", "")).split()),
            "trust": trust.get("level") if isinstance(trust, dict) else trust if trust is not None else entry.get("trust"),
            "kernelWired": bool(entry.get("kernel_wired")), "executionEnabled": inv.get("execution_enabled") is True,
            "tools": [{"name": t, "words": TOOL_WORDS.get(t, "declared tool")} for t in _names(manifest.get("tools"))],
            "memory": {"reads": _names(mem.get("reads")), "writes": _names(mem.get("writes"))},
            "requiresApproval": _names((trust or {}).get("requires_approval")) if isinstance(trust, dict) else [],
            "detectors": dets, "dataAgeS": round(age) if age is not None else None,
            "freshAgeS": round(fresh) if fresh is not None else None, "led": led(fresh),
            "newestFile": str(found[1].relative_to(root)).replace("\\", "/") if found and found[1].is_relative_to(root) else None,
            "chain": chain,
            "path": _path_boxes(agent_dir, manifest, dets, found, chain, now),
        }
        if error:
            row["error"] = error
        rows.append(row)
    empty = _empty_folders(root, {r["id"] for r in rows})
    return {
        "asOf": datetime.fromtimestamp(now, timezone.utc).isoformat(),
        "registered": rows, "empty": empty,
        "summary": {
            "registered": len(rows), "empty": len(empty),
            "detectors": sum(len(r["detectors"]) for r in rows),
            "validated": sum(1 for r in rows for d in r["detectors"] if d["maturity"] == "validated"),
            "wroteLastDay": [r["id"] for r in rows if r["dataAgeS"] is not None and r["dataAgeS"] < DAY],
            "orderCode": [r["id"] for r in rows if r["executionEnabled"]],
        },
    }
