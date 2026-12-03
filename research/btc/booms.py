"""BTC booms with the same rules as the ETH study, then checked in other ways.

    python booms.py find      -> data/out/booms.csv, events.csv, coverage.csv
    python booms.py verify    -> data/out/verify.json
"""
from __future__ import annotations

import json
import sys
import time
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "eth"))
import audit  # noqa: E402
import events  # noqa: E402

HERE = Path(__file__).resolve().parent
RAW = HERE / "data" / "raw"
OUT = HERE / "data" / "out"
MINUTES = {"1m": 1, "5m": 5, "15m": 15, "1h": 60, "4h": 240, "1d": 1440}


def load(tf: str) -> pd.DataFrame:
    return events.load("BTCUSDT", tf, root=RAW)


def find_all() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    found, coverage = [], []
    for tf in events.RULES:
        df = load(tf)
        span = int((df.index[-1] - df.index[0]) / pd.Timedelta(minutes=MINUTES[tf])) + 1
        got = events.find(df, tf)
        coverage.append({"timeframe": tf, "candles": len(df), "first": df.index[0], "last": df.index[-1],
                         "missing_candles": span - len(df), "booms": len(got)})
        found += got
        print(f"{tf:4} candles={len(df):8} missing={span - len(df):5} booms={len(got):5} "
              f"pump={sum(e['direction'] == 'PUMP' for e in got)} dump={sum(e['direction'] == 'DUMP' for e in got)}",
              flush=True)
    master = events.cluster([e for e in found if e["timeframe"] in events.FAST])
    pd.DataFrame(found).to_csv(OUT / "booms.csv", index=False)
    pd.DataFrame(master).to_csv(OUT / "events.csv", index=False)
    pd.DataFrame(coverage).to_csv(OUT / "coverage.csv", index=False)
    print(f"fast events joined: {len(master)}")


def qualifying(df: pd.DataFrame, tf: str) -> np.ndarray:
    """A second, separately written reading of the rule, candle pair by candle pair: marks every candle
    that lies inside some (start, end) pair which meets floor and volatility multiple."""
    window, floor, k, _ = events.RULES[tf]
    look = events.LOOKBACK.get(tf, 480)
    close, high, low = (df[c].to_numpy(float) for c in ("close", "high", "low"))
    sigma = pd.Series(np.log(close)).diff().rolling(look, min_periods=20 if tf == "1d" else 100).std().to_numpy()
    inside = np.zeros(len(df), dtype=bool)
    minutes = events.RULES[tf][3]
    at = df.index.values.astype("datetime64[m]").astype(np.int64)
    for i in range(len(df)):
        if not np.isfinite(sigma[i]):
            continue
        for j in range(i + 1, min(i + window + 1, len(df))):
            if at[j] - at[i] != (j - i) * minutes:
                break  # a hole in the data
            need = max(floor, k * sigma[i] * np.sqrt(j - i))
            if high[j] / close[i] - 1 >= need or 1 - low[j] / close[i] >= need:
                inside[i + 1: j + 1] = True
    return inside


def verify() -> None:
    booms = pd.read_csv(OUT / "booms.csv", parse_dates=["start_utc", "end_utc"])
    master = pd.read_csv(OUT / "events.csv", parse_dates=["start_utc", "end_utc"])
    out: dict = {}
    # 1. every listed number against the raw candles
    bad = 0
    for tf, g in booms.groupby("timeframe"):
        df = load(tf)
        i = df.index.get_indexer(g.start_utc)
        j = df.index.get_indexer(g.end_utc)
        close, high, low = (df[c].to_numpy(float) for c in ("close", "high", "low"))
        for r, a, b in zip(g.itertuples(), i, j):
            extreme = high[a + 1: b + 1].max() if r.direction == "PUMP" else low[a + 1: b + 1].min()
            move = (extreme / close[a] - 1) * 100
            bad += int(abs(r.price_start / close[a] - 1) > 1e-6 or abs(r.price_extreme / extreme - 1) > 1e-6
                       or abs(move - r.move_pct) > 0.02)
    wrong = 0
    for tf, g in master.groupby("timeframe"):
        df = load(tf)
        i = df.index.get_indexer(g.start_utc)
        j = df.index.get_indexer(g.end_utc)
        close, high, low = (df[c].to_numpy(float) for c in ("close", "high", "low"))
        for r, a, b in zip(g.itertuples(), i, j):
            extreme = high[a + 1: b + 1].max() if r.direction == "PUMP" else low[a + 1: b + 1].min()
            wrong += int(a < 0 or b <= a or abs(r.price_start / close[a] - 1) > 1e-6
                         or abs((extreme / close[a] - 1) * 100 - r.move_pct) > 0.02)
    out["event_check"] = {"events": int(len(master)), "mismatches": wrong}
    print("event check (time, price, move of every joined event)", out["event_check"], flush=True)
    out["raw_check"] = {"booms": int(len(booms)), "mismatches": bad}
    print("raw check", out["raw_check"], flush=True)
    # 2. completeness: did the finder miss qualifying moves? (separately written rule, 1h, 4h, 1d)
    out["completeness"] = {}
    for tf in ("1d", "4h", "1h", "15m"):
        df = load(tf)
        inside = qualifying(df, tf)
        covered = np.zeros(len(df), dtype=bool)
        window = events.RULES[tf][0]
        for r in booms[booms.timeframe == tf].itertuples():
            a, b = df.index.get_indexer([r.start_utc, r.end_utc])
            covered[max(a - window, 0): b + window + 1] = True  # a listed boom accounts for its neighbourhood
        out["completeness"][tf] = {"candles_in_a_qualifying_move": int(inside.sum()),
                                   "not_near_any_listed_boom": int((inside & ~covered).sum())}
        print("completeness", tf, out["completeness"][tf], flush=True)
    # 3. a different yardstick: are the biggest hourly candles inside listed booms?
    h = load("1h")
    ret = h.close.pct_change().abs()
    top = ret[ret >= ret.quantile(0.999)]
    near = [((booms.start_utc <= t) & (booms.end_utc >= t - pd.Timedelta("1h"))).any() for t in top.index]
    out["biggest_hourly_candles"] = {"count": int(len(top)), "inside_a_listed_boom": int(sum(near))}
    print("biggest hourly candles", out["biggest_hourly_candles"], flush=True)
    # 4. another exchange
    big = master[master.move_pct.abs() >= 5]
    rows = []
    for e in big.reindex(big.move_pct.abs().sort_values(ascending=False).index).head(30).itertuples():
        t0 = e.start_utc + pd.Timedelta(minutes=MINUTES[e.timeframe])
        t1 = e.end_utc + pd.Timedelta(minutes=MINUTES[e.timeframe])
        seconds = (t1 - t0).total_seconds()
        gran = 60 if seconds <= 290 * 60 else 300 if seconds <= 290 * 300 else 3600
        url = ("https://api.exchange.coinbase.com/products/BTC-USD/candles?"
               f"granularity={gran}&start={(t0 - pd.Timedelta(seconds=gran)).strftime('%Y-%m-%dT%H:%M:%SZ')}"
               f"&end={t1.strftime('%Y-%m-%dT%H:%M:%SZ')}")
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "research-client"})
            with urllib.request.urlopen(req, timeout=60) as r:
                c = pd.DataFrame(json.loads(r.read()), columns=["t", "low", "high", "open", "close", "volume"]).sort_values("t")
            before = c[c.t < int(t0.timestamp())]
            inside = c[(c.t >= int(t0.timestamp())) & (c.t < int(t1.timestamp()))]
            far = inside.high.max() if e.direction == "PUMP" else inside.low.min()
            rows.append({"date": str(e.start_utc)[:16], "binance_pct": e.move_pct,
                         "coinbase_pct": round(float(far / before.close.iloc[-1] - 1) * 100, 2)})
        except Exception as exc:
            rows.append({"date": str(e.start_utc)[:16], "error": type(exc).__name__})
        time.sleep(0.4)
    got = [r for r in rows if "coinbase_pct" in r]
    diff = [abs(r["coinbase_pct"] - r["binance_pct"]) for r in got]
    out["coinbase"] = {"checked": len(got), "errors": len(rows) - len(got),
                       "same_direction": sum((r["coinbase_pct"] > 0) == (r["binance_pct"] > 0) for r in got),
                       "median_abs_diff": round(float(np.median(diff)), 3) if diff else None,
                       "over_1_point": sum(d > 1 for d in diff), "rows": rows}
    print("coinbase", {k: v for k, v in out["coinbase"].items() if k != "rows"}, flush=True)
    # 5. the ETH findings, now on a different coin and 7 years: do they hold? (with baselines)
    ge3 = master[master.move_pct.abs() >= 3]
    days = (master.start_utc.max() - master.start_utc.min()).days
    hours = ge3.start_utc.dt.hour
    hourly_range = (h.high - h.low) / h.close
    by_year = []
    for year, g in ge3.groupby(ge3.start_utc.dt.year):
        yr = hourly_range[hourly_range.index.year == year]
        by_year.append({"year": int(year), "events_3pct": int(len(g)),
                        "pumps": int((g.direction == "PUMP").sum()),
                        "us_hours_share": round(float(g.start_utc.dt.hour.between(12, 16).mean()), 3),
                        "us_hours_range_share": round(float(yr[(yr.index.hour >= 12) & (yr.index.hour < 17)].sum() / yr.sum()), 3),
                        **{f"cluster_{k}": v for k, v in audit.clustering_baseline(g.start_utc, 365).items()
                           if k in ("observed", "random_mean")}})
    out["replication"] = {"events_3pct": int(len(ge3)),
                          "us_hours_share": round(float(((hours >= 12) & (hours < 17)).mean()), 3),
                          "clustering": audit.clustering_baseline(ge3.start_utc, days), "by_year": by_year}
    print("replication", {k: v for k, v in out["replication"].items() if k != "by_year"})
    for row in by_year:
        print("  ", row)
    (OUT / "verify.json").write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")


if __name__ == "__main__":
    {"find": find_all, "verify": verify}[sys.argv[1]]()
