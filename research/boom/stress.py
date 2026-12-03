"""Try to break the validation result before believing it. Validation only; the holdout stays shut.

For each configuration: alerts = top 2 % boom score (trees, fit on train); direction = trees on train booms.
Checks:
  1. does it survive acting one bar later (a real alert cannot be acted on at the same instant)?
  2. is "up"/"down" right for the alerts themselves, including alerts where no boom came?
  3. does it hold in each calendar month, and per coin, or is it a few lucky days?
  4. with direction labels shuffled by day, does the same pipeline still "find" accuracy? (it must not)
  5. after trading cost, what did following the alert to the horizon earn?
"""
import json
import sys

import numpy as np
import pandas as pd

import boom
from explore import BAR, CONFIGS, K, dataset

COST = 0.003  # 0.15 % per side, the idea lab's figure


def forward_returns(name: str, times: pd.Series, symbols: np.ndarray, delay: int):
    """(label from close at t+delay, return from close t+delay to close t+delay+horizon) per row."""
    tf, horizon, floor = CONFIGS[name]
    lab = np.full(len(times), np.nan)
    ret = np.full(len(times), np.nan)
    for symbol in pd.unique(symbols):
        df = boom.load(symbol, tf)
        mine = np.flatnonzero(symbols == symbol)
        at = df.index.get_indexer(pd.DatetimeIndex(times.iloc[mine]))
        y = boom.labels(df, horizon, K, floor).to_numpy()
        close = df.Close.to_numpy(float)
        j = at + delay
        ok = j + horizon < len(df)
        lab[mine[ok]] = y[j[ok]]
        ret[mine[ok]] = close[j[ok] + horizon] / close[j[ok]] - 1
    return lab, ret


def check(name: str) -> dict:
    x, y, times, symbols, horizon, bar = dataset(name)
    train, valid, _ = boom.split(times, horizon * bar)
    any_boom = (y != 0).astype(float)
    mag = boom._model("trees").fit(x[train], any_boom[train])
    score = mag.predict_proba(x)[:, 1]
    cut = np.quantile(score[train], 0.98)
    way = boom._model("trees").fit(x[train & (y != 0)], (y[train & (y != 0)] == 1).astype(int))
    p_up = way.predict_proba(x[valid])[:, 1]
    vt, vs = times[valid].reset_index(drop=True), symbols[valid]
    alert = boom.decluster(score[valid] >= cut, vs, horizon)
    side = np.where(p_up > 0.5, 1, -1)
    sure = np.abs(p_up - 0.5) >= 0.15
    out = {"alerts": int(alert.sum())}

    for delay in (0, 1):
        lab, ret = forward_returns(name, vt, vs, delay)
        a = alert & ~np.isnan(lab)
        came = a & (lab != 0)
        right = a & (lab == side)
        wrong = a & (lab == -side)
        signed = (ret * side)[a & ~np.isnan(ret)]
        out[f"delay_{delay}"] = {
            "boom_came": float(came.sum() / a.sum()),
            "right_way": float(right.sum() / a.sum()), "wrong_way": float(wrong.sum() / a.sum()),
            "way_accuracy_when_boom": float(right.sum() / came.sum()) if came.sum() else None,
            "mean_move_toward_side": float(signed.mean()), "after_cost": float(signed.mean() - COST),
        }
        s = a & sure
        out[f"delay_{delay}"]["when_sure"] = {
            "alerts": int(s.sum()),
            "right_way": float((lab[s] == side[s]).mean()) if s.any() else None,
            "wrong_way": float((lab[s] == -side[s]).mean()) if s.any() else None,
            "after_cost": float(np.nanmean(ret[s] * side[s]) - COST) if s.any() else None,
        }

    lab, _ = forward_returns(name, vt, vs, 0)
    booms = ~np.isnan(lab) & (lab != 0)
    hit = (lab[booms] == side[booms])
    by_month = pd.Series(hit).groupby(vt[booms].dt.strftime("%Y-%m").to_numpy()).mean()
    by_coin = pd.Series(hit).groupby(vs[booms]).mean()
    out["direction_by_month"] = {k: round(float(v), 3) for k, v in by_month.items()}
    out["direction_by_coin_min_max"] = [round(float(by_coin.min()), 3), round(float(by_coin.max()), 3)]

    # shuffled control: give every training day another day's direction labels
    rng = np.random.default_rng(0)
    rows = np.flatnonzero(train & (y != 0))
    day = times.iloc[rows].dt.floor("D").to_numpy()
    frame = pd.DataFrame({"y": (y[rows] == 1).astype(int), "d": day})
    pool = {d: g.y.to_numpy() for d, g in frame.groupby("d")}
    order = dict(zip(pool, rng.permutation(list(pool))))
    fake = np.array([rng.choice(pool[order[d]]) for d in frame.d])
    control = boom._model("trees").fit(x.iloc[rows], fake)
    vb = valid & (y != 0)
    out["shuffled_control_accuracy"] = float(((control.predict_proba(x[vb])[:, 1] > 0.5) == (y[vb] == 1)).mean())
    return out


if __name__ == "__main__":
    path = boom.HERE / "results" / "stress.json"
    result = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    for name in (sys.argv[1:] or CONFIGS):
        result[name] = r = check(name)
        path.write_text(json.dumps(result, indent=1), encoding="utf-8")
        d0, d1 = r["delay_0"], r["delay_1"]
        print(f"\n== {name}: {r['alerts']} alerts in validation")
        for tag, d in (("same bar ", d0), ("1 bar late", d1)):
            s = d["when_sure"]
            print(f"   {tag}: boom came {d['boom_came']:.1%} | right way {d['right_way']:.1%} wrong way {d['wrong_way']:.1%} "
                  f"| move toward side {d['mean_move_toward_side']:+.2%} after cost {d['after_cost']:+.2%}")
            if s["alerts"]:
                print(f"               sure only ({s['alerts']}): right {s['right_way']:.1%} wrong {s['wrong_way']:.1%} "
                      f"after cost {s['after_cost']:+.2%}")
        print(f"   direction by month {r['direction_by_month']}")
        print(f"   by coin {r['direction_by_coin_min_max']}  shuffled control {r['shuffled_control_accuracy']:.1%}", flush=True)
