"""What is different in the bars before a boom? Uses the TRAIN part only.

    python explore.py            -> prints a table, writes results/explore.json
"""
import json
import time

import numpy as np
import pandas as pd

import boom

# (timeframe, horizon in bars, smallest move that counts)
CONFIGS = {
    "15m_ahead_1h": ("15m", 4, 0.007),
    "15m_ahead_4h": ("15m", 16, 0.015),
    "1h_ahead_4h": ("1h", 4, 0.015),
    "1h_ahead_24h": ("1h", 24, 0.03),
    "1m_ahead_15m": ("1m", 15, 0.004),
    "1m_ahead_60m": ("1m", 60, 0.008),
}
K = 3.0
BAR = {"1m": pd.Timedelta("1min"), "15m": pd.Timedelta("15min"), "1h": pd.Timedelta("1h")}


def dataset(name: str):
    tf, horizon, floor = CONFIGS[name]
    btc = boom.load("BTC", tf)
    xs, ys, ts, ss = [], [], [], []
    for symbol in boom.SYMBOLS:
        df = boom.load(symbol, tf)
        if df is None:
            continue
        x = boom.features(df, btc)
        y = boom.labels(df, horizon, K, floor)
        keep = (x.notna().all(axis=1) & y.notna()).to_numpy()
        xs.append(x[keep].astype("float32"))
        ys.append(y[keep].to_numpy(np.int8))
        ts.append(df.index[keep])
        ss.append(np.full(int(keep.sum()), symbol))
    x = pd.concat(xs, ignore_index=True)
    times = pd.Series(ts[0].append(ts[1:]))
    return x, np.concatenate(ys), times, np.concatenate(ss), horizon, BAR[tf]


def explore(name: str) -> dict:
    x, y, times, symbols, horizon, bar = dataset(name)
    train, _, _ = boom.split(times, horizon * bar)
    x, y = x[train], y[train]
    any_boom = (y != 0).astype(float)
    base = float(any_boom.mean())
    out = {"rows": int(len(y)), "base_rate": base, "up_rate": float((y == 1).mean()),
           "down_rate": float((y == -1).mean()), "features": {}}
    for col in x.columns:
        if col in ("hour_sin", "hour_cos", "weekend"):
            continue
        v = x[col].to_numpy()
        lo, hi = np.quantile(v, [0.1, 0.9])
        row = {}
        for side, mask in (("low", v <= lo), ("high", v >= hi)):
            n_boom = int((y[mask] != 0).sum())
            row[side] = {"lift": float(any_boom[mask].mean() / base),
                         "up_share": float((y[mask] == 1).sum() / n_boom) if n_boom else None}
        out["features"][col] = row
    return out


if __name__ == "__main__":
    (boom.HERE / "results").mkdir(exist_ok=True)
    result = {}
    for name in CONFIGS:
        t0 = time.time()
        result[name] = r = explore(name)
        print(f"\n== {name}: rows {r['rows']}  boom in {r['base_rate']:.2%} (up {r['up_rate']:.2%}, "
              f"down {r['down_rate']:.2%})  [{time.time() - t0:.0f}s]")
        ranked = sorted(((max(v['low']['lift'], v['high']['lift']), c, v) for c, v in r["features"].items()),
                        reverse=True)
        for best, col, v in ranked[:5]:
            side = "low" if v["low"]["lift"] >= v["high"]["lift"] else "high"
            print(f"   {col:14} {side:4} 10%: {best:4.1f}x more booms, of which up {v[side]['up_share']:.0%}")
        ups = [(abs((v[s]['up_share'] or 0.5) - 0.5), c, s, v[s]) for c, v in r["features"].items()
               for s in ("low", "high")]
        edge, col, side, d = max(ups)
        print(f"   strongest direction tilt: {col} {side} 10% -> up {d['up_share']:.0%} of booms ({d['lift']:.1f}x)")
    (boom.HERE / "results" / "explore.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
