"""DRAIN-02 measurement on REAL daily pool-TVL history (layer: evaluation).

Labels: DeFiLlama /hacks events whose protocol slug equals a DeFiLlama yields `project` that still lists pools.
Survivorship caveat: /pools lists only live pools, so pools that were fully drained/delisted are absent; recall here is
an upper bound for 'drain visible in a still-listed pool'. Controls: pools of projects with no labelled event.
Same scoring as the detector (robust z of daily log liquidity change vs trailing window, drops only).

    python -m agents.A003_DeFi_Flow_Intelligence.evaluation.drain [--fetch --controls 80]
"""
from __future__ import annotations

import argparse
import json
import math

from agents.A003_DeFi_Flow_Intelligence.core.robust import robust_z
from agents.A003_DeFi_Flow_Intelligence.evaluation import dataset as d
from agents.A003_DeFi_Flow_Intelligence.evaluation.backtest import DAY, wilson
from agents.A003_DeFi_Flow_Intelligence.sensors import defillama
from agents.A003_DeFi_Flow_Intelligence.sensors.http import safe_pool_id

Z_GRID, DROP_GRID, BUDGET = [3, 4, 5, 6, 8, 10, 15], [0.0, 0.05, 0.1, 0.2], 0.005


def _targets(n_controls: int, per_project: int = 5):
    _, pools, protos = None, defillama.yield_pools()[1].get("data", []), None
    hacks, protos = d.index()
    cats = {p["slug"]: p.get("category") for p in protos if p.get("slug")}
    ev = [e for e in d.labelled_events(hacks, protos) if e["date"] >= 1609459200 and cats.get(e["slug"]) not in d.EXCLUDE_CATEGORIES]
    by_proj: dict[str, list] = {}
    for p in pools:
        if isinstance(p.get("tvlUsd"), (int, float)):
            by_proj.setdefault(p.get("project"), []).append(p)
    ev_slugs = {e["slug"] for e in ev}
    ev_pools = {s: sorted(by_proj[s], key=lambda p: -p["tvlUsd"])[:per_project] for s in ev_slugs if s in by_proj}
    ctrl = sorted((p for s, ps in by_proj.items() if s not in ev_slugs for p in ps), key=lambda p: -p["tvlUsd"])
    step = max(1, len(ctrl) // max(1, n_controls))
    return ev, ev_pools, ctrl[::step][:n_controls]


def _chart(pid: str, fetch: bool):
    name = f"pool_{pid}.json"
    c = d._load(name)
    if c is None and fetch:
        try:
            _, payload, _ = defillama.yield_chart(safe_pool_id(pid))
            c = [[int(__import__("datetime").datetime.fromisoformat(r["timestamp"].replace("Z", "+00:00")).timestamp()), float(r["tvlUsd"])]
                 for r in payload.get("data", []) if isinstance(r.get("tvlUsd"), (int, float)) and r["tvlUsd"] > 0]
            d._save(name, c)
        except Exception:
            return None
    return c


def _scored(rows, window=90, need=56):
    out, logs = [], []
    for (t0, a), (t1, b) in zip(rows, rows[1:]):
        if not 0.8 * DAY <= t1 - t0 <= 1.2 * DAY:
            continue
        logs.append((t1, math.log(b / a), a, b))
    for i in range(need, len(logs)):
        hist = [x[1] for x in logs[max(0, i - window):i]]
        out.append((logs[i][0], robust_z(hist, logs[i][1], 0.001), math.exp(logs[i][1]) - 1, logs[i][3]))
    return out


def run(n_controls: int = 80, fetch: bool = False, min_liq: float = 100_000) -> dict:
    ev, ev_pools, ctrl = _targets(n_controls) if fetch or d._load("drain_targets.json") is None else (None, None, None)
    if ev is not None:
        d._save("drain_targets.json", {"ev": ev, "ev_pools": {k: [p["pool"] for p in v] for k, v in ev_pools.items()}, "ctrl": [p["pool"] for p in ctrl]})
    t = d._load("drain_targets.json")
    ev, ev_pools, ctrl = t["ev"], t["ev_pools"], t["ctrl"]
    pos, neg, no_hist = [], [], 0
    for e in ev:
        for pid in ev_pools.get(e["slug"], []):
            rows = _chart(pid, fetch)
            sc = _scored(rows) if rows else []
            win = [x for x in sc if e["date"] - DAY <= x[0] <= e["date"] + 3 * DAY and x[3] >= min_liq]
            if win:
                pos.append(win)
            else:
                no_hist += 1
            neg += [x for x in sc if not (e["date"] - 14 * DAY <= x[0] <= e["date"] + 30 * DAY) and x[3] >= min_liq]
    for pid in ctrl:
        rows = _chart(pid, fetch)
        neg += [x for x in (_scored(rows) if rows else []) if x[3] >= min_liq]

    def alert(x, z, m):
        return x[1] is not None and x[1] <= -z and -x[2] >= m

    cells = []
    for z in Z_GRID:
        for m in DROP_GRID:
            fa, tp = sum(alert(x, z, m) for x in neg), sum(any(alert(x, z, m) for x in w) for w in pos)
            cells.append({"z": z, "min_drop": m, "far": fa / len(neg) if neg else None, "far_ci": wilson(fa, len(neg)),
                          "recall": tp / len(pos) if pos else None, "detected": tp, "events": len(pos), "recall_ci": wilson(tp, len(pos))})
    ok = [c for c in cells if c["far"] is not None and c["far"] <= BUDGET]
    cur = next(c for c in cells if c["z"] == 8 and c["min_drop"] == 0.2)
    return {"event_pool_windows": len(pos), "events_without_pool_history": no_hist, "neg_pool_days": len(neg), "current_z8_drop20": cur,
            "best_within_budget": max(ok, key=lambda c: (c["recall"] or 0, c["z"], c["min_drop"])) if ok else None}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fetch", action="store_true")
    ap.add_argument("--controls", type=int, default=80)
    a = ap.parse_args()
    print(json.dumps(run(a.controls, a.fetch), indent=1, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
