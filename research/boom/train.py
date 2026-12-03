"""Train and compare on train -> validation. Never opens the holdout (final.py does).

Two questions per configuration:
  A. will a boom (either way) follow?      baseline = the best single feature, then logistic, then boosted trees
  B. which way?                            trained on boom rows only; judged on validation booms
"""
import json
import time

import numpy as np
import pandas as pd

import boom
from explore import CONFIGS, dataset

SHARES = (0.005, 0.02, 0.05)  # share of train bars that would alert
SINGLE = ("range_ratio", "volume_trend", "vol_ratio", "volume_z", "biggest_recent")


def direction(x, y, train, mask_eval, kind: str) -> np.ndarray:
    """P(up | boom) for the rows in `mask_eval`."""
    booms = train & (y != 0)
    m = boom._model(kind).fit(x[booms], (y[booms] == 1).astype(int))
    return m.predict_proba(x[mask_eval])[:, 1], m


def run(name: str) -> dict:
    x, y, times, symbols, horizon, bar = dataset(name)
    train, valid, _ = boom.split(times, horizon * bar)
    any_boom = (y != 0).astype(float)
    vt, vs, vy = times[valid].reset_index(drop=True), symbols[valid], any_boom[valid]
    out = {"magnitude": {}, "direction": {}, "tried": 0}

    scores = {}
    best_col = max(SINGLE, key=lambda c: any_boom[train][x[c][train] >= np.quantile(x[c][train], 0.98)].mean())
    scores[f"single:{best_col}"] = x[best_col].to_numpy()
    for kind in ("logistic", "trees"):
        m = boom._model(kind).fit(x[train], any_boom[train])
        scores[kind] = m.predict_proba(x)[:, 1]
    for key, score in scores.items():
        out["magnitude"][key] = {}
        for share in SHARES:
            cut = np.quantile(score[train], 1 - share)
            out["magnitude"][key][str(share)] = {
                **boom.score_alerts(score[valid] >= cut, vy, vt, vs, horizon, bar), "threshold": float(cut)}
            out["tried"] += 1

    # direction, on the booms that actually happened in validation
    vbooms = valid & (y != 0)
    up = (y[vbooms] == 1)
    days = times[vbooms].dt.floor("D").to_numpy()
    momentum = (x["ret_4"][vbooms].to_numpy() > 0)
    guesses = {"always_up": np.ones(len(up), bool), "momentum": momentum, "reversal": ~momentum}
    confident = {}
    for kind in ("logistic", "trees"):
        p, _ = direction(x, y, train, vbooms, kind)
        guesses[kind] = p > 0.5
        confident[kind] = p
        out["tried"] += 1
    for key, guess in guesses.items():
        right = (guess == up).astype(float)
        low, high = boom._interval(right, days)
        out["direction"][key] = {"n": int(len(up)), "accuracy": float(right.mean()), "ci": [low, high]}
    for kind, p in confident.items():  # only where the model is sure
        sure = np.abs(p - 0.5) >= 0.15
        right = ((p > 0.5) == up)[sure].astype(float)
        low, high = boom._interval(right, days[sure])
        out["direction"][f"{kind}_when_sure"] = {"n": int(sure.sum()), "accuracy": float(right.mean()) if sure.any() else None,
                                                  "ci": [low, high]}
    out["up_share_valid"] = float(up.mean())
    return out


if __name__ == "__main__":
    import sys
    path = boom.HERE / "results" / "validation.json"
    result = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    for name in (sys.argv[1:] or CONFIGS):
        t0 = time.time()
        result[name] = r = run(name)
        print(f"\n== {name}  [{time.time() - t0:.0f}s]  (validation)")
        for key, rows in r["magnitude"].items():
            v = rows["0.02"]
            print(f"   boom? {key:22} alerts/day={v['alerts_per_day']:6} right={v['precision']:6.1%} "
                  f"usual={v['base_rate']:5.1%} lift={v['lift']:4.1f} (low {v['lift_low']:4.1f}) caught={v['recall']:5.1%}")
        d = r["direction"]
        print("   way?  " + "  ".join(f"{k}={v['accuracy']:.1%}" for k, v in d.items() if v["accuracy"] is not None)
              + f"  | n={d['logistic']['n']}", flush=True)
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps(result, indent=1), encoding="utf-8")  # after each, so nothing is lost
