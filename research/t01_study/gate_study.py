"""Rules: PREREG_GATE.md.  python gate_study.py <1-minute BTC csv>"""
import sys

import numpy as np
import pandas as pd

import replay

o, h, l, c, atr, score, date = replay.prepare(sys.argv[1], 15)
split = int(0.6 * len(c))
day = pd.to_datetime(pd.Series(date), utc=True).dt.floor("D").to_numpy()
daily = pd.Series(c, index=day).groupby(level=0).last()
cond_day = (daily > daily.rolling(50).mean()).shift(1, fill_value=False)      # only COMPLETED days count
allow = cond_day.reindex(day).to_numpy(dtype=bool)

def trend_alone(a, b):
    """Long while the condition holds, cash otherwise; 0.1 % per switch; days inside [a, b)."""
    days = pd.Index(day[a:b]).unique()
    eq, held = replay.START, False
    for d in days:
        want = bool(cond_day.loc[d])
        if want != held:
            eq *= 1 - replay.FEE
            held = want
        if held:
            i = daily.index.get_loc(d)
            eq *= daily.iloc[i] / daily.iloc[i - 1]
    return round(eq if not held else eq * (1 - replay.FEE), 1)

rows = {}
for name, (a, b) in {"train": (250, split), "holdout": (split, len(c))}.items():
    ref = {"hold": round(replay.START * c[b - 1] / o[a], 1), "trend": trend_alone(a, b),
           "in_trend_share": round(100 * allow[a:b].mean())}
    print(f"\n{name}: buy and hold {ref['hold']} | trend alone {ref['trend']} | do nothing 1000 | BTC above its 50-day average {ref['in_trend_share']}% of the time")
    for th in (1.0, 2.1):
        for label, kw in (("V0 as is", {}), ("V1 gate entries", {"allow": allow}),
                          ("V2 gate + exit", {"allow": allow, "force_exit": ~allow})):
            s = replay.summarize(replay.simulate(o, h, l, c, atr, score, threshold=th, warmup=a, end=b, **kw))
            rows[(name, th, label)] = s
            if not s["n"]:
                print(f"  thr {th} {label:<16} no trades"); continue
            print(f"  thr {th} {label:<16} trades {s['n']:>4}  win {s['win']:>4.1f}%  gross {s['gross_pct']:+.3f}%  net {s['exp_pct']:+.3f}%  "
                  f"total {s['total']:>7.1f}$  interval [{s['ci'][0]:+.3f}, {s['ci'][1]:+.3f}]")
    rows[(name, "ref")] = ref

print("\nPRE-REGISTERED DECISIONS (holdout)")
trend = rows[("holdout", "ref")]["trend"] - replay.START
best = -1e9
for th in (1.0, 2.1):
    base = rows[("holdout", th, "V0 as is")]
    for label in ("V1 gate entries", "V2 gate + exit"):
        s = rows[("holdout", th, label)]
        if not s["n"]:
            print(f"  thr {th} {label}: no trades"); continue
        works = s["exp_pct"] > 0 and s["total"] > 0 and s["ci"][0] > 0
        helps = s["total"] > base["total"]
        best = max(best, s["total"])
        print(f"  thr {th} {label:<16} works: {works} | helps vs V0: {helps} ({s['total']:+.1f} vs {base['total']:+.1f})")
print(f"  trend alone on the holdout: {trend:+.1f}$ ; best gated T01: {best:+.1f}$ -> "
      + ("T01 adds something to the trend rule" if best > trend else "T01's vote adds nothing to the trend rule: replace, do not gate"))
