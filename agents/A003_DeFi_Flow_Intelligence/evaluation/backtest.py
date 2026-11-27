"""Walk-forward backtest + threshold calibration for DET-DEFI-FLOW-01 on REAL DeFiLlama history (layer: evaluation).

Method (honest by construction):
- Same scoring as the detector: robust z of today's flow ratio vs the trailing `baseline_window` usable ratios.
- Labels: DeFiLlama /hacks (>= $1M, mapped to a listed protocol, 2021+). Positive window: event day -1d .. +3d.
  Negatives: scored days outside [event-14d, event+30d] of any event of the SAME protocol.
- Time split: calibrate on TRAIN (days < SPLIT) only; report TEST (days >= SPLIT) untouched by the choice.
- Calibration rule: among (z_cutoff, min_abs) cells whose TRAIN false-alert rate per protocol-day <= budget,
  choose max TRAIN recall (ties -> stricter). The result is a measurement, not a promotion: maturity stays
  `implemented` until the operator decides (AGENTS.md section 10).
"""
from __future__ import annotations

import json
import math
from collections import defaultdict
from datetime import datetime, timezone

from agents.A003_DeFi_Flow_Intelligence.core.robust import robust_z
from agents.A003_DeFi_Flow_Intelligence.evaluation import dataset as d

DAY = 86400
SPLIT = int(datetime(2025, 1, 1, tzinfo=timezone.utc).timestamp())
Z_GRID = [3, 4, 5, 6, 8, 10, 15, 25, 40]
ABS_GRID = [0.0, 0.02, 0.05, 0.1, 0.2]
DIRECTIONS = ["both", "outflow"]


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    den = 1 + z * z / n
    mid = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, mid - half), min(1.0, mid + half))


def scored_days(rows: list, window: int, need: int, mad_floor: float):
    """Yield (ts, z, ratio, dtvl_ratio) for each day with >= need prior usable ratios."""
    ratios = [r[1] for r in rows]
    for i in range(need, len(rows)):
        hist = ratios[max(0, i - window):i]
        z = robust_z(hist, ratios[i], mad_floor)
        yield rows[i][0], z, ratios[i], rows[i][3]


def evaluate(window: int = 90, need: int = 56, mad_floor: float = 0.001, budget: float = 0.005,
             since: int = d.__dict__.get("SINCE", 1609459200), split: int = SPLIT) -> dict:
    hacks, protos = d.index()
    cats = {p["slug"]: p.get("category") for p in protos if p.get("slug")}
    events = [e for e in d.labelled_events(hacks, protos) if e["date"] >= since and cats.get(e["slug"]) not in d.EXCLUDE_CATEGORIES]
    ev_by = defaultdict(list)
    for e in events:
        ev_by[e["slug"]].append(e)
    # collect per-protocol scored days
    days: dict[str, list] = {}
    for p in protos:
        s = p.get("slug")
        rows = d._load(f"series_{s}.json") if s else None
        if rows:
            days[s] = list(scored_days(rows, window, need, mad_floor))
    # label days
    neg, pos_events, not_eval = [], [], 0
    for slug, sd in days.items():
        evs = ev_by.get(slug, [])
        for ts, z, ratio, dt in sd:
            if any(e["date"] - 14 * DAY <= ts <= e["date"] + 30 * DAY for e in evs):
                continue
            neg.append((ts, z, ratio, dt))
        for e in evs:
            window_days = [(ts, z, ratio, dt) for ts, z, ratio, dt in sd if e["date"] - DAY <= ts <= e["date"] + 3 * DAY]
            if window_days:
                pos_events.append((e, window_days))
            else:
                not_eval += 1
    n_proto = len(days)

    def alerts(day, zc, ma, di="both"):
        _, z, ratio, _ = day
        if z is None or abs(z) < zc or abs(ratio) < ma:
            return False
        return ratio < 0 if di == "outflow" else True

    def detected(wd, zc, ma, di="both"):
        return any(alerts(x, zc, ma, di) and x[2] < 0 for x in wd)       # a hack must show as an OUTFLOW

    def cell(zc, ma, lo, hi, di="both"):
        negs = [x for x in neg if lo <= x[0] < hi]
        fa = sum(alerts(x, zc, ma, di) for x in negs)
        evs = [wd for e, wd in pos_events if lo <= e["date"] < hi]
        tp = sum(detected(wd, zc, ma, di) for wd in evs)
        return {"z": zc, "min_abs": ma, "direction": di, "false_alerts": fa, "neg_days": len(negs), "far": fa / len(negs) if negs else None,
                "far_ci": wilson(fa, len(negs)), "detected": tp, "events": len(evs), "recall": tp / len(evs) if evs else None,
                "recall_ci": wilson(tp, len(evs))}

    far, big = 0, 10 ** 18
    grid_train = [cell(z, m, 0, split, di) for z in Z_GRID for m in ABS_GRID for di in DIRECTIONS]
    ok = [c for c in grid_train if c["far"] is not None and c["far"] <= budget]
    chosen = max(ok, key=lambda c: (c["recall"] or 0, c["z"], c["min_abs"])) if ok else min(grid_train, key=lambda c: c["far"])
    test = cell(chosen["z"], chosen["min_abs"], split, big, chosen["direction"])
    meets_budget = bool(ok)
    default = cell(3, 0.0, split, big)

    # naive comparator: USD TVL drop (what the draft's FLOW-01 would have been); same budget logic
    def naive(th, lo, hi):
        negs = [x for x in neg if lo <= x[0] < hi and x[3] is not None]
        fa = sum(x[3] <= -th for x in negs)
        evs = [wd for e, wd in pos_events if lo <= e["date"] < hi]
        tp = sum(any(x[3] is not None and x[3] <= -th for x in wd) for wd in evs)
        return {"threshold": th, "far": fa / len(negs) if negs else None, "false_alerts": fa, "neg_days": len(negs),
                "recall": tp / len(evs) if evs else None, "detected": tp, "events": len(evs)}
    naive_grid = [naive(t, 0, split) for t in (0.05, 0.1, 0.15, 0.2, 0.3, 0.4)]
    nok = [c for c in naive_grid if c["far"] is not None and c["far"] <= budget]
    nchosen = max(nok, key=lambda c: (c["recall"] or 0, c["threshold"])) if nok else naive_grid[-1]
    return {"protocols_scored": n_proto, "events_total": len(events), "events_evaluable": len(pos_events),
            "events_not_evaluable": not_eval, "neg_days": len(neg), "budget": budget, "window": window, "need": need,
            "split": split, "any_cell_meets_budget_on_train": meets_budget, "train_chosen": chosen, "test_at_chosen": test, "test_at_default_z3": default,
            "naive_usd_tvl_train": nchosen, "naive_usd_tvl_test": naive(nchosen["threshold"], split, big),
            "grid_train": grid_train}


def inflow_far(split: int = SPLIT, window: int = 90, need: int = 56, mad_floor: float = 0.001, budget: float = 0.005) -> dict:
    """INFLOW side: there are NO labelled inflow events, so only the false-alert rate is measurable (recall is not).
    Calibrate on days < split to the budget (largest min-size at smallest z that stays under it), report days >= split."""
    hacks, protos = d.index()
    days = []
    for p in protos:
        rows = d._load(f"series_{p['slug']}.json") if p.get("slug") else None
        if rows:
            days += [x for x in scored_days(rows, window, need, mad_floor) if x[1] is not None and x[2] > 0]
    allp = sum(1 for p in protos if p.get("slug") and d._load(f"series_{p['slug']}.json"))
    cells = []
    for z in Z_GRID:
        for m in ABS_GRID:
            tr = [x for x in days if x[0] < split]
            fa = sum(x[1] >= z and x[2] >= m for x in tr)
            cells.append((fa, z, m))
    # denominator = ALL scored days (an alert is judged against every day, inflow or not)
    tot_train = tot_test = 0
    for p in protos:
        rows = d._load(f"series_{p['slug']}.json") if p.get("slug") else None
        if rows:
            for x in scored_days(rows, window, need, mad_floor):
                tot_train += x[0] < split
                tot_test += x[0] >= split
    ok = [(fa / tot_train, z, m) for fa, z, m in cells if fa / tot_train <= budget]
    far, z, m = min(ok, key=lambda c: (c[1], c[2]))          # loosest cell inside the budget
    te = sum(x[0] >= split and x[1] >= z and x[2] >= m for x in days)
    return {"z": z, "min_abs": m, "train_far": far, "test_far": te / tot_test, "test_alerts": te, "test_days": tot_test, "protocols": allp}


def multi_split(years=(2023, 2024, 2025)) -> list[dict]:
    """Repeat calibrate-on-past / test-on-later for several cutoffs: is the chosen rule stable, or a one-split fluke?"""
    out = []
    for y in years:
        r = evaluate(split=int(datetime(y, 1, 1, tzinfo=timezone.utc).timestamp()))
        r.pop("grid_train")
        out.append({"cutoff": y, "train": r["train_chosen"], "test": r["test_at_chosen"], "naive_test": r["naive_usd_tvl_test"], "meets": r["any_cell_meets_budget_on_train"]})
    return out


def main() -> int:
    import sys
    if "--inflow" in sys.argv:
        print(json.dumps(inflow_far(), indent=1))
        return 0
    if "--multi" in sys.argv:
        for m in multi_split():
            t, n = m["test"], m["naive_test"]
            print(f"cutoff {m['cutoff']}: z>={m['train']['z']} abs>={m['train']['min_abs']} {m['train']['direction']} | test far={t['far']:.4f} recall={t['detected']}/{t['events']} | naive far={n['far']:.4f} recall={n['detected']}/{n['events']}")
        return 0
    r = evaluate()
    g = r.pop("grid_train")
    print(json.dumps(r, indent=1, default=str))
    print("train grid (z, min_abs, direction, far, recall):")
    for c in g:
        print(f"  z={c['z']:>2} abs={c['min_abs']:<4} {c['direction']:<7} far={c['far']:.4f} recall={c['recall'] if c['recall'] is None else round(c['recall'],2)} ({c['detected']}/{c['events']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
