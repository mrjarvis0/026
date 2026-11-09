"""Validation (layer: validation). Bad rows are dropped loudly and counted; odd-but-real rows are FLAGGED.

Real DeFiLlama data (probed 2026-11-08): 286 of 1702 aave-v3 rows carry negative token balances
(adapter netting). They are kept with a `negative_balance` flag so detectors can skip those steps
instead of silently losing the day or inventing flow.
"""
from __future__ import annotations

import math
from datetime import datetime


class PayloadError(ValueError):
    pass


def _finite(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def valid_protocol_rows(payload: object) -> tuple[list[tuple[int, dict, dict, frozenset]], int]:
    """From /protocol/{slug} return ([(ts, qty_by_sym, usd_by_sym, flags)], dropped_count).
    Needs both `tokens` (quantities) and `tokensInUsd`; otherwise flow cannot be derived."""
    if not isinstance(payload, dict) or "tokens" not in payload or "tokensInUsd" not in payload:
        raise PayloadError("per-token quantity and USD series missing: flow cannot be derived")
    usd_by_date = {r.get("date"): r.get("tokens") for r in payload["tokensInUsd"] if isinstance(r, dict)}
    rows, dropped = [], 0
    for r in payload["tokens"]:
        ts, qty = (r.get("date"), r.get("tokens")) if isinstance(r, dict) else (None, None)
        usd = usd_by_date.get(ts)
        if not isinstance(ts, int) or not isinstance(qty, dict) or not isinstance(usd, dict):
            dropped += 1
            continue
        vals = list(qty.values()) + list(usd.values())
        if not all(_finite(v) for v in vals):
            dropped += 1
            continue
        flags = frozenset({"negative_balance"}) if any(v < 0 for v in vals) else frozenset()
        rows.append((ts, qty, usd, flags))
    rows.sort(key=lambda t: t[0])
    return rows, dropped


def valid_yield_chart(payload: object) -> tuple[list[tuple[int, float]], int]:
    """From yields /chart/{pool} return ([(ts, tvlUsd)], dropped_count)."""
    data = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(data, list):
        raise PayloadError("yield chart has no data list")
    rows, dropped = [], 0
    for r in data:
        try:
            ts = int(datetime.fromisoformat(str(r["timestamp"]).replace("Z", "+00:00")).timestamp())
            tvl = r["tvlUsd"]
        except (KeyError, TypeError, ValueError):
            dropped += 1
            continue
        if not _finite(tvl) or tvl < 0:
            dropped += 1
            continue
        rows.append((ts, float(tvl)))
    rows.sort()
    return rows, dropped
