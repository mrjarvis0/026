"""A005 CLI. Run from repo root:

    python -m agents.A005_Market_Data_Intelligence.cli run
    python -m agents.A005_Market_Data_Intelligence.cli doctor
    python -m agents.A005_Market_Data_Intelligence.cli snapshot
    python -m agents.A005_Market_Data_Intelligence.cli replay --data <folder>
"""
from __future__ import annotations

import argparse
import asyncio
import json
import logging
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from agents.A005_Market_Data_Intelligence.core.daemon import run_daemon
from agents.A005_Market_Data_Intelligence.core.events import load_config
from agents.A005_Market_Data_Intelligence.core.feed import CONNECT
from agents.A005_Market_Data_Intelligence.core.futures import MARKET_ENDPOINTS, PUBLIC_ENDPOINTS
from agents.A005_Market_Data_Intelligence.core.lock import LOCK_PATH, acquire_lock
from agents.A005_Market_Data_Intelligence.core.snapshot import SNAPSHOT_PATH, STALE_AFTER_MS, read_snapshot
from agents.A005_Market_Data_Intelligence.core.symbols import SPOT_ENDPOINTS, stream_url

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


def _ping_rest() -> str:
    t0 = time.monotonic()
    with urllib.request.urlopen(PING_URL, timeout=15) as r:
        return f"answers (HTTP {r.status}, {1000 * (time.monotonic() - t0):.0f} ms)"


async def _first_message(url: str) -> float:
    """Seconds until the endpoint delivers one message; raises if it cannot."""
    t0 = time.monotonic()
    async with CONNECT(url) as ws:
        await asyncio.wait_for(ws.recv(), 10)
    return time.monotonic() - t0


def _check_streams() -> bool:
    """One real message from each endpoint; True if at least one works."""
    ok = False
    for base in SPOT_ENDPOINTS:
        host = base.split("/")[2]
        try:
            took = asyncio.run(_first_message(stream_url(["btcusdt@kline_1s"], base)))
            print(f"[A005] stream {host:32}: first message in {took:.1f}s")
            ok = True
        except Exception as e:
            print(f"[A005] stream {host:32}: NO ANSWER {type(e).__name__}")
    return ok


def _check_futures() -> bool:
    """Each futures connection carries its own kind of data, so both must answer."""
    ok = True
    for label, base, stream in (("futures market", MARKET_ENDPOINTS[0], "btcusdt@markPrice@1s"),
                                ("futures public", PUBLIC_ENDPOINTS[0], "btcusdt@depth20@500ms")):
        try:
            took = asyncio.run(_first_message(stream_url([stream], base)))
            print(f"[A005] stream {label:32}: first message in {took:.1f}s")
        except Exception as e:
            print(f"[A005] stream {label:32}: NO ANSWER {type(e).__name__}")
            ok = False
    return ok


def doctor(require_live: bool = False) -> int:
    ok = True
    config: dict = {}
    try:
        config = load_config()
        print(f"[A005] config                : {config}")
    except Exception as e:
        print(f"[A005] config                : UNREADABLE {e!r}")
        ok = False
    try:
        print(f"[A005] Binance REST          : {_ping_rest()}")
    except Exception as e:
        print(f"[A005] Binance REST          : NO ANSWER {e!r}")
        ok = False
    ok = _check_streams() and ok
    if config.get("futures"):
        ok = _check_futures() and ok
    age = _age_ms(read_snapshot(SNAPSHOT_PATH))
    if age is None:
        print(f"[A005] live.json             : missing or unreadable ({SNAPSHOT_PATH}) - daemon not running?")
    else:
        print(f"[A005] live.json             : {'STALE' if _is_stale(age) else 'fresh'} (as_of {age / 1000:.1f}s ago)")
    # A stopped daemon is a legitimate state: stale/missing only fails when the caller expects it running.
    if require_live and _is_stale(age):
        ok = False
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
        m = r.get("turbulence")
        if m:  # size of movement only, never a direction
            record = ("too few days to say how often a big move followed" if m["followed_pct"] is None else
                      f"{m['move_pct']}% move within {m['ahead_h']}h after {m['followed_pct']}% of such hours "
                      f"(any hour {m['any_hour_pct']}%)")
            print(f"  {'':14} turbulence={m['level']}: {record}")
    o = snap.get("overview")
    if o:
        print(f"[A005] top {o['coins']}: priced {o['priced']}/{o['coins']}  last minute: up {o['up_1m']}  "
              f"down {o['down_1m']}  flat {o['flat_1m']}  median 24h {o.get('median_change_24h_pct')}%")
    fut = snap.get("futures")
    if fut:
        state = fut.get("feed", {})
        print(f"[A005] futures market={state.get('market')} public={state.get('public')} "
              f"contracts={len(fut.get('symbols', {}))}")
        for name, r in fut.get("symbols", {}).items():
            if r.get("full"):
                print(f"  {name:14} mark={r.get('mark_price')}  funding={r.get('funding_rate')}  "
                      f"oi_usd={r.get('open_interest_usd')}")
        for name, r in fut.get("symbols", {}).items():  # every perpetual that is far from its own usual, never a direction
            for key, v in (r.get("crowding") or {}).items():
                if isinstance(v, dict) and v["state"] != "usual":
                    print(f"  {name:14} {key} {v['value']}: {v['state']} for this coin (above {v['above_pct']}% of its last {v['days']} days)")
    return 0


def replay(data: str) -> int:
    """Measure the volume-burst detector on downloaded 1 s kline zips (see core/replay.py)."""
    from agents.A005_Market_Data_Intelligence.core.replay import evaluate
    folder = Path(data)
    if not any(folder.glob("*-1s-*.zip")):
        print(f"[A005] no 1s kline zips (<SYMBOL>-1s-<date>.zip) in {folder}")
        return 1
    report = evaluate(folder)
    fmt = lambda v: "-" if v is None else f"{v:.3f}"
    for symbol, run in report["symbols"].items():
        for kind in ("std", "robust"):
            for threshold, r in run[kind].items():
                print(f"[A005] {symbol:10} {kind:6} z>={threshold:5} events={r['events']:5} "
                      f"hit={fmt(r['hit_rate'])} base={fmt(r['base_rate'])} lift={fmt(r['lift'])}")
    for kind, v in report["verdict"].items():
        h = v.get("holdout") or {}
        print(f"[A005] verdict {kind:6}: {v['status']} (z>={v['threshold']}, holdout events={h.get('events')} "
              f"hit={fmt(h.get('hit_rate'))} base={fmt(h.get('base_rate'))})")
    (folder / "replay_report.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="a005", description="A005 Market Data Intelligence")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("run", help="Run the feed daemon (single instance)")
    doc = sub.add_parser("doctor", help="Check config, Binance REST + streams and live.json freshness")
    doc.add_argument("--require-live", action="store_true", help="fail if live.json is missing or stale")
    sub.add_parser("snapshot", help="Print the current live.json: full coins, Top-N overview, futures")
    rep = sub.add_parser("replay", help="Measure the burst detector on downloaded 1 s kline zips")
    rep.add_argument("--data", required=True, help="folder with <SYMBOL>-1s-<date>.zip files")
    args = parser.parse_args(argv)
    if args.command == "replay":
        return replay(args.data)
    if args.command == "doctor":
        return doctor(args.require_live)
    return {"run": run, "snapshot": snapshot}[args.command]()


if __name__ == "__main__":
    raise SystemExit(main())
