"""The A005 daemon: one asyncio loop runs the feed and, every `interval_s`, writes live.json and
logs derived events. No threads except the worker that makes the (blocking) REST Top-N call."""
from __future__ import annotations

import asyncio
import logging
import os
import time
from datetime import datetime, timezone
from pathlib import Path

from .crowding import fetch_history, run_crowding
from .depth import fetch_depth, run_depth
from .events import EVENT_LOG_DIR, EventDetector, append_events, load_config
from .feed import CONNECT, _pause, run_feed, spot_apply
from .futures import FuturesState, fetch_perps, fetch_stats, run_futures
from .meter import fetch_klines, run_meter
from .snapshot import SNAPSHOT_PATH, STALE_AFTER_MS, build_snapshot, write_snapshot
from .state import MarketState
from .symbols import (SELECTED_NAME, WATCHLIST_PATH, merged, pick_full, read_watchlist, spot_streams,
                      top_by_volume)

log = logging.getLogger("a005.daemon")

RETRY_S = 30.0  # after a failed symbol refresh, try again this soon (capped by the refresh period)
LOG_EVERY_S = 60.0
MAX_PENDING = 100  # unwritten event reports kept for retry; beyond this the oldest are dropped


def _mtime(path: Path) -> int | None:
    try:
        return os.stat(path).st_mtime_ns
    except OSError:
        return None


async def run_daemon(stop: asyncio.Event, *, symbols: list[str] | None = None,
                     connect=CONNECT, snapshot_path: Path = SNAPSHOT_PATH,
                     log_dir: Path = EVENT_LOG_DIR, interval_s: float = 1.0, clock=time.time,
                     refresh=None, config: dict | None = None,
                     watchlist_path: Path = WATCHLIST_PATH, monotonic=time.monotonic,
                     sleep=asyncio.sleep, selected_path: Path | None = None, perps=None,
                     stats=fetch_stats, depth=None, candles=None, history=None) -> None:
    """`symbols` pins a fixed list, all full (no REST, no watchlist). Otherwise: light = `refresh()`
    (Top-N by 24 h quote volume) and full = BTC + the operator's selection + the watchlist, capped at
    `full_max`. `selected_path` defaults to selected.json beside the watchlist.
    Futures run when `perps` (lists the perpetual contracts) is given, or on a real Top-N run with
    `futures: true` in the config. The deep order-book poll runs when `depth` is given, or on a real
    Top-N run. The turbulence meter (hourly candles) likewise: when `candles` is given, or on a real run.
    Crowding (every perpetual against its own past, hourly) runs beside the futures when `history` is given, or on a real run.

    Ticks run on absolute deadlines `start + n * interval_s` of `monotonic` (work time does not
    accumulate as drift); `as_of` and event times still come from the wall `clock`. A tick that
    overruns skips the deadlines it missed (no catch-up burst) and counts them in `ticks_skipped`."""
    cfg = {**load_config(), **(config or {})}
    refresh_s = cfg["refresh_symbols_min"] * 60
    fetch = None if symbols is not None else (refresh or (lambda: top_by_volume(cfg["top_n"])))
    state = MarketState()
    real_run = symbols is None and refresh is None  # tests inject a list; they must not reach REST
    if perps is None and real_run and cfg["futures"]:
        perps = fetch_perps
    if depth is None and real_run:
        depth = fetch_depth
    if candles is None and real_run:
        candles = fetch_klines
    if history is None and real_run:
        history = fetch_history
    depth_task: asyncio.Task | None = None
    meter_task: asyncio.Task | None = None
    fut = FuturesState() if perps is not None else None
    fut_task: asyncio.Task | None = None
    crowd_task: asyncio.Task | None = None
    det = EventDetector(cooldown_s=cfg["cooldown_s"], burst_z=cfg["burst_z"],
                        thin_multiple=cfg["thin_spread_multiple"], min_samples=cfg["thin_min_samples"],
                        min_spread_bps=cfg["thin_min_spread_bps"])
    selected_path = selected_path or watchlist_path.with_name(SELECTED_NAME)
    top: list[str] = list(symbols or [])
    state.set_symbols(top)
    state.set_light(top)
    current: list[str] = spot_streams(top, top)  # what the feed sees: in memory, so reading it is free
    lists_seen: tuple | str = "unset"
    selected: list[str] = []
    watch: list[str] = []
    next_refresh = 0.0
    refresh_task: asyncio.Task | None = None
    logged: dict[str, float] = {}
    pending: list[dict] = []  # detected but not yet durably written (the detector already advanced)
    ticks = failed = ticks_skipped = 0

    def log_once(msg: str, now: float) -> None:
        if now - logged.get(msg, -LOG_EVERY_S) >= LOG_EVERY_S:
            logged[msg] = now
            log.warning("%s", msg)

    def maintain_symbols(now: float) -> None:
        nonlocal top, selected, watch, lists_seen, next_refresh, refresh_task
        dirty = False
        if refresh_task is not None and refresh_task.done():
            task, refresh_task = refresh_task, None
            try:
                got = list(task.result())
                if not got:  # a 200 with no usable rows must not wipe a working list for an hour
                    raise ValueError("Top-N came back empty")
                top, dirty = got, True
                next_refresh = now + refresh_s
            except Exception as e:  # keep the previous list; the feed keeps running on it
                log_once(f"symbol refresh failed, keeping previous list: {e!r}", now)
                next_refresh = now + min(RETRY_S, refresh_s)
        if fetch is not None:
            if refresh_task is None and now >= next_refresh:
                refresh_task = asyncio.create_task(asyncio.to_thread(fetch))
            # two stats per tick: a new selection or bot coin lands within seconds
            seen = (_mtime(selected_path), _mtime(watchlist_path))
            if seen != lists_seen:
                lists_seen, dirty = seen, True
                selected, watch = read_watchlist(selected_path), read_watchlist(watchlist_path)
        if dirty and fetch is not None:
            full = pick_full(selected, watch, cfg["full_max"])
            light = merged(top, full)
            wanted = spot_streams(full, light)
            if wanted != current:
                state.set_symbols(full)
                state.set_light(light)
                current[:] = wanted
                if fut is not None:
                    fut.set_symbols(full, light)
                log.info("full: %s | light: %d symbols", ",".join(full), len(light))

    def guard(label: str, now: float, fn, *args):
        """Run one step of a tick; a failure is counted, logged once a minute, and never ends the loop."""
        nonlocal failed
        try:
            return fn(*args)
        except Exception as e:
            failed += 1
            log_once(f"{label} failed, continuing: {e!r}", now)

    def detect_all(snap: dict, at: datetime, now: float) -> None:
        for sym, row in snap["symbols"].items():
            if row["stale_ms"] is None or row["stale_ms"] > STALE_AFTER_MS:
                continue  # no fresh data = nothing to detect on (and no false 'samples')
            found = guard(f"detect {sym}", now, det.detect, sym, row, at)  # one bad row loses only itself
            pending.extend(found or [])
        for sym, row in snap.get("futures", {}).get("symbols", {}).items():
            pending.extend(guard(f"crowding {sym}", now, det.crowding, sym, row["crowding"], at) or [])

    def flush(at: datetime, now: float) -> None:
        if len(pending) > MAX_PENDING:
            log_once(f"event backlog over {MAX_PENDING}: dropping the oldest unwritten reports", now)
            del pending[:-MAX_PENDING]
        if pending:
            append_events(list(pending), log_dir, at)
            pending.clear()  # only after the write succeeded; otherwise retried next tick

    def tick(now: float) -> None:
        nonlocal ticks
        ticks += 1
        at = datetime.fromtimestamp(now, timezone.utc)

        def snapshot_step() -> dict:
            snap = build_snapshot(state, int(now * 1000))
            if fut is not None:
                fut.tick(int(now * 1000))
                snap["futures"] = fut.snapshot(int(now * 1000))
            write_snapshot(snap, snapshot_path)
            return snap

        if state.feed_state != "live":
            state.forget_light_history()
        snap = guard("snapshot", now, snapshot_step)
        if snap is not None:
            detect_all(snap, at, now)
        guard("event write", now, flush, at, now)

    feed_task: asyncio.Task | None = None
    start, n = monotonic(), 0  # n = index of the deadline the current tick belongs to
    try:
        while not stop.is_set():
            now = clock()
            if feed_task is None or feed_task.done():
                if feed_task is not None and not feed_task.cancelled() and feed_task.exception():
                    log_once(f"feed task crashed, restarting: {feed_task.exception()!r}", now)
                feed_task = asyncio.create_task(run_feed(
                    state, lambda: current, stop, apply=spot_apply(state), connect=connect, clock=clock))
            if fut is not None and (fut_task is None or fut_task.done()):
                if fut_task is not None and not fut_task.cancelled() and fut_task.exception():
                    log_once(f"futures task crashed, restarting: {fut_task.exception()!r}", now)
                fut_task = asyncio.create_task(
                    run_futures(fut, stop, connect=connect, clock=clock, perps=perps, stats=stats))
            if fut is not None and history is not None and (crowd_task is None or crowd_task.done()):
                if crowd_task is not None and not crowd_task.cancelled() and crowd_task.exception():
                    log_once(f"crowding task crashed, restarting: {crowd_task.exception()!r}", now)
                crowd_task = asyncio.create_task(run_crowding(fut, stop, fetch=history, clock=clock))
            if depth is not None and (depth_task is None or depth_task.done()):
                if depth_task is not None and not depth_task.cancelled() and depth_task.exception():
                    log_once(f"depth task crashed, restarting: {depth_task.exception()!r}", now)
                depth_task = asyncio.create_task(run_depth(state, stop, fetch=depth, clock=clock))
            if candles is not None and (meter_task is None or meter_task.done()):
                if meter_task is not None and not meter_task.cancelled() and meter_task.exception():
                    log_once(f"meter task crashed, restarting: {meter_task.exception()!r}", now)
                meter_task = asyncio.create_task(run_meter(
                    state, stop, cfg["meter_move_pct"], fetch=candles, clock=clock))
            guard("symbol maintenance", now, maintain_symbols, now)
            tick(now)
            m = int((monotonic() - start) // interval_s) + 1  # the next deadline still in the future
            ticks_skipped += m - (n + 1)
            n = m
            await _pause(stop, max(0.0, start + n * interval_s - monotonic()), sleep)
    finally:
        stop.set()
        for t in (feed_task, refresh_task, fut_task, depth_task, meter_task, crowd_task):
            if t is not None:
                t.cancel()
        # the feeds mark themselves 'down' on the way out
        await asyncio.gather(*(t for t in (feed_task, fut_task) if t is not None), return_exceptions=True)
        tick(clock())  # final, honest snapshot: feed state is 'down'
        bars = sum(len(s.bars) for s in state.symbols.values())
        log.info("daemon stopped: ticks=%d ticks_skipped=%d failed_ticks=%d bars_held=%d bad_messages=%d symbol_errors=%d",
                 ticks, ticks_skipped, failed, bars, state.bad_messages, state.symbol_errors)
