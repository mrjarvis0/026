"""Exploration only, 2018-2024 (the holdout is NOT read again): does the bounce depend on the daily trend?
python research/eth_reversal/regime.py <cache>"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run import load, part  # noqa: E402
from strategy import hold_trades, signals  # noqa: E402

eth = load("ETHUSDT", Path(sys.argv[1]))
day = eth["time"].dt.floor("D")
daily = eth.groupby(day)["close"].last()
up = (daily > daily.rolling(50).mean()).shift(1, fill_value=False)          # completed days only
up_at = day.map(up).to_numpy(dtype=bool)
a, b = part(eth, "train")[0], part(eth, "validation")[1]                    # 2018-01 .. 2024-12, nothing later
print("2018-2024 only | mean net per trade (after 0.30% cost), 24 h hold, 5% disaster stop")
for D, V in ((0.03, 2), (0.04, 2), (0.05, 2)):
    at = [i for i in signals(eth, D, V, "green") if a <= i < b]
    for label, keep in (("daily trend UP  ", True), ("daily trend DOWN", False)):
        t = hold_trades(eth, [i for i in at if up_at[i] == keep], stop=0.05)
        x = np.array([q["net"] for q in t])
        by_year = pd.Series(x, index=[eth["time"].iat[q["signal"]].year for q in t]).groupby(level=0).mean()
        print(f"  drop {D:.0%} vol {V}x | {label}: trades {len(x):>4}  net {100 * x.mean():+.3f}%  "
              f"win {100 * np.mean(x > 0):.0f}%  years positive {int((by_year > 0).sum())}/{len(by_year)}")
