"""Descriptive only (same recipe, nothing tuned): how early are the alerts?

For holdout alerts that were followed by a boom: how long until the barrier was reached, and how much
had the price already moved before the alert (last 4 bars, in units of that boom barrier).
"""
import json

import numpy as np
import pandas as pd

import boom
from explore import CONFIGS, K, dataset

BAR_MIN = {"1m": 1, "15m": 15, "1h": 60}


def run(name: str) -> dict:
    tf, horizon, floor = CONFIGS[name]
    x, y, times, symbols, horizon, bar = dataset(name)
    train, _, hold = boom.split(times, horizon * bar)
    mag = boom._model("trees").fit(x[train], (y != 0).astype(float)[train])
    cut = np.quantile(mag.predict_proba(x[train])[:, 1], 0.98)
    t, s = times[hold].reset_index(drop=True), symbols[hold]
    alert = boom.decluster(mag.predict_proba(x[hold])[:, 1] >= cut, s, horizon)
    wait, moved = [], []
    for symbol in pd.unique(s):
        df = boom.load(symbol, tf)
        close, high, low = (df[c].to_numpy(float) for c in ("Close", "High", "Low"))
        sigma = np.log(df.Close).diff().rolling(boom.LONG).std().to_numpy()
        barrier = np.maximum(K * sigma * np.sqrt(horizon), floor)
        for i in df.index.get_indexer(pd.DatetimeIndex(t[alert & (s == symbol)])):
            for step in range(1, horizon + 1):
                if i + step >= len(df):
                    break
                if high[i + step] >= close[i] * (1 + barrier[i]) or low[i + step] <= close[i] * (1 - barrier[i]):
                    wait.append(step)
                    moved.append(abs(close[i] / close[i - 4] - 1) / barrier[i])
                    break
    wait, moved = np.array(wait), np.array(moved)
    m = BAR_MIN[tf]
    return {"booms_after_alerts": int(len(wait)), "reached_in_first_bar": float((wait == 1).mean()),
            "median_minutes_to_barrier": float(np.median(wait) * m),
            "already_moved_median_share_of_barrier": float(np.median(moved)),
            "share_already_moved_over_half": float((moved >= 0.5).mean()),
            "share_still_calm_under_quarter": float((moved < 0.25).mean())}


if __name__ == "__main__":
    boom.log_holdout({"recipe": "timing.py (descriptive, no tuning)", "configs": ["15m_ahead_1h", "1m_ahead_15m", "1h_ahead_4h"]})
    result = {}
    for name in ("15m_ahead_1h", "1m_ahead_15m", "1h_ahead_4h"):
        result[name] = r = run(name)
        print(name, json.dumps({k: round(v, 3) for k, v in r.items()}), flush=True)
    (boom.HERE / "results" / "timing.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
