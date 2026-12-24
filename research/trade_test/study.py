"""Do a trade test's odds come true? Rules in PREREGISTRATION.md.  python research/trade_test/study.py crypto_swing [processes]"""
import json
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view as windows

HERE, DATA = Path(__file__).resolve().parent, Path(__file__).resolve().parents[2] / "data" / "research"
# k: 15m candles in one; day: candles in a day; ahead: how far the plan may run; back: past the odds come from; vol: candles of the volatility
KINDS = {"crypto_intraday": dict(k=1, day=96, ahead=96, back=5760, per=20), "crypto_swing": dict(k=4, day=24, ahead=168, back=8760, per=20), "crypto_position": dict(k=96, day=1, ahead=30, back=500, per=20),
         "stock_intraday": dict(k=1, day=7, ahead=7, back=1720, per=20), "stock_swing": dict(k=1, day=7, ahead=35, back=1720, per=20), "stock_position": dict(k=1, day=1, ahead=21, back=1250, per=20),
         "fx_intraday": dict(k=1, day=24, ahead=24, back=6200, per=48), "fx_swing": dict(k=1, day=24, ahead=120, back=6200, per=48), "fx_position": dict(k=1, day=1, ahead=21, back=1250, per=48)}
for _c in KINDS.values():
    _c["vol"] = _c["ahead"]


def resample(x, k):
    n = len(x) // k * k
    x = x[len(x) - n:].reshape(-1, k, 5)
    return np.c_[x[:, 0, 0], x[:, 0, 1], x[:, :, 2].max(1), x[:, :, 3].min(1), x[:, -1, 4]]


def first_hit(up, down, tgt, stp, long):
    """0 target, 1 stop, 2 neither. up/down: log high and log low against the start; tgt/stp: distances > 0, one per row."""
    hit_t = (up >= tgt[:, None]) if long else (-down >= tgt[:, None])
    hit_s = (-down >= stp[:, None]) if long else (up >= stp[:, None])
    n = up.shape[1]
    ft, fs = np.where(hit_t.any(1), hit_t.argmax(1), n), np.where(hit_s.any(1), hit_s.argmax(1), n)
    return np.where((fs <= ft) & (fs < n), 1, np.where(ft < n, 0, 2))


def share(o):
    return np.bincount(o, minlength=3) / len(o)


def trial(x, slot, vol, t, long, stp, tgt, c, rng):
    """Odds by A, B, C from candles up to t only, and what happened after t. slot: the candle's place in its day."""
    h, l, cl = np.log(x[:, 2:5]).T
    s = np.arange(t - c["back"], t - c["ahead"])  # starts whose whole stretch ends at or before t
    base = cl[s][:, None]
    up, down = windows(h, c["ahead"])[s + 1] - base, windows(l, c["ahead"])[s + 1] - base
    ones = np.ones(len(s))
    b = share(first_hit(up, down, ones * tgt, ones * stp, long))
    scale = vol[t] / vol[s]
    cc = share(first_hit(up, down, tgt / scale, stp / scale, long))
    # A: independent candles from the same place in the day, +-2
    pool, m = np.arange(t - c["back"] + 1, t + 1), 1000
    ho, lo, co = h[pool] - cl[pool - 1], l[pool] - cl[pool - 1], cl[pool] - cl[pool - 1]
    n = int(slot.max()) + 1
    order, count = np.argsort(slot[pool], kind="stable"), np.bincount(slot[pool], minlength=n)
    first = np.r_[0, np.cumsum(count)[:-1]]
    want = (slot[t + 1:t + 1 + c["ahead"]] + rng.integers(-2, 3, (m, c["ahead"]))) % n
    pick = order[np.minimum(first[want] + (rng.random(want.shape) * count[want]).astype(int), len(pool) - 1)]
    path = np.cumsum(co[pick], 1)
    start = np.c_[np.zeros(m), path[:, :-1]]
    a = share(first_hit(start + ho[pick], start + lo[pick], np.full(m, tgt), np.full(m, stp), long))
    f = slice(t + 1, t + 1 + c["ahead"])
    truth = first_hit((h[f] - cl[t])[None], (l[f] - cl[t])[None], np.array([tgt]), np.array([stp]), long)[0]
    return a, b, cc, truth


def one(job):
    kind, ci, f = job
    c, rng, rows = KINDS[kind], np.random.default_rng([19, ci]), []
    x = resample(np.load(f)["x"], c["k"])
    if kind.startswith("stock"):  # the hour of the session: candles since the first one of that day
        day_no = x[:, 0] // 86400000
        slot = np.minimum(np.arange(len(x)) - np.searchsorted(day_no, day_no), 6)
    else:
        slot = (x[:, 0] % 86400000 // (86400000 // c["day"])).astype(int)
    vol = np.convolve((x[:, 2] - x[:, 3]) / x[:, 4], np.ones(c["vol"]) / c["vol"])[: len(x)]
    day = resample(x, c["day"])
    for t in rng.integers(c["back"] + c["vol"], len(x) - c["ahead"] - 1, c["per"]):
        d = day[max(0, t // c["day"] - 14): max(1, t // c["day"])]
        daily = np.mean((d[:, 2] - d[:, 3]) / d[:, 4])
        long, r = bool(rng.integers(2)), rng.choice([1, 1.5, 2, 3])
        sp = daily * (rng.uniform(0.5, 4) if kind.endswith("position") else rng.uniform(0.2, 1.5))
        if sp * r >= 0.9:
            continue
        stp, tgt = (-np.log(1 - sp), np.log(1 + r * sp)) if long else (np.log(1 + sp), -np.log(1 - r * sp))
        a, b, cc, truth = trial(x, slot, vol, t, long, stp, tgt, c, rng)
        rows.append([ci, x[t, 0], r, sp, *a, *b, *cc, truth])
    return rows


def files_of(kind):
    market, length = kind.split("_")
    if market != "crypto":
        c = KINDS[kind]
        return [f for f in sorted((DATA / "yahoo").glob(f"{market}-*-{'1d' if length == 'position' else '60m'}.npz")) if len(np.load(f)["x"]) > c["back"] + c["vol"] + 10 * c["ahead"]]
    files = [f for f in sorted((DATA / "green_run").glob("*.npz")) if f.stat().st_size > 5e5]
    files = [f for f in files if len(np.load(f)["x"]) > 65000]
    return [files[i] for i in np.linspace(0, len(files) - 1, 48).astype(int)]


def report(rows, seed=19):
    rng, even = np.random.default_rng(seed), rows[:, 0] % 2 == 0
    hot = np.eye(3)[rows[:, -1].astype(int)]
    p = {"A": rows[:, 4:7], "B": rows[:, 7:10], "C": rows[:, 10:13], "0": np.tile(hot[even].mean(0), (len(rows), 1))}
    score = {k: ((v - hot) ** 2).sum(1) for k, v in p.items()}
    best = min("ABC", key=lambda k: score[k][even].mean())
    odd, week = ~even, (rows[:, 1] // 6048e5).astype(int)

    def interval(d):  # weeks are drawn whole: prices move together
        u, inv = np.unique(week[odd], return_inverse=True)
        s, n = np.bincount(inv, d), np.bincount(inv)
        i = rng.integers(0, len(u), (4000, len(u)))
        return [round(float(v), 4) for v in np.percentile(s[i].sum(1) / n[i].sum(1), [2.5, 97.5])]

    out = {"trials": int(odd.sum()), "best": best, "choose": {k: round(float(v[even].mean()), 4) for k, v in score.items()},
           "check": {k: round(float(v[odd].mean()), 4) for k, v in score.items()},
           "minus_best": {k: interval(score[k][odd] - score[best][odd]) for k in score if k != best}, "calibration": {}, "off_points": {}}
    for k in sorted({"A", "C", best}):  # said, came true, how many; four groups of equal size
        said, was, cal = p[k][odd], hot[odd], {}
        for j, name in enumerate(("target", "stop", "neither")):
            cal[name] = [[round(100 * float(said[g, j].mean()), 1), round(100 * float(was[g, j].mean()), 1), len(g)] for g in np.array_split(np.argsort(said[:, j], kind="stable"), 4)]
        out["calibration"][k] = cal
        out["off_points"][k] = round(float(np.mean([abs(a - b) for v in cal.values() for a, b, _ in v])), 1)
    return out


if __name__ == "__main__":
    kind = sys.argv[1]
    files = files_of(kind)
    with Pool(int(sys.argv[2]) if len(sys.argv) > 2 else 3) as pool:
        rows = np.array(sum(pool.map(one, [(kind, i, f) for i, f in enumerate(files)], chunksize=2), []))
    res = {"kind": kind, "symbols": len(files), **report(rows)}
    (HERE / f"results_{kind}.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps(res))
