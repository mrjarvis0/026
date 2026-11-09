"""Backtest dataset (layer: evaluation). Real DeFiLlama history -> compact per-protocol flow series.

A series row is (ts, flow_ratio, tvl_prev, dTVL_ratio) for every USABLE daily step (same filter as the detector:
~1 day apart, neither row flagged). Cached under memory/backtest/ (git-ignored) so the 30 MB payloads are
downloaded once. Labels come from DeFiLlama /hacks (D007): events are real incidents, not synthetic.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from agents.A003_DeFi_Flow_Intelligence.core.decompose import decompose
from agents.A003_DeFi_Flow_Intelligence.detectors.common import daily_steps
from agents.A003_DeFi_Flow_Intelligence.ingestion.raw import save_raw
from agents.A003_DeFi_Flow_Intelligence.normalization import normalize
from agents.A003_DeFi_Flow_Intelligence.sensors import defillama

CACHE = Path(__file__).resolve().parents[1] / "memory" / "backtest"
MIN_HACK_USD = 1_000_000
EXCLUDE_CATEGORIES = {"CEX", "Chain"}


def _load(name: str):
    p = CACHE / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def _save(name: str, obj) -> None:
    CACHE.mkdir(parents=True, exist_ok=True)
    (CACHE / name).write_text(json.dumps(obj), encoding="utf-8")


def index(refresh: bool = False) -> tuple[list[dict], list[dict]]:
    """(hacks, protocols) from DeFiLlama, cached. Raw bodies are also kept with provenance."""
    hacks, protos = (None, None) if refresh else (_load("hacks.json"), _load("protocols.json"))
    if hacks is None:
        body, hacks, prov = defillama.hacks()
        save_raw(body, prov)
        _save("hacks.json", hacks)
    if protos is None:
        body, protos, prov = defillama.protocols()
        save_raw(body, prov)
        protos = [{k: p.get(k) for k in ("id", "slug", "name", "category", "tvl", "chains")} for p in protos]
        _save("protocols.json", protos)
    return hacks, protos


def labelled_events(hacks, protos) -> list[dict]:
    """Hacks that map to a listed protocol and exceed MIN_HACK_USD. One row per (slug, date)."""
    by_id = {str(p["id"]): p for p in protos if p.get("slug")}
    out, seen = [], set()
    for h in hacks:
        pid = h.get("defillamaId")
        p = by_id.get(str(pid)) if pid is not None else None
        amt = h.get("amount") or 0
        if not p or not isinstance(amt, (int, float)) or amt < MIN_HACK_USD or not isinstance(h.get("date"), int):
            continue
        key = (p["slug"], h["date"])
        if key in seen:
            continue
        seen.add(key)
        out.append({"slug": p["slug"], "date": h["date"], "amount": amt, "name": h.get("name"),
                    "technique": h.get("technique")})
    return sorted(out, key=lambda e: e["date"])


def controls(protos, n: int, skip: set[str]) -> list[str]:
    ranked = sorted((p for p in protos if p.get("slug") and p.get("category") not in EXCLUDE_CATEGORIES
                     and isinstance(p.get("tvl"), (int, float)) and p["slug"] not in skip),
                    key=lambda p: -p["tvl"])
    return [p["slug"] for p in ranked[:n]]


def series(slug: str, refresh: bool = False) -> list[list] | None:
    """[[ts, flow_ratio, tvl_prev], ...] for usable daily steps. None if the protocol cannot yield flow."""
    cached = None if refresh else _load(f"series_{slug}.json")
    if cached is not None:
        return cached or None
    try:
        body, payload, prov = defillama.protocol(slug)
        save_raw(body, prov)
        snaps, _ = normalize.protocol_snapshots(slug, payload, prov)
    except Exception:
        _save(f"series_{slug}.json", [])          # remember: not derivable (no per-token quantities)
        return None
    rows = []
    for a, b in daily_steps(snaps):
        d = decompose(a, b)
        if d["flow_ratio"] is not None:
            rows.append([b.ts, d["flow_ratio"], d["tvl_prev"], d["dTVL"] / d["tvl_prev"] if d["tvl_prev"] else None])
    _save(f"series_{slug}.json", rows)
    return rows or None


def day_utc(ts: int) -> str:
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%d")
