"""Does the A005 turbulence meter hold in a year it did not see? Rules: PLAN.md "Hulchul meter".

    python meter_check.py
Uses the live code (agents/A005.../core/meter.py): cuts and frequencies from the 730 days before each
year, then what really happened in that year.
"""
from __future__ import annotations

import io
import json
import sys
import zipfile
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1])]
import lab  # noqa: E402,F401  (sets the research paths)
import study  # noqa: E402
import unseen  # noqa: E402
from agents.A005_Market_Data_Intelligence.core import meter  # noqa: E402

OLD = ("BTC", "ETH", "BNB", "XRP", "SOL")
YEARS = (2023, 2024, 2025, 2026)
MOVE = 0.03


def hourly(coin: str) -> list[meter.Candle]:
    frames = []
    for path in sorted(study.root(coin).glob(f"spot/*/klines/{coin}USDT/1h/*.zip")):
        with zipfile.ZipFile(path) as z:
            frames.append(pd.read_csv(io.BytesIO(z.read(z.namelist()[0])), header=None, usecols=[0, 2, 3, 4]))
    d = pd.concat(frames, ignore_index=True)
    d.columns = ["t", "high", "low", "close"]
    d["t"] = d.t.where(d.t < 10**14, d.t // 1000)
    d = d.drop_duplicates("t").sort_values("t")
    return list(zip(d.t.tolist(), d.high.tolist(), d.low.tolist(), d.close.tolist()))


def one_year(c: list[meter.Candle], year: int) -> dict | None:
    start, end = (int(pd.Timestamp(f"{y}-01-01", tz="UTC").timestamp() * 1000) for y in (year, year + 1))
    before = [x for x in c if x[0] < start][-(meter.HISTORY_H + meter.LOOKBACK_H):]
    past = meter.calibrate(before, MOVE)
    if past is None:
        return None
    seen = {name: [0, 0] for name in meter.LEVELS}  # hours, followed
    for (t, *_), r, f in zip(c, meter.ranges(c), meter.followed(c, MOVE)):
        if start <= t < end and r is not None and f is not None:
            row = seen[meter.level(r, past["cuts"])]
            row[0] += 1
            row[1] += f
    told = {n: (v["followed"] / v["hours"] if v["hours"] else None) for n, v in past["levels"].items()}
    return {"seen": seen, "told": told}


def rate(pairs: list[list[int]]) -> float | None:
    hours = sum(p[0] for p in pairs)
    return sum(p[1] for p in pairs) / hours if hours else None


def main() -> None:
    out: dict = {}
    for coins, raw in ((OLD, study.RAW), (unseen.NEW, unseen.RAW)):
        study.RAW = raw
        for coin in coins:
            c = hourly(coin)
            out[coin] = {str(y): one_year(c, y) for y in YEARS}
            print(coin, len(c), "hours", flush=True)
    (HERE / "data" / "meter_check.json").write_text(json.dumps(out, indent=1), encoding="utf-8")

    rising = True
    for y in map(str, YEARS):
        rows = [v[y] for v in out.values() if v[y]]
        real = {n: rate([r["seen"][n] for r in rows]) for n in meter.LEVELS}
        hours = {n: sum(r["seen"][n][0] for r in rows) for n in meter.LEVELS}
        # what the meter had told, weighted by the hours that then showed that level
        told = {n: sum((r["told"][n] or 0) * r["seen"][n][0] for r in rows) / max(hours[n], 1) for n in meter.LEVELS}
        rising &= all(real[a] < real[b] for a, b in zip(meter.LEVELS, meter.LEVELS[1:]))
        print(y, len(rows), "coins |", " | ".join(f"{n}: told {told[n]:.1%} real {real[n]:.1%} ({hours[n]} h)" for n in meter.LEVELS))
    worse = []
    for coin, years in out.items():
        for y, r in years.items():
            if r:
                high, calm = rate([r["seen"]["high"], r["seen"]["very high"]]), rate([r["seen"]["calm"]])
                if high is None or calm is None or not high > calm:
                    worse.append((coin, y, high, calm))
    checked = sum(1 for v in out.values() for r in v.values() if r)
    print("pass (a) levels rise every year:", rising)
    print(f"pass (b) high-and-above beats calm: {checked - len(worse)} of {checked} coin-years", worse)


if __name__ == "__main__":
    main()
