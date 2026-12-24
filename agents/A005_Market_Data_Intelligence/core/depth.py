"""Where the large resting orders are, for full-tier coins: a 1000-level REST book polled every 20 s
(the 20-level stream covers almost no price range). Resting orders can be pulled at any moment: this
reports what was there at `age_ms`, not support or resistance."""
from __future__ import annotations

import asyncio
import json
import logging
import time
import urllib.parse
import urllib.request
from typing import Callable

from .feed import _pause
from .symbols import pair

log = logging.getLogger("a005.depth")

DEPTH_URL = "https://data-api.binance.vision/api/v3/depth?symbol={}&limit=1000"  # ~64 KB for BTC
EVERY_S = 20.0
STALE_MS = 45_000
BANDS = (("0_2pct", 0.2), ("1pct", 1.0))
LARGEST = 3


def fetch_depth(symbol: str) -> dict:
    with urllib.request.urlopen(DEPTH_URL.format(urllib.parse.quote(symbol)), timeout=20) as r:
        return json.loads(r.read().decode("utf-8"))


def profile(book: dict) -> dict | None:
    """Largest levels per side and the USD resting within fixed distances of mid. A band the book
    does not reach is None (unknown), never a smaller sum."""
    sides = {k: [(float(p), float(q)) for p, q in book[k]] for k in ("bids", "asks")}
    if not sides["bids"] or not sides["asks"] or sides["asks"][0][0] < sides["bids"][0][0]:
        return None
    mid = (sides["bids"][0][0] + sides["asks"][0][0]) / 2
    out: dict = {}
    for key, one in (("bids", "bid"), ("asks", "ask")):
        levels = [(price, price * qty, (price - mid) / mid * 100) for price, qty in sides[key]]
        covered = abs(levels[-1][2])
        out[f"covered_{one}_pct"] = covered
        out[f"largest_{key}"] = [{"price": price, "usd": round(usd, 2), "distance_pct": dist}
                                 for price, usd, dist in sorted(levels, key=lambda x: -x[1])[:LARGEST]]
        for name, band in BANDS:
            out[f"{one}_usd_{name}"] = (
                round(sum(usd for _, usd, dist in levels if abs(dist) <= band), 2) if covered >= band else None)
    return out


async def run_depth(state, stop: asyncio.Event, *, fetch: Callable[[str], dict] = fetch_depth,
                    clock=time.time) -> None:
    polled: dict[str, float] = {}
    while not stop.is_set():
        for sym in list(state.symbols):
            if stop.is_set():
                break
            if clock() - polled.get(sym, 0.0) < EVERY_S:
                continue
            polled[sym] = clock()
            try:
                got = profile(await asyncio.to_thread(fetch, pair(sym).upper()))
            except Exception as e:
                log.warning("order book for %s unavailable: %r", sym, e)
                continue
            target = state.symbols.get(sym)
            if target is not None and got is not None:
                target.profile, target.profile_ms = got, int(clock() * 1000)
        polled = {s: t for s, t in polled.items() if s in state.symbols}
        await _pause(stop, 1.0, asyncio.sleep)
