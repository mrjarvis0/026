"""Binance futures top-trader positions (`topLongShortPositionRatio`): the share of the biggest accounts' open positions that are long.
A proxy for "smart money": Binance says who the top traders are, nobody can check it, and it has no measured error rate."""
from __future__ import annotations

from datetime import datetime, timezone


def parse(rows) -> dict | None:
    """rows: oldest first, one per hour. Returns {longPct, prevLongPct, ts} or None when empty/garbled."""
    try:
        pts = [(int(r["timestamp"]), float(r["longAccount"]) * 100) for r in rows]
    except (KeyError, TypeError, ValueError):
        return None
    if not pts:
        return None
    ts, last = pts[-1]
    return {"longPct": round(last, 2), "prevLongPct": round(pts[0][1], 2), "ts": datetime.fromtimestamp(ts / 1000, timezone.utc).isoformat()}


def aggregate(coins: list[dict], top_n: int = 20, min_coins: int = 5) -> dict:
    """Plain mean of the top-n coins' long share (by the universe rank). Fewer than min_coins with data: no number."""
    pool = [c["longPct"] for c in coins if c["rank"] <= top_n and c.get("longPct") is not None]
    return {"longPct": round(sum(pool) / len(pool), 1) if len(pool) >= min_coins else None, "coins": len(pool),
            "basis": f"plain mean of the top {top_n} coins' top-trader long position share, last hour"}
