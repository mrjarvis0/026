"""Rules: PREREG_2.md.  python research/eth_reversal/run2.py <cache>"""
import itertools
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run import load, part  # noqa: E402
from strategy import hold_trades, signals  # noqa: E402

PARTS = ("train", "validation", "holdout")


def block_interval(df, trades) -> tuple[float, float]:
    """95 % range of the mean, resampling whole calendar months (dumps cluster)."""
    months = {}
    for t in trades:
        months.setdefault(df["time"].iat[t["signal"]].strftime("%Y-%m"), []).append(t["net"])
    blocks = list(months.values())
    rng = np.random.default_rng(0)
    means = [np.mean(np.concatenate([blocks[i] for i in rng.integers(0, len(blocks), len(blocks))])) for _ in range(3000)]
    return float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def inside(df, trades, name):
    a, b = part(df, name)
    return [t for t in trades if a <= t["signal"] < b]


def line(df, trades) -> str:
    if not trades:
        return "no trades"
    x = np.array([t["net"] for t in trades])
    lo, hi = block_interval(df, trades)
    return (f"trades {len(x):>4}  win {100 * np.mean(x > 0):>4.1f}%  net/trade {100 * x.mean():+.3f}%  "
            f"total {100 * (np.prod(1 + x) - 1):+7.1f}%  range [{100 * lo:+.3f}, {100 * hi:+.3f}]")


def name_of(r):
    D, V, S = r
    return f"drop {D:.0%}, volume {V}x, {'no stop' if S is None else f'disaster stop {S:.0%}'}, hold 24 h"


def main() -> None:
    cache = Path(sys.argv[1])
    eth = load("ETHUSDT", cache)
    rows = []
    for D, V, S in itertools.product((0.03, 0.04, 0.05), (2, 3), (0.05, 0.08, None)):
        tr = hold_trades(eth, signals(eth, D, V, "green"), stop=S)
        rows.append(((D, V, S), tr))
    print("=== all 18 rules (mean net per trade / trades)")
    print(f"  {'rule':<55} {'train':>16} {'validation':>16} {'holdout':>16}")
    for r, tr in rows:
        cells = []
        for n in PARTS:
            x = [t["net"] for t in inside(eth, tr, n)]
            cells.append(f"{100 * np.mean(x):+.3f}% /{len(x):>4}" if x else "-")
        print(f"  {name_of(r):<55} " + " ".join(f"{c:>16}" for c in cells))

    ok = [(r, tr) for r, tr in rows if len(inside(eth, tr, "train")) >= 100
          and np.mean([t["net"] for t in inside(eth, tr, "validation")] or [-1]) > 0]
    print(f"\n=== choice: {len(ok)} rules have 100+ train trades and a positive validation")
    if not ok:
        print("  none qualifies - VERDICT: FAIL")
        return
    rule, tr = max(ok, key=lambda rt: np.mean([t["net"] for t in inside(eth, rt[1], "train")]))
    print(f"  chosen: {name_of(rule)}")
    for n in PARTS:
        print(f"  {n:<10} {line(eth, inside(eth, tr, n))}")
    hold = inside(eth, tr, "holdout")
    x = np.array([t["net"] for t in hold])
    lo, _ = block_interval(eth, hold)
    print(f"  PRE-REGISTERED VERDICT (2nd read of the holdout): {'PASS' if len(x) >= 30 and x.mean() > 0 and lo > 0 else 'FAIL'}")

    a, b = part(eth, "holdout")
    means = []
    for seed in range(20):
        at = np.sort(np.random.default_rng(seed).choice(np.arange(a, b - 100), size=max(len(hold), 30), replace=False))
        means.append(np.mean([t["net"] for t in hold_trades(eth, at, stop=rule[2]) if t["signal"] < b]))
    print(f"  random entries, same exit, holdout: {100 * np.mean(means):+.3f}% (range {100 * min(means):+.3f} to "
          f"{100 * max(means):+.3f}); the rule beat {sum(x.mean() > m for m in means)} of 20")

    print("\n=== the frozen rule on coins that played no part in choosing it")
    for s in ("BTCUSDT", "SOLUSDT"):
        d = load(s, cache)
        t = hold_trades(d, signals(d, rule[0], rule[1], "green"), stop=rule[2])
        for n in PARTS:
            print(f"  {s} {n:<10} {line(d, inside(d, t, n))}")

    print("\n=== the 11 Dec event under this rule")
    for t in tr:
        if str(eth["time"].iat[t["signal"]])[:10] == "2026-12-11":
            print(f"  signal {eth['time'].iat[t['signal']]:%H:%M}Z entry {t['entry']:.2f} (still open or "
                  f"{100 * t['net']:+.2f}% {t['reason']})")
            break
    else:
        print("  not triggered (3 h drop was -2.69 %) or the 24 h exit has not happened yet")


if __name__ == "__main__":
    main()
