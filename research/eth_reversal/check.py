"""Try to break the result.  python research/eth_reversal/check.py <cache>   (diagnostics, verdict unchanged)"""
import itertools
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run import load, part  # noqa: E402
from strategy import signals, simulate  # noqa: E402

eth = load("ETHUSDT", Path(sys.argv[1]))
day = pd.Timestamp("2026-12-11", tz="UTC")

print("1) which of the 96 rules fire on the 11 Dec event, and what that one trade did")
caught = []
for D, V, trig in itertools.product((0.02, 0.03, 0.04, 0.05), (2, 3, 5), ("green", "break")):
    for i in signals(eth, D, V, trig):
        t = eth["time"].iloc[i]
        if day <= t < day + pd.Timedelta(days=1) and 14 <= t.hour <= 16:
            r = simulate(eth, [i], 3, 32)
            caught.append((D, V, trig, f"{t:%H:%M}Z", r[0] if r else None))
for D, V, trig, when, r in caught:
    print(f"   drop {D:.0%} vol {V}x {trig:<5} fires {when}: " + (f"{r['reason']}, net {100 * r['net']:+.2f}%" if r else "still open"))
if not caught:
    print("   none")
b = eth.index[eth["time"] == pd.Timestamp("2026-12-11 15:00", tz="UTC")][0]
drop = eth["close"].iloc[b] / eth["high"].iloc[b - 11:b + 1].max() - 1
print(f"   (at the 15:00Z bar the 3 h drop was {100 * drop:.2f}%)")

print("2) why trades lose: exits of the rule as seen, train+validation")
a, c = part(eth, "train")[0], part(eth, "validation")[1]
tr = [t for t in simulate(eth, signals(eth, 0.03, 3, "green"), 3, 32) if a <= t["signal"] < c]
n = Counter(t["reason"] for t in tr)
print("   " + ", ".join(f"{k} {100 * v / len(tr):.0f}%" for k, v in n.most_common()))
stops = [t for t in tr if t["reason"] == "stop"]
print(f"   median stop distance {100 * np.median([1 - t['stop'] / t['entry'] for t in tr]):.2f}% of price")

print("3) does the price bounce at all after the signal? no stop/target, gross, 2018-2024 only (not the holdout)")
o, close = eth["open"].to_numpy(), eth["close"].to_numpy()
rng = np.random.default_rng(0)
base = rng.choice(np.arange(a + 100, c - 100), 3000)
for D, V, trig in ((0.02, 3, "green"), (0.03, 3, "green"), (0.05, 2, "green"), (0.03, 3, "break")):
    at = [i for i in signals(eth, D, V, trig) if a <= i < c - 100]
    out = []
    for h in (4, 16, 96):
        sig = np.array([close[i + h] / o[i + 1] - 1 for i in at])
        ran = np.array([close[i + h] / o[i + 1] - 1 for i in base])
        out.append(f"{h // 4:>2}h {100 * sig.mean():+.3f}% (random {100 * ran.mean():+.3f}%)")
    print(f"   drop {D:.0%} vol {V}x {trig:<5} n={len(at):>4}: " + " | ".join(out))
print("   cost of one round trip: 0.300%")
