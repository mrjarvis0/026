"""One Binance combined-stream WebSocket connection, kept alive. Streams are added and dropped on the
open socket (SUBSCRIBE/UNSUBSCRIBE), so a selection change costs no history. Single asyncio loop."""
from __future__ import annotations

import asyncio
import functools
import json
import logging
import time
from datetime import datetime, timezone
from typing import Callable, Sequence

import websockets

from .state import MarketState
from .symbols import SPOT_ENDPOINTS, stream_url

log = logging.getLogger("a005.feed")

SILENCE_S = 10.0  # a socket that delivers nothing for this long is dropped
POLL_S = 1.0      # recv timeout: how often stop / symbol changes / silence are checked
# the library default of 10 s is shorter than a handshake measured on this network (13 s)
CONNECT = functools.partial(websockets.connect, open_timeout=20, close_timeout=2)


def _iso(ts: float) -> str:
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def spot_apply(state: MarketState) -> Callable[[str, dict, int], None]:
    def apply(stream: str, data: dict, now_ms: int) -> None:
        """Route one stream message into the state. Raises on anything malformed or unknown."""
        name, _, kind = stream.partition("@")
        sym = state.pairs.get(name)
        if sym is None:
            if name in state.dropped:
                return  # a straggler for a coin just dropped from both tiers; the unsubscribe is on its way
            raise KeyError(name)
        if kind == "miniTicker":
            target, handle = state.light.get(sym), lambda s: s.on_ticker(data, now_ms)
        elif kind == "aggTrade":
            target, handle = state.symbols.get(sym), lambda s: s.on_trade(data, now_ms)
        elif kind == "kline_1s":
            target, handle = state.symbols.get(sym), lambda s: s.on_kline(data["k"], now_ms)
        elif kind.startswith("depth20"):
            target, handle = state.symbols.get(sym), lambda s: s.on_depth(data["bids"], data["asks"], now_ms)
        else:
            raise ValueError(f"unknown stream {stream!r}")
        if target is not None:  # None: a straggler for a symbol just dropped from this tier
            handle(target)

    return apply


async def _pause(stop: asyncio.Event, delay: float, sleep) -> None:
    """Sleep `delay` seconds but wake early when `stop` is set."""
    tasks = [asyncio.ensure_future(sleep(delay)), asyncio.ensure_future(stop.wait())]
    try:
        await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
    finally:
        for t in tasks:
            t.cancel()


async def run_feed(status, get_streams: Callable[[], list[str]], stop: asyncio.Event, *,
                   apply: Callable[[str, dict, int], None], connect=CONNECT, clock=time.time,
                   sleep=asyncio.sleep, endpoints: Sequence[str] = SPOT_ENDPOINTS) -> None:
    """Keep one connection alive until `stop` is set; a bad message never drops it.

    `status` carries feed_state / feed_since / bad_messages / symbol_errors. `get_streams` is called
    once per (re)connect and then about once a second to spot changes, so it must be cheap. If it
    raises, the previous list is kept."""
    last_good: list[str] = []

    def wanted_streams() -> list[str]:
        nonlocal last_good
        try:
            last_good = list(get_streams())
        except Exception as e:
            status.symbol_errors += 1
            log.warning("get_streams failed, keeping previous list: %r", e)
        return last_good

    def set_state(name: str) -> None:
        if status.feed_state != name:
            status.feed_state, status.feed_since = name, _iso(clock())

    n = 0
    endpoint = 0
    request_id = 0
    try:
        while not stop.is_set():
            streams = wanted_streams()
            if not streams:
                set_state("down")
                await _pause(stop, 1.0, sleep)
                continue
            subscribed = set(streams)
            got = emptied = False
            set_state("reconnecting")
            try:
                async with connect(stream_url(streams, endpoints[endpoint])) as ws:
                    last_msg = clock()
                    next_check = last_msg + 1.0
                    while not stop.is_set():
                        if clock() >= next_check:
                            next_check = clock() + 1.0
                            now_wanted = set(wanted_streams())
                            if not now_wanted:
                                emptied = True
                                break
                            # at most 2 requests a second; Binance allows 5
                            for method, params in (("SUBSCRIBE", now_wanted - subscribed),
                                                   ("UNSUBSCRIBE", subscribed - now_wanted)):
                                if params:
                                    request_id += 1
                                    await ws.send(json.dumps(
                                        {"method": method, "params": sorted(params), "id": request_id}))
                            subscribed = now_wanted
                        try:
                            raw = await asyncio.wait_for(ws.recv(), POLL_S)
                        except TimeoutError:
                            if clock() - last_msg > SILENCE_S:
                                log.warning("feed silent for %.0fs, dropping socket", clock() - last_msg)
                                break
                            continue
                        last_msg = clock()
                        try:  # one bad message must not drop the feed
                            msg = json.loads(raw)
                            if "stream" not in msg and "id" in msg:  # reply to (UN)SUBSCRIBE
                                if msg.get("error"):
                                    log.warning("subscription request refused: %r", msg["error"])
                                continue
                            if not got:
                                got = True
                                set_state("live")
                            apply(msg["stream"], msg["data"], int(last_msg * 1000))
                        except Exception as e:
                            status.bad_messages += 1
                            log.warning("bad feed message dropped: %r", e)
            except Exception as e:  # ConnectionClosed, OSError, handshake errors...
                log.warning("feed connection lost: %r", e)
            if stop.is_set():
                break
            if emptied:
                continue
            set_state("reconnecting")
            if got:
                n = 0
            else:  # this endpoint gave nothing: try the next one
                endpoint = (endpoint + 1) % len(endpoints)
            await _pause(stop, min(15, 2 ** n), sleep)
            n += 1
    finally:
        set_state("down")
