"""T01's vote on 1h and 4h over many coins. Rules: PREREG_TIMEFRAME.md.   python research/t01_study/timeframe.py"""
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1])]
import replay as r  # noqa: E402

DATA = HERE.parents[1] / "data" / "research" / "rules"
HOUR = 3_600_000


def bars(coin, k):
    x = np.load(DATA / f"{coin}.npz")["x"]
    if k == 1:
        return x
    key = x[:, 0].astype(np.int64) // (HOUR * k)
    a = np.flatnonzero(np.r_[True, key[1:] != key[:-1]])
    b = np.r_[a[1:], len(x)]
    return np.c_[key[a] * HOUR * k, x[a, 1], np.maximum.reduceat(x[:, 2], a), np.minimum.reduceat(x[:, 3], a), x[b - 1, 4], np.add.reduceat(x[:, 5], a)][b - a == k]


def one(job):
    coin, k = job
    x = bars(coin, k)
    frame = r.indicators.compute_all(x[:, :6].tolist())
    score = np.zeros(len(frame))
    for i in range(29, len(frame)):
        score[i] = r.signals.generate_signal(frame.iloc[i - 29:i + 1]).details["net_score"]
    atr, half, out = np.nan_to_num(frame["atr"].to_numpy()), len(x) // 2, []
    for th in (1.0, 2.1):
        for year, (a, b) in enumerate(((250, half), (half, len(x)))):
            res = r.simulate(x[:, 1], x[:, 2], x[:, 3], x[:, 4], atr, score, threshold=th, warmup=a, end=b)
            for t in res["trades"]:
                out.append((k, th, year, t["pct"], (t["exit"] / t["entry"] - 1) * 100))
    # the first stop is 1.5 ATR away: its usual size turns % into R
    risk = float(np.nanmedian(1.5 * atr[250:] / x[250:, 4]) * 100)
    return coin, k, risk, out


if __name__ == "__main__":
    coins = json.loads((DATA / "coins.json").read_text(encoding="utf-8"))["coins"]
    full = [c for c in coins if len(np.load(DATA / f"{c}.npz")["x"]) > 17_000]
    pick = [str(c) for c in np.random.default_rng(26).choice(full, 24, replace=False)]
    rows, risks = [], {1: [], 4: []}
    with ProcessPoolExecutor(3) as pool:
        for coin, k, risk, out in pool.map(one, [(c, 4) for c in pick] + [(c, 1) for c in pick[:8]]):
            risks[k].append(risk)
            rows += [(*o, o[3] / risk) for o in out]
    res = {}
    for k in (1, 4):
        for th in (1.0, 2.1):
            for year in (0, 1):
                x = np.array([q for q in rows if q[0] == k and q[1] == th and q[2] == year])
                if len(x):
                    res[f"{k}h threshold {th} year {year + 1}"] = {"trades": len(x), "win": round(100 * float((x[:, 3] > 0).mean()), 1), "before_fees_pct": round(float(x[:, 4].mean()), 3),
                                                                  "after_fees_pct": round(float(x[:, 3].mean()), 3), "after_fees_R": round(float(x[:, 5].mean()), 3), "se_R": round(float(x[:, 5].std() / len(x) ** .5), 3)}
    res["usual stop %"] = {f"{k}h": round(float(np.mean(v)), 2) for k, v in risks.items()}
    (HERE / "timeframe.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    for a, b in res.items():
        print(a, b)
