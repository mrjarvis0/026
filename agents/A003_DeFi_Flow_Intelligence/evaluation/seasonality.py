"""Does day-of-week seasonality matter for FLOW-01? (real cached histories; layer: evaluation)

Compares the shipped score (robust z vs trailing 90 days, all weekdays) with a weekday-matched baseline (same weekday
only, last 13 occurrences) at the chosen thresholds, on the same labels and the same time split.

    python -m agents.A003_DeFi_Flow_Intelligence.evaluation.seasonality
"""
from __future__ import annotations

from collections import defaultdict
from statistics import median

from agents.A003_DeFi_Flow_Intelligence.core.robust import robust_z
from agents.A003_DeFi_Flow_Intelligence.evaluation import backtest as b
from agents.A003_DeFi_Flow_Intelligence.evaluation import dataset as d


def _days(rows, matched: bool, window=90, need=56, floor=0.001):
    ratios = [r[1] for r in rows]
    for i in range(need, len(rows)):
        if matched:
            wd = (rows[i][0] // b.DAY) % 7
            hist = [ratios[j] for j in range(max(0, i - 91), i) if (rows[j][0] // b.DAY) % 7 == wd]
            z = robust_z(hist, ratios[i], floor) if len(hist) >= 8 else None
        else:
            z = robust_z(ratios[max(0, i - window):i], ratios[i], floor)
        yield rows[i][0], z, ratios[i]


def main() -> int:
    hacks, protos = d.index()
    cats = {p["slug"]: p.get("category") for p in protos if p.get("slug")}
    evs = [e for e in d.labelled_events(hacks, protos) if e["date"] >= 1609459200 and cats.get(e["slug"]) not in d.EXCLUDE_CATEGORIES]
    ev_by = defaultdict(list)
    for e in evs:
        ev_by[e["slug"]].append(e)
    dow_abs = defaultdict(list)
    out = {}
    for matched in (False, True):
        fa = nd = tp = ne = 0
        for p in protos:
            s = p.get("slug")
            rows = d._load(f"series_{s}.json") if s else None
            if not rows:
                continue
            if not matched:
                for r in rows:
                    dow_abs[(r[0] // b.DAY) % 7].append(abs(r[1]))
            sc = list(_days(rows, matched))
            for ts, z, ratio in sc:
                if ts < b.SPLIT or any(e["date"] - 14 * b.DAY <= ts <= e["date"] + 30 * b.DAY for e in ev_by[s]):
                    continue
                nd += 1
                fa += z is not None and abs(z) >= 8 and ratio <= -0.2
            for e in ev_by[s]:
                if e["date"] < b.SPLIT:
                    continue
                w = [x for x in sc if e["date"] - b.DAY <= x[0] <= e["date"] + 3 * b.DAY]
                if w:
                    ne += 1
                    tp += any(z is not None and abs(z) >= 8 and r <= -0.2 for _, z, r in w)
        out["weekday-matched" if matched else "trailing-90 (shipped)"] = (fa, nd, tp, ne)
    print("median |flow ratio| by weekday (0=Thu epoch):", {k: round(median(v), 5) for k, v in sorted(dow_abs.items())})
    for k, (fa, nd, tp, ne) in out.items():
        print(f"{k}: test far={fa}/{nd}={fa / nd:.4f} recall={tp}/{ne}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
