"""Record what A005 sees about the order book, trade flow and liquidations, one summary row per coin per
minute, so the question in PLAN.md "recording" can be tested later. Read-only toward Binance; no raw
ticks are kept.

    python record.py          run until Ctrl+C (its own A005 feed; the dashboard's daemon is untouched)
    python record.py status   minutes recorded per day and coin
"""
from __future__ import annotations

import asyncio
import csv
import ctypes
import json
import logging
import statistics
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[1])]
from agents.A005_Market_Data_Intelligence.core.daemon import run_daemon  # noqa: E402
from agents.A005_Market_Data_Intelligence.core.depth import fetch_depth  # noqa: E402
from agents.A005_Market_Data_Intelligence.core.futures import fetch_perps  # noqa: E402
from agents.A005_Market_Data_Intelligence.core.lock import acquire_lock  # noqa: E402
from agents.A005_Market_Data_Intelligence.core.snapshot import STALE_AFTER_MS, read_snapshot  # noqa: E402

OUT = HERE / "data" / "flow"
COINS = ("BTC/USDT", "ETH/USDT", "BNB/USDT", "XRP/USDT", "SOL/USDT")
GOOD_SECONDS = 50  # a minute with fewer observed seconds does not count as recorded

# column -> (where in the snapshot, how a minute's samples are summarised)
mean, last = statistics.fmean, lambda v: v[-1]
SPOT = {"spread_bps": ("spread_bps", mean), "imbalance": ("imbalance_10", mean), "taker_buy": ("taker_buy_ratio_10s", mean),
        "volume_z_max": ("volume_burst_z", max), "delta_usd": ("flow.delta_1m_usd", last),
        **{f"{side}_usd_{band}": (f"depth_profile.{side}_usd_{full}", last)
           for side in ("bid", "ask") for band, full in (("02", "0_2pct"), ("1", "1pct"))}}
FUT = {"fut_imbalance": ("imbalance_10", mean), "basis_bps": ("basis_bps", mean), "funding": ("funding_rate", last),
       "oi_usd": ("open_interest_usd", last), "long_short": ("long_short_ratio", last),
       "liq_long_usd": ("liquidations_5m.long_usd", last),  # rolling 5 min, a lower bound
       "liq_short_usd": ("liquidations_5m.short_usd", last), "liq_seen_s": ("liquidations_5m.observed_s", last)}
FIELDS = ["minute", "coin", "n", "open", "high", "low", "close", *SPOT, "big_buy_usd", "big_sell_usd", *FUT]


def dig(row: dict, path: str):
    for key in path.split("."):
        row = (row or {}).get(key)
    return row


class Collector:
    """Feed it snapshots; it hands back finished rows when the minute changes."""

    def __init__(self):
        self.minute = self.as_of = None
        self.coins: dict[str, dict] = {}

    def add(self, snap: dict) -> list[dict]:
        if snap["as_of"] == self.as_of:
            return []
        self.as_of = snap["as_of"]
        minute = self.as_of[:16]
        done = self._close() if self.minute and minute != self.minute else []
        self.minute = minute
        futures = (snap.get("futures") or {}).get("symbols", {})
        for symbol, spot in snap["symbols"].items():
            if spot.get("price") is None or spot.get("stale_ms") is None or spot["stale_ms"] > STALE_AFTER_MS:
                continue  # not observed this second
            c = self.coins.setdefault(symbol, {"n": 0, "prices": [], "seen": {}, "trades": {}})
            c["n"] += 1
            c["prices"].append(spot["price"])
            for fields, row in ((SPOT, spot), (FUT, futures.get(symbol))):
                for name, (path, _) in fields.items():
                    value = dig(row, path)
                    if value is not None:
                        c["seen"].setdefault(name, []).append(value)
            # ponytail: the snapshot lists the last 10 large orders; more than 10 in one second are missed
            for t in dig(spot, "flow.large_trades") or []:
                if datetime.fromisoformat(minute + "+00:00").timestamp() <= t["ms"] / 1000:
                    c["trades"][(t["ms"], t["side"], t["price"], t["qty"])] = t["usd"]
        return done

    def _close(self) -> list[dict]:
        rows = []
        end = datetime.fromisoformat(self.minute + "+00:00").timestamp() + 60
        for symbol, c in self.coins.items():
            p = c["prices"]
            row = {"minute": self.minute, "coin": symbol.split("/")[0], "n": c["n"],
                   "open": p[0], "high": max(p), "low": min(p), "close": p[-1]}
            for name, (_, how) in {**SPOT, **FUT}.items():
                row[name] = how(c["seen"][name]) if name in c["seen"] else None
            for side in ("buy", "sell"):
                row[f"big_{side}_usd"] = sum(usd for (ms, s, *_), usd in c["trades"].items() if s == side and ms < end * 1000)
            rows.append(row)
        self.coins = {}
        return rows


def write(rows: list[dict], out: Path = OUT) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for row in rows:
        path = out / f"{row['minute'][:10]}.csv"
        new = not path.exists()
        with open(path, "a", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, FIELDS)
            if new:
                w.writeheader()
            w.writerow(row)


def status(out: Path = OUT) -> dict:
    days: dict = {}
    for path in sorted(out.glob("????-??-??.csv")):
        with open(path, newline="", encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                c = days.setdefault(path.stem, {}).setdefault(row["coin"], {"minutes": 0, "good": 0})
                c["minutes"] += 1
                c["good"] += int(row["n"]) >= GOOD_SECONDS
    return days


async def run(out: Path = OUT, stop: asyncio.Event | None = None) -> None:
    stop = stop or asyncio.Event()
    out.mkdir(parents=True, exist_ok=True)
    live, watch = out / "live.json", out / "watchlist.json"
    watch.write_text(json.dumps({"symbols": list(COINS)}), encoding="utf-8")
    live.unlink(missing_ok=True)  # a snapshot left by an earlier run is not an observation
    feed = asyncio.create_task(run_daemon(
        stop, refresh=lambda: list(COINS), config={"full_max": len(COINS)}, snapshot_path=live,
        log_dir=out / "events", watchlist_path=watch, selected_path=out / "selected.json",
        perps=fetch_perps, depth=fetch_depth))
    collector, written = Collector(), 0
    try:
        while not stop.is_set() and not feed.done():
            snap = read_snapshot(live)
            if snap:
                rows = collector.add(snap)
                write(rows, out)
                written += len(rows)
                if rows:
                    print(f"{rows[0]['minute']} UTC: " + " ".join(f"{r['coin']} {r['n']}s" for r in rows)
                          + f" | rows written {written}", flush=True)
            await asyncio.sleep(0.5)  # the snapshot changes once a second
    finally:
        stop.set()
        await feed


def main() -> None:
    if sys.argv[1:] == ["status"]:
        for day, coins in status().items():
            print(day, "  ".join(f"{c} {v['good']}/1440 good ({v['good'] / 1440:.0%})" for c, v in coins.items()))
        return
    global COINS
    COINS = tuple(sys.argv[1:]) or COINS  # e.g. `python record.py HOME/USDT` records only that coin
    OUT.mkdir(parents=True, exist_ok=True)
    lock = acquire_lock(OUT / "record.lock")
    if lock is None:
        print("already recording (lock held)")
        return
    logging.basicConfig(level=logging.WARNING, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    if sys.platform == "win32":  # an all-night run: no idle sleep while this process lives (a closed lid still sleeps)
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)  # ES_CONTINUOUS | ES_SYSTEM_REQUIRED
    print(f"recording {len(COINS)} coins into {OUT} - Ctrl+C to stop", flush=True)
    try:
        asyncio.run(run())
    except KeyboardInterrupt:
        print("stopped")
    finally:
        lock.close()


if __name__ == "__main__":
    main()
