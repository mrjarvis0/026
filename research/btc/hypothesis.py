"""Exploratory: "when top traders are unusually short, the next boom is usually UP".

The first study set the threshold on the whole period (hindsight). Here it is the bottom 5 % of the
TRAILING 90 days only, and each year is looked at separately.     python hypothesis.py
"""
import json

import numpy as np
import pandas as pd

import detector
import signals

f, _, _ = signals.load_all()
f = f[f.index >= detector.FIRST]
ev = detector.events_big()
y, way = detector.targets(f.index, ev.start_utc, np.where(ev.direction == "PUMP", 1, -1), 24)
threshold = f.top_trader_ls.rolling(24 * 90, min_periods=24 * 30).quantile(0.05).shift(1)
signal = (f.top_trader_ls <= threshold).to_numpy()
rows = []
for year in range(2021, 2027):
    m = (f.index.year == year)
    booms = m & (way != 0)
    hit = booms & signal
    days = f.index[hit].floor("D").nunique()
    rows.append({"year": year, "signal_boom_days": int(days),
                 "up_share_when_signal": round(float((way[hit] == 1).mean()), 3) if hit.any() else None,
                 "up_share_all_booms": round(float((way[booms] == 1).mean()), 3),
                 "boom_rate_when_signal": round(float(y[m & signal].mean()), 3) if (m & signal).any() else None,
                 "boom_rate_all": round(float(y[m].mean()), 3)})
    print(rows[-1])
(detector.OUT / "hypothesis_top_short.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")
