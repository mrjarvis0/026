"""Tune single rules and combine all of them, learning on year one, one look at year two. Rules, fixed before: TRAINING.md.

    python research/rules/train.py random     the method check
    python research/rules/train.py [1d] [4h]  the real run (offline; writes training.json)
"""
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1])]
import exam as e  # noqa: E402

TFS = {"4h": (4, 50, 14), "1d": (24, 20, 28)}
STOPS, TARGETS = (1., 2., 3.), (1., 2., 4.)
IDS, ALL = e.IDS, list(e.RULES)
TOP, PENALTY, SHARE, EMBARGO, SEED, MIN_N = 10, 1000., 98, 60, 26, 100
SETTINGS = [(way, a, b) for way in (1, -1) for a in range(3) for b in range(3)]


def outcomes(s, d, hold, stop, target):
    e.STOP, e.REWARD = stop, target
    try:
        return e.outcomes(s, d, hold)
    finally:
        e.STOP, e.REWARD = 2., 2.


def base_of(raw, move, year):
    """The average of the same trade after a like move, coin, side and year: what the exam calls the control."""
    out = np.full(len(raw), np.nan)
    for y in (0, 1):
        ok = np.flatnonzero((year == y) & np.isfinite(move) & np.isfinite(raw))
        if len(ok) >= 50:
            for part in np.array_split(ok[np.argsort(move[ok], kind="stable")], 10):
                out[part] = raw[part].mean()
    return out


def coin(job):
    """Everything both ways need of one coin: rule events and states (int8) and the results of all trades (float32)."""
    kind, name, tf, t0 = job
    k, hold, days = TFS[tf]
    if kind == "random":
        from agents.A009_Technical_Pattern_Intelligence.tests.test_a009_rulebook import market
        x, btc, fund = market(17_520, e.HOUR, 5000 + name)
        y, t0 = e.resample(x, k), int(x[0, 0])
        s = e.Series(y, btc=btc[k - 1::k][:len(y)], funding=fund[k - 1::k][:len(y)])
    else:
        y, bb = e.resample(np.load(e.DATA / f"{name}.npz")["x"], k), e.resample(np.load(e.DATA / "BTCUSDT.npz")["x"], k)
        if len(y) < 300:
            return None
        at = np.minimum(np.searchsorted(bb[:, 0], y[:, 0]), len(bb) - 1)
        s = e.Series(y, btc=bb[at, 4] if name != "BTCUSDT" and np.array_equal(bb[at, 0], y[:, 0]) else None)
    said = e.engine.speak(s)
    move = np.full(s.n, np.nan)
    move[3:] = (s.c[3:] - s.c[:-3]) / s.a[3:]
    age = (s.ts - t0) // e.DAY
    year, block = (age >= e.SPLIT_DAYS).astype(np.int8), (age // days).astype(np.int16)
    cost = {a: e.COST * s.c / (STOPS[a] * s.a) for a in range(3)}
    raw = {(d, a, b): outcomes(s, d, hold, STOPS[a], TARGETS[b]) for d in (1, -1) for a in range(3) for b in range(3)}
    base = {(d, a, b): base_of(raw[d, a, b], move, year) for (d, a, b) in raw}
    size = int(2 * e.SPLIT_DAYS // days) + 2
    late = np.zeros(s.n, bool)                      # candles whose trade could reach into year two
    first_year = np.flatnonzero(year == 0)
    late[first_year[-EMBARGO:]] = True
    # way 1: sums per rule, setting and block: trades, R after cost, edge
    sums = np.zeros((len(IDS), len(SETTINGS), size, 3))
    for r, rid in enumerate(IDS):
        if rid not in said:
            continue
        a_ = said[rid]
        ev = np.where(a_ != np.r_[0, a_[:-1]], a_, 0) if e.RULES[rid].kind == "state" else a_
        for q, (way, a, b) in enumerate(SETTINGS):
            for d in (1, -1):
                key = (d * way, a, b)
                i = np.flatnonzero((ev == d) & np.isfinite(base[key]) & ~late)
                for f, v in enumerate((np.ones(len(i)), raw[key][i] - cost[a][i], raw[key][i] - base[key][i])):
                    sums[r, q, :, f] += np.bincount(block[i], v, minlength=size)[:size]
    # way 2: features, and the result of a long and a short
    X = np.zeros((s.n, len(ALL)), np.int8)
    for j, rid in enumerate(ALL):
        if rid in said:
            v = said[rid]
            if e.RULES[rid].kind == "event":
                v = np.where(v != 0, v, np.where(e.shift_int(v, 1) != 0, e.shift_int(v, 1), e.shift_int(v, 2)))
            X[:, j] = v
    ys = np.c_[raw[1, 1, 1] - cost[1], raw[-1, 1, 1] - cost[1]]
    edge = np.c_[raw[1, 1, 1] - base[1, 1, 1], raw[-1, 1, 1] - base[-1, 1, 1]]
    ok = np.isfinite(ys).all(1) & np.isfinite(edge).all(1) & (np.arange(s.n) >= 200) & ~late
    return {"sums": sums, "X": X[ok], "y": ys[ok].astype(np.float32), "edge": edge[ok].astype(np.float32), "year": year[ok], "block": block[ok], "size": size}


def judge(n, net, edge):
    a, b = e.ratio(net, n), e.ratio(edge, n)
    if a is None or b is None:
        return {"n": int(n.sum()), "passed": False}
    return {"n": int(n.sum()), "net": round(a[0], 4), "net_lo": round(a[1], 4), "net_hi": round(a[2], 4), "edge": round(b[0], 4), "edge_lo": round(b[1], 4), "edge_hi": round(b[2], 4),
            "passed": bool(a[1] > 0 and b[1] > 0)}


def tuned(sums, days):
    """Way 1: choose on year one, judge on year two."""
    cut, picks = int(np.ceil(e.SPLIT_DAYS / days)), []
    for r, rid in enumerate(IDS):
        best = None
        for q in range(len(SETTINGS)):
            n = sums[r, q, :cut, 0]
            if n.sum() >= MIN_N and (m := e.ratio(sums[r, q, :cut, 1], n)):
                t = m[0] / max((m[0] - m[1]) / 2, 1e-9)
                if best is None or t > best[0]:
                    best = (t, m[0], r, q)
        if best:
            picks.append(best)
    picks = sorted(picks, reverse=True)[:TOP]
    late = sum(sums[r, q, cut:] for _t, _m, r, q in picks)
    each = []
    for t, m, r, q in picks:
        way, a, b = SETTINGS[q]
        x = sums[r, q, cut:]
        each.append({"rule": IDS[r], "way": "follow" if way == 1 else "against", "stop": STOPS[a], "target": TARGETS[b], "year1": round(m, 3), "year2": round(float(x[:, 1].sum() / max(x[:, 0].sum(), 1)), 3), "n2": int(x[:, 0].sum())})
    return {**judge(late[:, 0], late[:, 1], late[:, 2]), "year1_mean": round(float(np.mean([m for _t, m, _r, _q in picks])), 3), "picks": each}


def by_block(pick, part, days):
    """Trades chosen by `pick` (0 none, 1 long, 2 short) summed by block."""
    out = np.zeros((part["size"], 3))
    for col in (0, 1):
        i = np.flatnonzero(pick == col + 1)
        for f, v in enumerate((np.ones(len(i)), part["y"][i, col], part["edge"][i, col])):
            out[:, f] += np.bincount(part["block"][i], v, minlength=part["size"])[:part["size"]]
    return out


def choose(pred, limit):
    best = pred.argmax(1)
    return np.where(pred.max(1) > limit, best + 1, 0)


def together(parts, days, trees):
    """Way 2: ridge, and trees when asked."""
    k = len(ALL)
    n = sum(int((p["year"] == 0).sum()) for p in parts)
    one = [(p["X"][p["year"] == 0], p["y"][p["year"] == 0]) for p in parts]
    mean = sum(x.sum(0, dtype=np.float64) for x, _ in one) / n
    sd = np.sqrt(np.maximum(sum((x.astype(np.float32) ** 2).sum(0, dtype=np.float64) for x, _ in one) / n - mean ** 2, 1e-6))
    ybar = sum(y.sum(0, dtype=np.float64) for _, y in one) / n
    xtx, xty = np.zeros((k, k)), np.zeros((k, 2))
    for x, y in one:
        z = (x - mean) / sd
        xtx += z.T @ z
        xty += z.T @ (y - ybar)
    beta = np.linalg.solve(xtx + PENALTY * np.eye(k), xty)
    models = {"ridge": lambda x: (x - mean) / sd @ beta + ybar}
    if trees:
        from sklearn.ensemble import HistGradientBoostingRegressor
        rng = np.random.default_rng(SEED)
        keep = 60_000 / n
        pairs = [(x[m], y[m]) for x, y in one for m in [rng.random(len(x)) < keep]]
        x, y = np.concatenate([p[0] for p in pairs]), np.concatenate([p[1] for p in pairs])
        fits = [HistGradientBoostingRegressor(max_iter=200, max_leaf_nodes=15, learning_rate=.05, random_state=SEED).fit(x, y[:, c]) for c in (0, 1)]
        models["trees"] = lambda x: np.c_[fits[0].predict(x), fits[1].predict(x)] if len(x) else np.zeros((0, 2))  # a coin listed in year two has no year one
    out = {}
    for name, f in models.items():
        limit = np.percentile(np.concatenate([f(x).max(1)[::3] for x, _ in one]), SHARE)
        got, old = 0, 0
        for p in parts:
            pick = choose(f(p["X"]), limit)
            got = got + by_block(np.where(p["year"] == 1, pick, 0), p, days)
            old = old + by_block(np.where(p["year"] == 0, pick, 0), p, days)
        out[name] = {**judge(got[:, 0], got[:, 1], got[:, 2]), "year1_mean": round(float(old[:, 1].sum() / max(old[:, 0].sum(), 1)), 3), "asked_for": round(float(limit), 3)}
    return out, beta


def run(kind, names, tfs, t0):
    res = {}
    for tf in tfs:
        parts, sums = [], 0
        with ProcessPoolExecutor(2) as pool:
            for i, p in enumerate(pool.map(coin, [(kind, n, tf, t0) for n in names], chunksize=2), 1):
                if p is not None:
                    sums = sums + p.pop("sums")
                    parts.append(p)
                if i % 50 == 0:
                    print(tf, i, "of", len(names), flush=True)
        res[tf] = {"tuned": tuned(sums, TFS[tf][2])}
        del sums
        got, beta = together(parts, TFS[tf][2], tf == "4h")
        res[tf].update(got)
        top = np.argsort(-np.abs(beta[:, 0] - beta[:, 1]))[:12]
        res[tf]["ridge"]["heaviest"] = [[ALL[j], round(float(beta[j, 0] - beta[j, 1]), 4)] for j in top]
        for w, v in res[tf].items():
            print(tf, w, json.dumps(v), flush=True)
    return res


if __name__ == "__main__":
    if sys.argv[1:] == ["random"]:
        run("random", range(24), ["4h"], 0)
    else:
        coins = json.loads((e.DATA / "coins.json").read_text(encoding="utf-8"))["coins"]
        t0 = int(np.load(e.DATA / "BTCUSDT.npz")["x"][0, 0])
        file = HERE / "training.json"
        for tf in sys.argv[1:] or ["1d", "4h"]:
            done = json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}
            file.write_text(json.dumps({**done, **run("real", coins, [tf], t0)}), encoding="utf-8")
