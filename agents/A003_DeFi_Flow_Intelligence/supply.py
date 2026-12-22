"""Stablecoin supply (D003, DeFiLlama, keyless) for the app's Home: how many USD-pegged stablecoins exist and how that changed.
A mint is not a purchase and a burn is not a sale: this is a measurement of supply, never of where money went."""
from __future__ import annotations

import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

from agents.A003_DeFi_Flow_Intelligence.sensors import defillama


def _usd(asset: dict, key: str):
    v = (asset.get(key) or {}).get("peggedUSD")
    return float(v) if isinstance(v, (int, float)) else None


def snapshot(parsed: dict, now: float) -> dict:
    """Totals over assets pegged to the dollar. The change counts only assets that have both numbers, so a coin DeFiLlama just
    started tracking cannot show up as money that arrived today."""
    assets = [a for a in parsed.get("peggedAssets", []) if isinstance(a, dict) and a.get("pegType") == "peggedUSD" and _usd(a, "circulating") is not None]
    if not assets:
        raise ValueError("no USD-pegged stablecoins in the answer")

    def change(prev_key: str):
        both = [(a, _usd(a, "circulating"), _usd(a, prev_key)) for a in assets]
        both = [(a, c, p) for a, c, p in both if p is not None]
        return [(a, c - p) for a, c, p in both]

    d1, d7 = change("circulatingPrevDay"), change("circulatingPrevWeek")
    movers = sorted(d1, key=lambda x: x[1])
    pick = lambda lst: [{"symbol": a.get("symbol"), "change24hUsd": round(v)} for a, v in lst]  # noqa: E731
    return {"schema": 1, "asOf": datetime.fromtimestamp(now, timezone.utc).isoformat(timespec="seconds"),
            "source": {"id": "D003", "name": "DeFiLlama stablecoins", "note": "USD-pegged stablecoins DeFiLlama tracks. Supply only: a mint is not a purchase and says nothing about where money went."},
            "assets": len(assets), "totalUsd": round(sum(_usd(a, "circulating") for a in assets)),
            "change24hUsd": round(sum(v for _, v in d1)) if d1 else None, "change7dUsd": round(sum(v for _, v in d7)) if d7 else None,
            "assetsInChange24h": len(d1), "topMinted": pick(movers[::-1][:3]), "topBurned": pick(movers[:3])}


def run(root, fetcher=None, now: float | None = None) -> dict:
    now = time.time() if now is None else now
    _, parsed, _ = defillama.stablecoins(fetcher)
    out = snapshot(parsed, now)
    path = Path(root) / "data" / "home" / "stablecoin.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
    os.replace(tmp, path)
    return out
