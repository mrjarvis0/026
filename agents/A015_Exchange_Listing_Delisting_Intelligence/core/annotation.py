"""A015's own measured context for an event, and the check of whether liquidity explains the size of it.

Everything here is description of what A015 measured (``core/outcomes.py``), shown beside an event so a
reader does not need a borrowed number. It is never a forecast, and it exists only for an (event, exchange)
with enough coins **and** separate occasions; elsewhere the answer is None, not a guess.
"""
from __future__ import annotations

import random
from statistics import median, quantiles

from . import outcomes

MIN_SAMPLES = outcomes.MIN_SAMPLES
MIN_OCCASIONS = outcomes.MIN_OCCASIONS
MIN_WITH_VOLUME = 20
PERMUTATIONS = 4000
ALPHA = 0.05
BOOTSTRAPS = 2000
MIN_ANNOUNCEMENTS_FOR_RELATION = 8     # resampling fewer than this says nothing about the whole


def _group(event_type: str, exchange: str, data: dict, horizon: str = "24h") -> list[dict]:
    return [s for s in data.values()
            if s.get("event_type") == event_type and s.get("exchange") == exchange and s.get("source") == "backfill"
            and (s.get("returns") or {}).get(horizon) is not None]


def context_for(event_type: str, exchange: str, data: dict | None = None) -> dict | None:
    """Median and range of the move after this kind of event on this exchange, from A015's own backfill."""
    data = outcomes.load() if data is None else data
    rows = _group(event_type, exchange, data)
    occasions = {s.get("at", "")[:16] for s in rows}
    if len(rows) < MIN_SAMPLES or len(occasions) < MIN_OCCASIONS:
        return None

    def values(horizon: str) -> list[float]:
        return [s["returns"][horizon] for s in rows if s["returns"].get(horizon) is not None]

    day = values("24h")
    q = quantiles(day, n=4) if len(day) >= 2 else [day[0]] * 3
    span = sorted(s["at"][:10] for s in rows)
    return {
        "n": len(rows), "occasions": len(occasions),
        "median_1h_pct": round(median(values("1h")), 1) if values("1h") else None,
        "median_24h_pct": round(median(day), 1),
        "p25_24h_pct": round(q[0], 1), "p75_24h_pct": round(q[2], 1),
        "median_7d_pct": round(median(values("7d")), 1) if values("7d") else None,
        "down_share_24h": round(sum(v < 0 for v in day) / len(day), 2),
        "basis": (f"A015's own backfill of {exchange} {event_type} notices, {span[0]} to {span[-1]}, measured from "
                  + ("the first tradable price (5 minutes after trading opened)" if event_type == "LISTING_ANNOUNCED"
                     else "the announcement time") + "; description of the past, not a forecast"),
    }


def _ranks(values: list[float]) -> list[float]:
    order = sorted(range(len(values)), key=values.__getitem__)
    ranks = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        for k in range(i, j + 1):
            ranks[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return ranks


def spearman(xs: list[float], ys: list[float]) -> float | None:
    """Rank correlation; None when one side does not vary."""
    if len(xs) != len(ys) or len(xs) < 3 or len(set(xs)) < 2 or len(set(ys)) < 2:
        return None
    rx, ry = _ranks(xs), _ranks(ys)
    mx, my = sum(rx) / len(rx), sum(ry) / len(ry)
    cov = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    var = (sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry)) ** 0.5
    return cov / var if var else None


def liquidity_relation(event_type: str, exchange: str, data: dict | None = None, seed: int = 1) -> dict | None:
    """Does the 24 h move depend on how much the coin traded the day before? Rank correlation with a
    permutation test: ``distinguishable_from_none`` is only True when shuffling the moves almost never gives
    a relation this strong. None when fewer than ``MIN_WITH_VOLUME`` coins have a volume."""
    data = outcomes.load() if data is None else data
    rows = [s for s in _group(event_type, exchange, data) if s.get("volume_prev_24h_usd")]
    if len(rows) < MIN_WITH_VOLUME:
        return None
    volume = [float(s["volume_prev_24h_usd"]) for s in rows]
    move = [float(s["returns"]["24h"]) for s in rows]
    rho = spearman(volume, move)
    if rho is None:
        return None
    rng, ys, beyond = random.Random(seed), move[:], 0
    for _ in range(PERMUTATIONS):
        rng.shuffle(ys)
        shuffled = spearman(volume, ys)
        beyond += shuffled is not None and abs(shuffled) >= abs(rho)
    p = (beyond + 1) / (PERMUTATIONS + 1)
    # the permutation test treats every coin as independent; coins named in one announcement are not, so the
    # claim must also survive resampling whole announcements
    groups: dict[str, list[int]] = {}
    for i, s in enumerate(rows):
        groups.setdefault(s.get("at", "")[:16], []).append(i)
    keys, boot = list(groups), []
    for _ in range(BOOTSTRAPS):
        picked = [i for k in rng.choices(keys, k=len(keys)) for i in groups[k]]
        r = spearman([volume[i] for i in picked], [move[i] for i in picked])
        if r is not None:
            boot.append(r)
    boot.sort()
    lo, hi = (boot[int(0.025 * len(boot))], boot[int(0.975 * len(boot)) - 1]) if len(boot) >= 100 else (None, None)
    clustered_ok = (lo is not None and len(groups) >= MIN_ANNOUNCEMENTS_FOR_RELATION and (lo > 0 or hi < 0))
    order = sorted(range(len(rows)), key=volume.__getitem__)
    third = len(order) // 3
    buckets = {}
    for name, ids in (("least traded", order[:third]), ("middle", order[third:2 * third]),
                      ("most traded", order[2 * third:])):
        buckets[name] = {"n": len(ids), "median_24h_pct": round(median(move[i] for i in ids), 1),
                         "volume_usd_median": round(median(volume[i] for i in ids))}
    return {"n": len(rows), "occasions": len(groups), "rho": round(rho, 3), "p": round(p, 4),
            "rho_ci_by_announcement": [round(lo, 2), round(hi, 2)] if lo is not None else None,
            "distinguishable_from_none": p < ALPHA and clustered_ok, "buckets": buckets}
