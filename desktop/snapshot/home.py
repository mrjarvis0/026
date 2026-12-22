"""Home screen facts that live in agent stores (the rest of Home comes straight from A005's live.json). Read-only, never counts or scans a big table."""
from __future__ import annotations

import json
import sqlite3
import statistics
import time
from datetime import datetime, timezone
from pathlib import Path

A003 = "agents/A003_DeFi_Flow_Intelligence/memory/a003.db"
A001 = "agents/A001_Blockchain_Intelligence/data/a001.db"


def iso(ts: float) -> str:
    return datetime.fromtimestamp(ts, timezone.utc).isoformat()


def _ro(root: Path, rel: str) -> sqlite3.Connection:
    p = root / rel
    if not p.is_file():
        raise FileNotFoundError(f"{p.name} not found")
    con = sqlite3.connect(f"{p.resolve().as_uri()}?mode=ro", uri=True, timeout=2)
    deadline = time.time() + 5
    con.set_progress_handler(lambda: 1 if time.time() > deadline else 0, 1000)
    return con


def _pegs(root: Path) -> dict:
    con = _ro(root, A003)
    try:
        rows = con.execute("SELECT asset, ts, price FROM peg ORDER BY rowid DESC LIMIT 300").fetchall()
    finally:
        con.close()
    newest: dict[str, int] = {}
    for asset, ts, _ in rows:
        newest[asset] = max(newest.get(asset, 0), ts)
    assets = []
    for asset, ts in sorted(newest.items()):
        prices = [p for a, t, p in rows if a == asset and t == ts and p]
        if prices:
            m = statistics.median(prices)
            assets.append({"asset": asset, "price": m, "venues": len(prices), "bps": (m - 1) * 1e4})
    return {"ok": True, "newest": iso(max(newest.values())) if newest else None, "assets": assets, "error": None}


def _whales(root: Path, now: float) -> dict:
    con = _ro(root, A001)
    try:
        rows = con.execute("SELECT hour_start, chain, inflow_value, outflow_value FROM exchange_flow_hourly ORDER BY rowid DESC LIMIT 400").fetchall()
    finally:
        con.close()
    parse = lambda s: datetime.fromisoformat(s).timestamp()  # noqa: E731
    newest = max((parse(h) for h, *_ in rows), default=None)
    recent = [(i, o) for h, c, i, o in rows if c == "ethereum" and now - 86400 <= parse(h) <= now + 3600]
    day = {"rows": len(recent), "netOutflowEth": sum(int(o) - int(i) for i, o in recent) / 1e18} if recent else None
    return {"ok": True, "newest": iso(newest) if newest else None, "last24h": day, "incomplete": True, "error": None}


FEEDS = {"flow": "flow.json", "topTraders": "toptraders.json", "stablecoin": "stablecoin.json"}  # written by A009 (flow, top traders) and A003 (supply)


def _feed(root: Path, name: str) -> dict:
    """A collector's file passed through as is. The app computes ages from its own `asOf`, so a stalled collector shows as old, not as missing."""
    p = root / "data" / "home" / name
    if not p.is_file():
        return {"ok": False, "error": f"{name} not found: its collector has not run yet"}
    try:
        return {"ok": True, "data": json.loads(p.read_text(encoding="utf-8")), "error": None}
    except (OSError, ValueError) as exc:
        return {"ok": False, "error": f"{name} unreadable: {type(exc).__name__}"}


def snapshot(root, now: float) -> dict:
    root = Path(root)
    out = {"asOf": iso(now)}
    for key, name in FEEDS.items():
        out[key] = _feed(root, name)
    for key, read in (("pegs", lambda: _pegs(root)), ("whales", lambda: _whales(root, now))):
        try:
            out[key] = read()
        except (OSError, ValueError, TypeError, sqlite3.Error) as exc:
            out[key] = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
    return out
