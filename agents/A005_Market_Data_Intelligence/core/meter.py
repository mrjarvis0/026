"""Turbulence meter: how wide were the last 24 hours against this coin's own past, and how often did a
big move follow hours like that?

It is the plain 24 h-range rule that no model in research/ beat, with its record attached. It measures
size only: nothing here says up or down. Candles are (open_ms, high, low, close), closed, oldest first."""
from __future__ import annotations

import asyncio
import json
import logging
import time
import urllib.parse
import urllib.request
from bisect import bisect_left
from typing import Callable, Sequence

from .feed import _pause
from .symbols import pair

log = logging.getLogger("a005.meter")

HOUR_MS = 3_600_000
DAY_MS = 86_400_000
LOOKBACK_H = 24
AHEAD_H = 4
HISTORY_H = 730 * 24
MIN_HOURS = 90 * 24
MIN_LEVEL_DAYS = 20  # fewer separate days than this at a level: no frequency, only the level
STALE_MS = 75 * 60_000  # past this after a close, the next candle is overdue
LEVELS = ("calm", "normal", "high", "very high")
CUTS = (0.50, 0.80, 0.95)

URL = "https://data-api.binance.vision/api/v3/klines?symbol={}&interval=1h&limit=1000&startTime={}"
RETRY_S = 60.0

Candle = tuple[int, float, float, float]


def ranges(c: Sequence[Candle]) -> list[float | None]:
    """High / low - 1 over the 24 hours ending with each candle; None unless all 24 are there."""
    out: list[float | None] = []
    for i, (t, _, _, _) in enumerate(c):
        j = i - LOOKBACK_H + 1
        if j < 0 or t - c[j][0] != (LOOKBACK_H - 1) * HOUR_MS:
            out.append(None)
            continue
        window = c[j:i + 1]
        low = min(x[2] for x in window)
        out.append(max(x[1] for x in window) / low - 1 if low > 0 else None)
    return out


def followed(c: Sequence[Candle], move: float) -> list[bool | None]:
    """Did price touch +/- `move` from this close within the next 4 hours? None = not (fully) seen."""
    out: list[bool | None] = []
    for i, (t, _, _, close) in enumerate(c):
        k = i + AHEAD_H
        if k >= len(c) or c[k][0] - t != AHEAD_H * HOUR_MS or close <= 0:
            out.append(None)
            continue
        ahead = c[i + 1:k + 1]
        out.append(max(x[1] for x in ahead) >= close * (1 + move) or min(x[2] for x in ahead) <= close * (1 - move))
    return out


def calibrate(c: Sequence[Candle], move: float) -> dict | None:
    """Cut points of the 24 h range and, per level, hours / days seen and how many were followed by a
    big move. Only hours whose outcome is known count. None below 90 days."""
    seen = [(t, r, f) for (t, *_), r, f in zip(c, ranges(c), followed(c, move)) if r is not None and f is not None]
    if len(seen) < MIN_HOURS:
        return None
    ordered = sorted(r for _, r, _ in seen)
    cuts = [ordered[int(q * len(ordered))] for q in CUTS]
    levels = {name: {"hours": 0, "followed": 0, "days": set()} for name in LEVELS}
    for t, r, f in seen:
        row = levels[level(r, cuts)]
        row["hours"] += 1
        row["followed"] += f
        row["days"].add(t // DAY_MS)
    for row in levels.values():
        row["days"] = len(row["days"])
    return {"cuts": cuts, "ordered": ordered, "levels": levels,
            "any": sum(f for *_, f in seen) / len(seen), "history_days": len(seen) // 24}


def level(value: float, cuts: Sequence[float]) -> str:
    return LEVELS[sum(value > cut for cut in cuts)]


def read(c: Sequence[Candle], now_ms: int, move_pct: float) -> dict | None:
    """The meter for the last closed candle, or None (too little history, a hole, or out of date)."""
    closed = [x for x in c if x[0] + HOUR_MS <= now_ms][-(HISTORY_H + LOOKBACK_H):]
    if not closed or now_ms - (closed[-1][0] + HOUR_MS) > STALE_MS:
        return None
    value = ranges(closed[-LOOKBACK_H:])[-1]
    past = calibrate(closed, move_pct / 100)
    if value is None or past is None:
        return None
    name = level(value, past["cuts"])
    row = past["levels"][name]
    enough = row["days"] >= MIN_LEVEL_DAYS
    return {
        "level": name,
        "range_24h_pct": round(value * 100, 3),
        "above_pct": round(bisect_left(past["ordered"], value) / len(past["ordered"]) * 100, 1),
        "move_pct": move_pct,
        "ahead_h": AHEAD_H,
        "followed_pct": round(row["followed"] / row["hours"] * 100, 1) if enough else None,
        "any_hour_pct": round(past["any"] * 100, 1),
        "hours": row["hours"],
        "days": row["days"],
        "history_days": past["history_days"],
        "as_of_ms": closed[-1][0] + HOUR_MS,
    }


def fetch_klines(symbol: str, start_ms: int) -> list:
    with urllib.request.urlopen(URL.format(urllib.parse.quote(symbol), start_ms), timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def update(have: list[Candle], symbol: str, now_ms: int, fetch: Callable[[str, int], list]) -> list[Candle]:
    """`have` plus every candle closed since, paged; at most the history the meter uses."""
    out = list(have)
    while True:
        start = out[-1][0] + HOUR_MS if out else now_ms - (HISTORY_H + LOOKBACK_H) * HOUR_MS
        page = fetch(symbol, start)
        new = [(int(k[0]), float(k[2]), float(k[3]), float(k[4])) for k in page
               if int(k[0]) >= start and int(k[0]) + HOUR_MS <= now_ms]
        out += new
        if len(page) < 1000 or not new:
            return out[-(HISTORY_H + LOOKBACK_H):]


async def run_meter(state, stop: asyncio.Event, move_pct: float, *,
                    fetch: Callable[[str, int], list] = fetch_klines, clock=time.time) -> None:
    """Keep `meter` on each full-tier coin: history once, then only after another hour has closed.
    One task per coin, so a coin still reading its history does not hold back the others."""
    have: dict[str, list[Candle]] = {}
    again: dict[str, float] = {}  # not before this time (seconds)
    busy: dict[str, asyncio.Task] = {}

    async def one(sym: str, now: float) -> None:
        try:
            def work(now_ms=int(now * 1000)):
                got = update(have.get(sym, []), pair(sym).upper(), now_ms, fetch)
                return got, read(got, now_ms, move_pct)

            have[sym], got = await asyncio.to_thread(work)
        except Exception as e:
            log.warning("candles for %s unavailable: %r", sym, e)
            again[sym] = now + RETRY_S
            return
        # next: shortly after the candle now open has closed
        current = int(now * 1000) // HOUR_MS * HOUR_MS
        late = not have[sym] or have[sym][-1][0] < current - HOUR_MS
        again[sym] = now + RETRY_S if late else (current + HOUR_MS) / 1000 + 5
        target = state.symbols.get(sym)
        if target is not None:
            target.meter = got

    try:
        while not stop.is_set():
            for sym in list(state.symbols):
                now = clock()
                if (sym not in busy or busy[sym].done()) and now >= again.get(sym, 0.0):
                    busy[sym] = asyncio.create_task(one(sym, now))
            for gone in [s for s in busy if s not in state.symbols and busy[s].done()]:
                del busy[gone]
                have.pop(gone, None)
                again.pop(gone, None)
            await _pause(stop, 1.0, asyncio.sleep)
    finally:
        for task in busy.values():
            task.cancel()
        await asyncio.gather(*busy.values(), return_exceptions=True)
