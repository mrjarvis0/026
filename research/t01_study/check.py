"""Try to break the threshold result. python check.py <1-minute csv>   (robustness only; verdict unchanged)"""
import sys

import numpy as np

import replay

o, h, l, c, atr, score, date = replay.prepare(sys.argv[1], 15)
split = int(0.6 * len(c))
halves = {"train": (250, split), "holdout": (split, len(c))}

print("1) where the money goes, app threshold 2.1 (15 minute bars)")
for name, (a, b) in halves.items():
    r = replay.simulate(o, h, l, c, atr, score, threshold=2.1, warmup=a, end=b)
    s = replay.summarize(r)
    print(f"   {name:<8} trades {s['n']}  fees paid {s['fees']:.0f}$  net result {s['total']:.0f}$  "
          f"(fees alone would be {s['fees'] / (s['n'] * (replay.START / 3)) * 100:.2f}% of a third of the wallet per trade)")

print("2) random entries, same stops/targets/fees (if signal has no edge, T01 should look like this)")
for name, (a, b) in halves.items():
    gross, net, n = [], [], []
    for seed in range(8):
        rnd = np.random.default_rng(seed).normal(0, 1.4, len(c))
        s = replay.summarize(replay.simulate(o, h, l, c, atr, rnd, threshold=2.1, warmup=a, end=b))
        gross.append(s["gross_pct"]); net.append(s["exp_pct"]); n.append(s["n"])
    t = replay.summarize(replay.simulate(o, h, l, c, atr, score, threshold=2.1, warmup=a, end=b))
    print(f"   {name:<8} random: gross {np.mean(gross):+.3f}% net {np.mean(net):+.3f}% (trades about {int(np.mean(n))}) | "
          f"T01: gross {t['gross_pct']:+.3f}% net {t['exp_pct']:+.3f}%")

print("3) is it the exits? same T01 entries, exit only by sell signal or after 16 bars (no stop/target)")
def hold_n(th, a, b, n=16):
    cash, pos, pct = replay.START, None, []
    for k in range(a, b - n - 1):
        if pos is None and score[k] >= th and atr[k] > 0:
            pct.append(((o[k + 1 + n] * (1 - replay.SLIP * 0) / (o[k + 1])) - 1) * 100 - 0.2)
    return np.array(pct)
for name, (a, b) in halves.items():
    p = hold_n(2.1, a, b)
    print(f"   {name:<8} per-trade net {p.mean():+.3f}% over {len(p)} entries (overlapping, indicative only)")

print("4) what T01's vote says about the next 16 bars, by score bucket (holdout, gross, no fees)")
a, b = halves["holdout"]
fwd = np.full(len(c), np.nan); fwd[:-17] = c[16:-1] / o[1:-16] - 1
for lo, hi in ((-9, -2), (-2, 0), (0, 2), (2, 9)):
    m = (score[a:b] >= lo) & (score[a:b] < hi) & ~np.isnan(fwd[a:b])
    print(f"   score {lo:>2}..{hi:<2}: {m.sum():>6} bars, mean next-16-bar move {np.nanmean(fwd[a:b][m]) * 100:+.3f}%")
