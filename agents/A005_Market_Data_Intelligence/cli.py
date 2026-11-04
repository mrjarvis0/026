"""A005 CLI. Run from repo root:

    python -m agents.A005_Market_Data_Intelligence.cli run
    python -m agents.A005_Market_Data_Intelligence.cli doctor
    python -m agents.A005_Market_Data_Intelligence.cli snapshot
"""
from __future__ import annotations

import argparse
import asyncio
import logging
import time
import urllib.request
from datetime import datetime, timezone

from agents.A005_Market_Data_Intelligence.core.daemon import run_daemon
from agents.A005_Market_Data_Intelligence.core.events import load_config
from agents.A005_Market_Data_Intelligence.core.lock import LOCK_PATH, acquire_lock
from agents.A005_Market_Data_Intelligence.core.snapshot import SNAPSHOT_PATH, STALE_AFTER_MS, read_snapshot

PING_URL = "https://api.binance.com/api/v3/ping"


def _age_ms(snap: dict | None) -> float | None:
    """Milliseconds since `as_of` (negative = in the future); None if missing/unparseable."""
    try:
        as_of = datetime.fromisoformat(snap["as_of"])
    except (TypeError, KeyError, ValueError):
        return None
    return (datetime.now(timezone.utc) - as_of).total_seconds() * 1000


def _is_stale(age_ms: float | None) -> bool:
    return age_ms is None or abs(age_ms) > STALE_AFTER_MS


async def _main() -> None:
    await run_daemon(asyncio.Event())


def run() -> int:
    lock = acquire_lock(LOCK_PATH)  # keep the reference: the lock lives as long as this handle
    if lock is None:
        print("[A005] already running (lock held) - not starting a second daemon")
        return 0
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    try:
        asyncio.run(_main())
    except KeyboardInterrupt:
        pass  # run_daemon's finally has already stopped the feed and written the final snapshot
    finally:
        lock.close()
    print("[A005] stopped")
    return 0


def doctor() -> int:
    ok = True
    try:
        print(f"[A005] config                : {load_config()}")
    except Exception as e:
        print(f"[A005] config                : UNREADABLE {e!r}")
        ok = False
    try:
        t0 = time.monotonic()
        with urllib.request.urlopen(PING_URL, timeout=5) as r:
            print(f"[A005] Binance REST          : answers (HTTP {r.status}, {1000 * (time.monotonic() - t0):.0f} ms)")
    except Exception as e:
        print(f"[A005] Binance REST          : NO ANSWER {e!r}")
        ok = False
    age = _age_ms(read_snapshot(SNAPSHOT_PATH))
    if age is None:
        print(f"[A005] live.json             : missing or unreadable ({SNAPSHOT_PATH}) - daemon not running?")
    else:
        print(f"[A005] live.json             : {'STALE' if _is_stale(age) else 'fresh'} (as_of {age / 1000:.1f}s ago)")
    # A stopped daemon is a legitimate state, so a stale/missing snapshot is informational, not a FAIL.
    print("[A005] doctor:", "OK" if ok else "FAIL")
    return 0 if ok else 1


def snapshot() -> int:
    snap = read_snapshot(SNAPSHOT_PATH)
    if snap is None:
        print(f"[A005] no snapshot at {SNAPSHOT_PATH}")
        return 1
    age = _age_ms(snap)
    feed = snap.get("feed", {})
    rows = snap.get("symbols", {})
    age_txt = "?" if age is None else f"{age / 1000:.1f}s"
    print(f"[A005] as_of={snap.get('as_of')}  age={age_txt}{'  STALE' if _is_stale(age) else ''}")
    print(f"[A005] feed={feed.get('state')} since={feed.get('since')} symbols_live={feed.get('symbols_live')} "
          f"symbols={len(rows)}")
    stales = [r["stale_ms"] for r in rows.values() if r.get("stale_ms") is not None]
    print(f"[A005] worst stale_ms={max(stales) if stales else 'n/a'}")
    for name, r in rows.items():
        print(f"  {name:14} price={r.get('price')}  spread_bps={r.get('spread_bps')}  stale_ms={r.get('stale_ms')}")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="a005", description="A005 Market Data Intelligence")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("run", help="Run the feed daemon (single instance)")
    sub.add_parser("doctor", help="Check config, Binance REST and live.json freshness")
    sub.add_parser("snapshot", help="Print the current live.json summary")
    args = parser.parse_args(argv)
    return {"run": run, "doctor": doctor, "snapshot": snapshot}[args.command]()


if __name__ == "__main__":
    raise SystemExit(main())
