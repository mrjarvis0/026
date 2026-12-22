"""How many patterns there are in all the data, and after how many price came back to the counter candles. A count,
not a trade: no stop, no fees. The run itself is the trend (version B of PREREGISTRATION.md).

    python -I research/ccz/count.py <folder of the 14 old coins> <folder of HOME and 龙虾>

Writes counts.md next to this file. Offline.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pullback as p  # noqa: E402


def count(folder, coin, tf, rng):
    h, l, c, a, ts, days, zoned = p.zones(folder, coin, tf, rng, trend_rule=False)
    frames = {1: (-h, l), -1: (l, -h)}
    out = []
    for real, _, q, way, _, top, bottom in zoned:
        neg_hi, lo = frames[way]
        t, b = (top, bottom) if way == 1 else (-bottom, -top)
        away, back = p.comeback(neg_hi, lo, q, t, b, a[q])
        out.append((real, coin, away, np.nan if back is None else back, len(c) - 1 - q, p.first_at(lo, q + 1, t) is not None))
    return pd.DataFrame(out, columns=["real", "coin", "away", "back", "room", "touched"])


def line(name, t):
    real, fake = t[t.real == 1], t[t.real == 0]
    gone, fake_gone = real[real.away], fake[fake.away]
    within = lambda n: f"{100 * float((gone[gone.room >= n].back <= n).mean()):.0f} %"  # noqa: E731
    return (f"| {name} | {len(real):,} | {len(gone):,} | {int(gone.back.notna().sum()):,} ({100 * float(gone.back.notna().mean()):.0f} %) | "
            f"{within(50)} | {within(200)} | {100 * float(fake_gone.back.notna().mean()):.0f} % | {100 * float(real.touched.mean()):.0f} % |")


if __name__ == "__main__":
    old, fresh = Path(sys.argv[1]), Path(sys.argv[2])
    rng, per = np.random.default_rng(p.study.SEED), {}
    for tf in p.study.TFS:
        per[tf] = pd.concat([count(folder, coin, tf, rng) for folder, coins in ((old, p.study.COINS), (fresh, p.gap.NEW)) for coin in coins],
                            ignore_index=True)
        print(tf, "done", flush=True)
    head = ["| chart | patterns | price got 2 candles away | came back to the candle, ever | within 50 candles | within 200 | fake zone, ever | any touch, no distance asked |",
            "|---|---|---|---|---|---|---|---|"]
    lines = ["# CCZ: how often price came back to the counter candles", "",
             "Up and down together. 14 spot coins (2 years), HOMEUSDT and 龙虾USDT (from listing). The same history is counted once per",
             "timeframe, so the total is a count of chart patterns, not of separate events.", "", "## All 16 coins", "", *head]
    lines += [line(tf, t) for tf, t in per.items()] + [line("total", pd.concat(per.values()))]
    lines += ["", "## HOMEUSDT alone", "", *head] + [line(tf, t[t.coin == "HOME"]) for tf, t in per.items()]
    lines += [line("total", pd.concat([t[t.coin == "HOME"] for t in per.values()]))]
    Path(__file__).with_name("counts.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("written")
