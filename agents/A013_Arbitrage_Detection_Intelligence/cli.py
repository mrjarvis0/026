"""A013 CLI. Run from the repo root:

    python -m agents.A013_Arbitrage_Detection_Intelligence.cli doctor
"""
from __future__ import annotations

import argparse
import os
import time

from agents.A013_Arbitrage_Detection_Intelligence.core import config, cycle
from agents.A013_Arbitrage_Detection_Intelligence.core.history import run_history
from agents.A013_Arbitrage_Detection_Intelligence.core.lock import acquire_lock
from agents.A013_Arbitrage_Detection_Intelligence.core.report import build_report
from agents.A013_Arbitrage_Detection_Intelligence.core.store import Store


def _make_market():
    """The seam tests replace; the only place the real network client is built."""
    from agents.A013_Arbitrage_Detection_Intelligence.core.market import Market
    return Market(config.load())


def doctor(live: bool = False) -> int:
    cfg = config.load()
    exchanges, watch_only = cfg.get("exchanges") or {}, cfg.get("watch_only") or []
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    writable = os.access(config.DATA_DIR, os.W_OK)
    print(f"[A013] verifiable exchanges : {list(exchanges)}")
    print(f"[A013] watch-only exchanges : {watch_only}")
    print(f"[A013] data dir writable    : {writable} ({config.DATA_DIR})")
    ok = bool(exchanges) and bool(watch_only) and writable
    if live:
        loaded = _make_market().load()
        verifiable = [e for e in loaded if e in exchanges]
        print(f"[A013] exchanges reachable  : {len(loaded)}/{len(exchanges) + len(watch_only)} -> {loaded}")
        print(f"[A013] verifiable reachable: {len(verifiable)}/{len(exchanges)}")
        ok = ok and len(verifiable) >= 4
    print("[A013] doctor:", "OK" if ok else "FAIL")
    return 0 if ok else 1


_sleep = time.sleep      # the seams tests replace
_now = time.time


def history(coins: int | None = None, days: int | None = None) -> int:
    done = run_history(_make_market(), Store(config.DB_PATH), config.load(), int(_now() * 1000), coins, days)
    for name, rows in done.items():
        print(f"[A013] {name}: {rows} rows")
    print(f"[A013] history: {sum(1 for r in done.values() if r)} of {len(done)} files written to {config.HISTORY_DIR}")
    return 0


def report(hours: float = 24.0) -> int:
    print(build_report(Store(config.DB_PATH), config.load(), _now(), hours))
    return 0


def run(cycles: int | None = None) -> int:
    """Record gaps until stopped (or for ``cycles`` cycles). One recorder at a time; a failing cycle is
    reported and the loop goes on."""
    lock = acquire_lock()
    if lock is None:
        print("[A013] already running (lock held) - not starting a second recorder")
        return 0
    cfg = config.load()
    try:
        market = _make_market()
        loaded = market.load()
        print(f"[A013] recorder started: {len(loaded)} exchanges reachable {loaded}")
        engine = cycle.make_engine(market, Store(config.DB_PATH), cfg)
        done = 0
        while cycles is None or done < cycles:
            started = time.time()
            try:
                stats = cycle.run_cycle(engine, started)
            except Exception as exc:
                print(f"[A013] cycle failed: {exc!r}")
            else:
                if done % 20 == 0:
                    print(f"[A013] cycle {engine.n}: candidates={stats.candidates} opened={stats.opened} "
                          f"closed={stats.closed} skipped={stats.skipped} down={stats.failed}")
            done += 1
            if cycles is None or done < cycles:
                _sleep(max(0.0, cfg["poll_interval_s"] - (time.time() - started)))
    except KeyboardInterrupt:
        print("[A013] stopped")
    finally:
        lock.close()
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="a013")
    sub = parser.add_subparsers(dest="cmd", required=True)
    doc = sub.add_parser("doctor", help="check config and the data directory")
    doc.add_argument("--live", action="store_true", help="also check that the exchanges answer (network)")
    runner = sub.add_parser("run", help="record gaps until stopped")
    runner.add_argument("--cycles", type=int, default=None, help="stop after N cycles (default: run forever)")
    rep = sub.add_parser("report", help="what the recorder saw: episodes, survival, rejections, lanes, coverage")
    rep.add_argument("--hours", type=float, default=24.0)
    hist = sub.add_parser("history", help="download 1-minute candles for the coins that gap most")
    hist.add_argument("--coins", type=int, default=None)
    hist.add_argument("--days", type=int, default=None)
    args = parser.parse_args(argv)
    if args.cmd == "doctor":
        return doctor(live=args.live)
    if args.cmd == "history":
        return history(coins=args.coins, days=args.days)
    if args.cmd == "report":
        return report(hours=args.hours)
    if args.cmd == "run":
        return run(cycles=args.cycles)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
