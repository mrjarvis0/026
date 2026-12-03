"""The operator's real question: from a CALM market (nothing moved yet), can a boom be seen coming?

Calm at t = the last 4 bars moved less than a quarter of the boom barrier AND the recent range is not
above its usual level. Model fit on calm train rows, judged on calm validation rows. Holdout untouched.
"""
import json
import sys

import numpy as np

import boom
from explore import CONFIGS, K, dataset


def run(name: str) -> dict:
    tf, horizon, floor = CONFIGS[name]
    x, y, times, symbols, horizon, bar = dataset(name)
    train, valid, _ = boom.split(times, horizon * bar)
    barrier = np.maximum(K * x.vol_level.to_numpy() * np.sqrt(horizon), floor)
    last4 = np.abs(x.ret_4.to_numpy() * x.vol_level.to_numpy() * 2)  # ret_4 is in units of sigma*sqrt(4)
    calm = (last4 < 0.25 * barrier) & (x.range_ratio.to_numpy() <= 1.0)
    any_boom = (y != 0).astype(float)
    tr, va = train & calm, valid & calm
    out = {"calm_share": float(calm.mean()), "usual_boom_rate_calm": float(any_boom[va].mean()),
           "share_of_all_booms_that_start_calm": float(calm[valid & (y != 0)].mean())}
    for kind in ("logistic", "trees"):
        m = boom._model(kind).fit(x[tr], any_boom[tr])
        score = m.predict_proba(x)[:, 1]
        cut = np.quantile(score[tr], 0.98)
        t = times[va].reset_index(drop=True)
        r = boom.score_alerts(score[va] >= cut, any_boom[va], t, symbols[va], horizon, bar)
        out[kind] = {k: r[k] for k in ("alerts", "alerts_per_day", "precision", "lift", "lift_low")}
    vb = va & (y != 0)
    way = boom._model("logistic").fit(x[tr & (y != 0)], (y[tr & (y != 0)] == 1).astype(int))
    right = (way.predict(x[vb]) == (y[vb] == 1)).astype(float)
    low, high = boom._interval(right, times[vb].dt.floor("D").to_numpy())
    out["direction_on_calm_booms"] = {"n": int(vb.sum()), "accuracy": float(right.mean()), "ci": [low, high]}
    return out


if __name__ == "__main__":
    result = {}
    for name in (sys.argv[1:] or CONFIGS):
        result[name] = r = run(name)
        d = r["direction_on_calm_booms"]
        print(f"{name}: calm {r['calm_share']:.0%} of time, {r['share_of_all_booms_that_start_calm']:.0%} of booms start calm; "
              f"usual {r['usual_boom_rate_calm']:.1%}")
        for k in ("logistic", "trees"):
            v = r[k]
            print(f"   {k:8} alerts={v['alerts']:5} right={v['precision']:.1%} lift={v['lift']:.1f} (low {v['lift_low']:.1f})")
        print(f"   direction n={d['n']} {d['accuracy']:.1%} [{d['ci'][0]:.1%}, {d['ci'][1]:.1%}]", flush=True)
        (boom.HERE / "results" / "calm.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
