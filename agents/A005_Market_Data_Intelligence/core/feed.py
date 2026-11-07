"""One Binance combined-stream WebSocket feeding MarketState. Single asyncio loop, no threads."""
from __future__ import annotations

import asyncio
import json
import logging
import time
from datetime import datetime, timezone
from typing import Callable

import websockets

from .state import MarketState
from .symbols import stream_url

log = logging.getLogger("a005.feed")

SILENCE_S = 10.0  # a socket that delivers nothing for this long is dropped
POLL_S = 1.0      # recv timeout: how often stop / symbol changes / silence are checked


def _iso(ts: float) -> str:
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _apply(state: MarketState, by_pair: dict[str, str], raw, now_ms: int) -> None:
    """Route one combined-stream message into the state. Raises on anything malformed."""
    msg = json.loads(raw)
    pair, _, kind = msg["stream"].partition("@")
    sym = by_pair[pair]
    data = msg["data"]
    if kind == "kline_1s":
        state.symbol(sym).on_kline(data["k"], now_ms)
    elif kind.startswith("depth20"):
        state.symbol(sym).on_depth(data["bids"], data["asks"], now_ms)
    else:
        raise ValueError(f"unknown stream {msg['stream']!r}")


async def _pause(stop: asyncio.Event, delay: float, sleep) -> None:
    """Sleep `delay` seconds but wake early when `stop` is set."""
    tasks = [asyncio.ensure_future(sleep(delay)), asyncio.ensure_future(stop.wait())]
    try:
        await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
    finally:
        for t in tasks:
            t.cancel()


async def run_feed(state: MarketState, get_symbols: Callable[[], list[str]], stop: asyncio.Event, *,
                   connect=websockets.connect, clock=time.time, sleep=asyncio.sleep) -> None:
    """Keep one connection alive until `stop` is set; a bad message never drops it.

    `get_symbols` is called once per (re)connect and then about once a second to spot changes, so it
    must be cheap (the daemon passes a cached list). If it raises, the previous list is kept."""
    last_good: list[str] = []

    def current_symbols() -> list[str]:
        nonlocal last_good
        try:
            last_good = list(get_symbols())
        except Exception as e:
            state.symbol_errors += 1
            log.warning("get_symbols failed, keeping previous list: %r", e)
        return last_good

    def set_state(name: str) -> None:
        if state.feed_state != name:
            state.feed_state, state.feed_since = name, _iso(clock())

    n = 0
    try:
        while not stop.is_set():
            symbols = current_symbols()
            if not symbols:
                set_state("down")
                await _pause(stop, 1.0, sleep)
                continue
            state.set_symbols(symbols)
            by_pair = {s.replace("/", "").lower(): s for s in symbols}
            wanted = set(symbols)
            got = changed = False
            set_state("reconnecting")
            try:
                async with connect(stream_url(symbols)) as ws:
                    last_msg = clock()
                    next_check = last_msg + 1.0
                    while not stop.is_set():
                        if clock() >= next_check:
                            next_check = clock() + 1.0
                            if set(current_symbols()) != wanted:
                                changed = True  # reconnect right away, no backoff
                                break
                        try:
                            raw = await asyncio.wait_for(ws.recv(), POLL_S)
                        except TimeoutError:
                            if clock() - last_msg > SILENCE_S:
                                log.warning("feed silent for %.0fs, dropping socket", clock() - last_msg)
                                break
                            continue
                        last_msg = clock()
                        if not got:
                            got = True
                            set_state("live")
                        try:
                            _apply(state, by_pair, raw, int(last_msg * 1000))
                        except Exception as e:  # one bad message must not drop the feed
                            state.bad_messages += 1
                            log.warning("bad feed message dropped: %r", e)
            except Exception as e:  # ConnectionClosed, OSError, handshake errors...
                log.warning("feed connection lost: %r", e)
            if stop.is_set():
                break
            if changed:
                continue
            set_state("reconnecting")
            if got:
                n = 0
            await _pause(stop, min(15, 2 ** n), sleep)
            n += 1
    finally:
        set_state("down")
