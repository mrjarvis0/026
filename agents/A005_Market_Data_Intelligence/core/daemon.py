"""The A005 daemon: one asyncio loop runs the feed and, every `interval_s`, writes live.json and
logs derived events. No threads except the worker that makes the (blocking) REST Top-N call."""
from __future__ import annotations

import asyncio
import logging
import os
import time
from datetime import datetime, timezone
from pathlib import Path

import websockets

from .events import EVENT_LOG_DIR, EventDetector, append_events, load_config
from .feed import run_feed
from .snapshot import SNAPSHOT_PATH, STALE_AFTER_MS, build_snapshot, write_snapshot
from .state import MarketState
from .symbols import WATCHLIST_PATH, merged, read_watchlist, top_by_volume

log = logging.getLogger("a005.daemon")

RETRY_S = 30.0  # after a failed symbol refresh, try again this soon (capped by the refresh period)
LOG_EVERY_S = 60.0


def _mtime(path: Path) -> int | None:
    try:
        return os.stat(path).st_mtime_ns
    except OSError:
        return None


async def run_daemon(stop: asyncio.Event, *, symbols: list[str] | None = None,
                     connect=websockets.connect, snapshot_path: Path = SNAPSHOT_PATH,
                     log_dir: Path = EVENT_LOG_DIR, interval_s: float = 1.0, clock=time.time,
                     refresh=None, config: dict | None = None,
                     watchlist_path: Path = WATCHLIST_PATH) -> None:
    """`symbols` pins a fixed list (no REST, no watchlist). Otherwise the list is
    `merged(refresh(), watchlist)`; `refresh` defaults to the Top-N by 24 h quote volume."""
    cfg = {**load_config(), **(config or {})}
    refresh_s = cfg["refresh_symbols_min"] * 60
    fetch = None if symbols is not None else (refresh or (lambda: top_by_volume(cfg["top_n"])))
    state = MarketState()
    det = EventDetector(cooldown_s=cfg["cooldown_s"], burst_z=cfg["burst_z"],
                        thin_multiple=cfg["thin_spread_multiple"], min_samples=cfg["thin_min_samples"])
    top: list[str] = list(symbols or [])
    watch: list[str] = []
    current: list[str] = list(top)  # what the feed sees: an in-memory list, so get_symbols is free
    wl_seen: int | None | str = "unset"
    next_refresh = 0.0
    refresh_task: asyncio.Task | None = None
    logged: dict[str, float] = {}
    ticks = failed = 0

    def log_once(msg: str, now: float) -> None:
        if now - logged.get(msg, -LOG_EVERY_S) >= LOG_EVERY_S:
            logged[msg] = now
            log.warning("%s", msg)

    def maintain_symbols(now: float) -> None:
        nonlocal top, watch, wl_seen, next_refresh, refresh_task
        dirty = False
        if refresh_task is not None and refresh_task.done():
            task, refresh_task = refresh_task, None
            try:
                top, dirty = list(task.result()), True
                next_refresh = now + refresh_s
            except Exception as e:  # keep the previous list; the feed keeps running on it
                log_once(f"symbol refresh failed, keeping previous list: {e!r}", now)
                next_refresh = now + min(RETRY_S, refresh_s)
        if fetch is not None:
            if refresh_task is None and now >= next_refresh:
                refresh_task = asyncio.create_task(asyncio.to_thread(fetch))
            seen = _mtime(watchlist_path)  # one stat per tick: a new bot coin lands within seconds
            if seen != wl_seen:
                wl_seen, watch, dirty = seen, read_watchlist(watchlist_path), True
        if dirty:
            new = merged(top, watch)
            if new != current:
                current[:] = new
                state.set_symbols(new)
                log.info("symbols now %d: %s", len(new), ",".join(new))

    def tick(now: float) -> None:
        nonlocal ticks, failed
        ticks += 1
        try:
            snap = build_snapshot(state, int(now * 1000))
            write_snapshot(snap, snapshot_path)
            at = datetime.fromtimestamp(now, timezone.utc)
            reports: list[dict] = []
            for sym, row in snap["symbols"].items():
                if row["stale_ms"] is None or row["stale_ms"] > STALE_AFTER_MS:
                    continue  # no fresh data = nothing to detect on (and no false 'samples')
                reports += det.detect(sym, row, at)
            append_events(reports, log_dir, at)
        except Exception as e:  # one bad tick (disk, odd row) must not kill the feed
            failed += 1
            log_once(f"tick failed, continuing: {e!r}", now)

    feed_task: asyncio.Task | None = None
    try:
        while not stop.is_set():
            now = clock()
            if feed_task is None or feed_task.done():
                if feed_task is not None and not feed_task.cancelled() and feed_task.exception():
                    log_once(f"feed task crashed, restarting: {feed_task.exception()!r}", now)
                feed_task = asyncio.create_task(
                    run_feed(state, lambda: current, stop, connect=connect, clock=clock))
            maintain_symbols(now)
            tick(now)
            try:
                await asyncio.wait_for(stop.wait(), interval_s)
            except TimeoutError:
                pass
    finally:
        stop.set()
        for t in (feed_task, refresh_task):
            if t is not None:
                t.cancel()
        if feed_task is not None:
            await asyncio.gather(feed_task, return_exceptions=True)  # feed marks itself 'down' on the way out
        tick(clock())  # final, honest snapshot: feed state is 'down'
        bars = sum(len(s.bars) for s in state.symbols.values())
        log.info("daemon stopped: ticks=%d failed_ticks=%d bars_held=%d bad_messages=%d symbol_errors=%d",
                 ticks, failed, bars, state.bad_messages, state.symbol_errors)
