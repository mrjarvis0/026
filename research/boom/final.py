"""The registered recipe (PREREGISTRATION.md), on validation or, once, on the holdout.

    python final.py valid
    python final.py holdout     # opens the holdout; every opening is logged
"""
import json
import sys

import numpy as np
import pandas as pd

import boom
from explore import CONFIGS, dataset
from stress import COST, forward_returns

SHARE = 0.02
MIN_N = 30


def mean_interval(values: np.ndarray, days: np.ndarray, seed: int = 0) -> tuple[float, float]:
    by = pd.DataFrame({"v": values, "d": days}).groupby("d").v.agg(["sum", "count"]).to_numpy()
    rng = np.random.default_rng(seed)
    picks = rng.integers(0, len(by), (4000, len(by)))
    means = by[picks, 0].sum(1) / by[picks, 1].sum(1)
    return float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975))


def verdict(n_alerts: int, n_boom: int, hit_low: float, base: float, way_low: float, money_low: float) -> dict:
    enough = n_alerts >= MIN_N
    return {
        "boom_warning": "not enough evidence" if not enough else "pass" if hit_low >= 2 * base else "fail",
        "direction": "not enough evidence" if not (enough and n_boom >= MIN_N) else "pass" if way_low > 0.5 else "fail",
        "money": "not enough evidence" if not enough else "pass" if money_low > 0 else "fail",
    }


def run(name: str, part: str) -> dict:
    x, y, times, symbols, horizon, bar = dataset(name)
    train, valid, hold = boom.split(times, horizon * bar)
    mask = {"valid": valid, "holdout": hold}[part]
    any_boom = (y != 0).astype(float)
    mag = boom._model("trees").fit(x[train], any_boom[train])
    cut = np.quantile(mag.predict_proba(x[train])[:, 1], 1 - SHARE)
    way = boom._model("logistic").fit(x[train & (y != 0)], (y[train & (y != 0)] == 1).astype(int))

    t, s = times[mask].reset_index(drop=True), symbols[mask]
    alert = boom.decluster(mag.predict_proba(x[mask])[:, 1] >= cut, s, horizon)
    side = np.where(way.predict_proba(x[mask])[:, 1] > 0.5, 1, -1)
    momentum = np.where(x["ret_4"][mask].to_numpy() > 0, 1, -1)
    lab, ret = forward_returns(name, t, s, delay=1)
    a = alert & ~np.isnan(lab) & ~np.isnan(ret)
    days = t.dt.floor("D").to_numpy()
    came = a & (lab != 0)
    right = (lab[came] == side[came]).astype(float)
    usual = float(np.mean(lab[~np.isnan(lab)] != 0))
    hit = (lab[a] != 0).astype(float)
    hit_low, hit_high = boom._interval(hit, days[a])
    way_low, way_high = boom._interval(right, days[came])
    money = ret[a] * side[a] - COST
    money_low, money_high = mean_interval(money, days[a]) if a.any() else (float("nan"),) * 2
    out = {
        "period": [str(t.min())[:10], str(t.max())[:10]],
        "alerts": int(a.sum()), "alerts_per_day": round(float(a.sum()) / max((t.max() - t.min()) / pd.Timedelta("1D"), 1), 1),
        "usual_boom_rate": usual, "boom_after_alert": float(hit.mean()) if a.any() else None,
        "boom_after_alert_ci": [hit_low, hit_high],
        "right_side": float((lab[a] == side[a]).mean()) if a.any() else None,
        "wrong_side": float((lab[a] == -side[a]).mean()) if a.any() else None,
        "direction_when_boom": float(right.mean()) if came.any() else None, "direction_ci": [way_low, way_high],
        "momentum_when_boom": float((lab[came] == momentum[came]).mean()) if came.any() else None,
        "booms_after_alerts": int(came.sum()),
        "after_cost": float(money.mean()) if a.any() else None, "after_cost_ci": [money_low, money_high],
        "after_cost_median": float(np.median(money)) if a.any() else None,
        "share_of_alerts_losing": float((money < 0).mean()) if a.any() else None,
    }
    out["verdict"] = verdict(out["alerts"], out["booms_after_alerts"], hit_low, usual, way_low, money_low)
    return out


if __name__ == "__main__":
    part = sys.argv[1]
    assert part in ("valid", "holdout")
    if part == "holdout":
        boom.log_holdout({"recipe": "PREREGISTRATION.md", "configs": list(CONFIGS)})
    path = boom.HERE / "results" / f"final_{part}.json"
    result = {}
    for name in CONFIGS:
        result[name] = r = run(name, part)
        path.write_text(json.dumps(result, indent=1), encoding="utf-8")
        fmt = lambda v: "-" if v is None else f"{v:.1%}"
        print(f"== {name} [{part} {r['period'][0]}..{r['period'][1]}] alerts={r['alerts']} ({r['alerts_per_day']}/day)")
        print(f"   boom after alert {fmt(r['boom_after_alert'])} (usual {fmt(r['usual_boom_rate'])}, low {fmt(r['boom_after_alert_ci'][0])})"
              f" | right side {fmt(r['right_side'])} wrong side {fmt(r['wrong_side'])}")
        print(f"   direction when boom {fmt(r['direction_when_boom'])} [{fmt(r['direction_ci'][0])}, {fmt(r['direction_ci'][1])}]"
              f" momentum rule {fmt(r['momentum_when_boom'])} | after cost mean {r['after_cost']:+.2%} "
              f"[{r['after_cost_ci'][0]:+.2%}, {r['after_cost_ci'][1]:+.2%}] median {r['after_cost_median']:+.2%}")
        print(f"   VERDICT {r['verdict']}", flush=True)
