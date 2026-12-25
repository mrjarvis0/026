"""How crowded is a perpetual, measured against this coin's own past: funding, the 24 h change of open interest, and the
long/short ratio of all accounts.

A rank, never a forecast: "higher than on 97 % of the past" is arithmetic; what followed such hours is in
research/positioning/REPORT.md. Series are (ms, value), oldest first. The live code and the study use the same functions.
"""
from __future__ import annotations

import asyncio
import json
import logging
import time
import urllib.parse
import urllib.request
from typing import Callable, Sequence

from .feed import _pause

log = logging.getLogger("a005.crowding")

HOUR_MS = 3_600_000
DAY_MS = 24 * HOUR_MS
EXTREME_PCT = 95.0
FUNDING_DAYS, STATS_DAYS = 90, 30  # Binance's list of open interest and ratio ends after 30 days
MIN_FUNDING_DAYS, MIN_STATS_DAYS = 30, 20
FUNDING_LATE_MS = 9 * HOUR_MS      # paid every 8 h or more often
STATS_LATE_MS = 5 * HOUR_MS        # one value every 2 h, published some minutes late
READING_STALE_MS = 3 * HOUR_MS     # refreshed every hour; older than this it is not shown
REFRESH_S, RETRY_S = 3600.0, 300.0

REST = "https://fapi.binance.com"
Series = Sequence[tuple[int, float]]


def rank(past: Sequence[float], value: float) -> tuple[float, float, float]:
    """Percent of `past` below `value`, percent above it, and the rank with equal values counted half."""
    below = sum(x < value for x in past) * 100 / len(past)
    above = sum(x > value for x in past) * 100 / len(past)
    return below, above, below + (100 - below - above) / 2


def _judge(series: Series, now_ms: int, days: int, min_days: int, late_ms: int) -> dict | None:
    """The newest value against those of the `days` before it; None = too short a past, or out of date."""
    seen = [x for x in series if x[0] <= now_ms]
    if not seen or now_ms - seen[-1][0] > late_ms:
        return None
    at, value = seen[-1]
    past = [x for x in seen[:-1] if x[0] >= at - days * DAY_MS]
    if not past or at - past[0][0] < min_days * DAY_MS:
        return None
    below, above, middle = rank([v for _, v in past], value)
    state = "high" if below >= EXTREME_PCT else "low" if above >= EXTREME_PCT else "usual"
    return {"value": round(value, 6), "above_pct": round(middle, 1), "state": state,
            "days": round((at - past[0][0]) / DAY_MS), "samples": len(past), "at_ms": at}


def per_8h(paid: Series) -> list[tuple[int, float]]:
    """Funding in percent per 8 hours: coins are charged every 8, 4 or 1 hours, and that changes."""
    out = []
    for i, (t, rate) in enumerate(paid):
        gap = t - paid[i - 1][0] if i else paid[1][0] - t if len(paid) > 1 else 8 * HOUR_MS
        hours = min(max(round(gap / HOUR_MS), 1), 8)  # a longer gap is a hole in the list, not a slower charge
        out.append((t, rate * 100 * 8 / hours))
    return out


def change_24h(oi: Series) -> list[tuple[int, float]]:
    """Percent change against exactly 24 h before; a time without that partner is left out."""
    have = dict(oi)
    return [(t, (v / have[t - DAY_MS] - 1) * 100) for t, v in oi if have.get(t - DAY_MS)]


def read_funding(paid: Series, now_ms: int) -> dict | None:
    return _judge(per_8h(paid), now_ms, FUNDING_DAYS, MIN_FUNDING_DAYS, FUNDING_LATE_MS)


def _entered(series: Series, now_ms: int) -> int | None:
    """When the present `high` began; None when an earlier one ended less than 24 h before it (one story, told already)."""
    def high(i: int) -> bool:
        got = _judge(series[:i + 1], series[i][0], STATS_DAYS, MIN_STATS_DAYS, 0)
        return got is not None and got["state"] == "high"
    i = max(k for k, (t, _) in enumerate(series) if t <= now_ms)
    while i > 0 and high(i - 1):
        i -= 1
    began = series[i][0]
    return None if any(high(k) for k in range(i - 1, -1, -1) if began - series[k][0] < DAY_MS) else began


def read_oi(oi: Series, now_ms: int) -> dict | None:
    """The 24 h change of open interest. `high` is the one state with a measured sequel (research/positioning): `entered_ms`."""
    changes = change_24h(oi)
    if not oi or not changes or changes[-1][0] != max((t for t, _ in oi if t <= now_ms), default=None):
        return None  # the newest value has no partner 24 h before: an older change must not stand in for it
    got = _judge(changes, now_ms, STATS_DAYS, MIN_STATS_DAYS, STATS_LATE_MS)
    return got and {**got, "entered_ms": _entered(changes, now_ms) if got["state"] == "high" else None}


def read_long_short(ratio: Series, now_ms: int) -> dict | None:
    return _judge(ratio, now_ms, STATS_DAYS, MIN_STATS_DAYS, STATS_LATE_MS)


def _get(path: str, **params):
    with urllib.request.urlopen(f"{REST}{path}?{urllib.parse.urlencode(params)}", timeout=20) as r:
        return json.loads(r.read().decode("utf-8"))


def fetch_history(contract: str) -> dict[str, list[tuple[int, float]]]:
    """The three public lists of one contract: 30 days every 2 h, and the latest funding payments."""
    two_hourly = {"symbol": contract, "period": "2h", "limit": 500}
    return {
        "funding": [(int(r["fundingTime"]), float(r["fundingRate"]))
                    for r in _get("/fapi/v1/fundingRate", symbol=contract, limit=1000)],
        "oi": [(int(r["timestamp"]), float(r["sumOpenInterest"])) for r in _get("/futures/data/openInterestHist", **two_hourly)],
        "long_short": [(int(r["timestamp"]), float(r["longShortRatio"]))
                       for r in _get("/futures/data/globalLongShortAccountRatio", **two_hourly)],
    }


def read(history: dict, now_ms: int) -> dict:
    return {"as_of_ms": now_ms, "funding": read_funding(history["funding"], now_ms),
            "oi_change": read_oi(history["oi"], now_ms), "long_short": read_long_short(history["long_short"], now_ms)}


async def run_crowding(state, stop: asyncio.Event, *, fetch: Callable[[str], dict] = fetch_history,
                       clock=time.time, gap_s: float = 1.0) -> None:
    """Keep `crowding` on every perpetual of `state` (a FuturesState): one coin at a time, each once an hour."""
    again: dict[str, float] = {}  # contract -> not before this time (seconds)
    while not stop.is_set():
        for sym, row in list(state.rows.items()):
            if stop.is_set():
                break
            if clock() < again.get(row.contract, 0.0):
                continue
            again[row.contract] = clock() + REFRESH_S
            try:
                got = read(await asyncio.to_thread(fetch, row.contract), int(clock() * 1000))
            except Exception as e:
                log.warning("crowding of %s unavailable: %r", sym, e)
                again[row.contract] = clock() + RETRY_S
                continue
            row.crowding = got
            await _pause(stop, gap_s, asyncio.sleep)
        again = {k: t for k, t in again.items() if any(r.contract == k for r in state.rows.values())}
        await _pause(stop, 0.05 if gap_s == 0 else 1.0, asyncio.sleep)
