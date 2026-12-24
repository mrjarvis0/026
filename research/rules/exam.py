"""Every rule takes the same exam. Rules, fixed before the run: PREREGISTRATION.md.

    python research/rules/exam.py random     the method check on random prices (random.json)
    python research/rules/exam.py            the real run, offline, on data/research/rules (results.json, results.md)
"""
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy import stats

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from agents.A009_Technical_Pattern_Intelligence.rulebook import engine  # noqa: E402
from agents.A009_Technical_Pattern_Intelligence.rulebook.series import DAY, HOUR, RULES, Series  # noqa: E402

DATA = HERE.parents[1] / "data" / "research" / "rules"
TFS = {"1h": (1, 50, 7), "4h": (4, 50, 14), "1d": (24, 20, 28)}  # hours per candle, candles held, days per block
STOP, REWARD, COST, GROUPS, MIN_N = 2.0, 2.0, .001, 10, 100
IDS = [rid for rid, r in RULES.items() if r.kind != "note"]
FIELDS = 6  # trades, R after cost, R before, edge, wins, long trades' R after cost
SPLIT_DAYS = 365


def resample(x, k):
    if k == 1:
        return x
    key = x[:, 0].astype(np.int64) // (HOUR * k)
    a = np.flatnonzero(np.r_[True, key[1:] != key[:-1]])
    b = np.r_[a[1:], len(x)]
    out = np.c_[key[a] * HOUR * k, x[a, 1], np.maximum.reduceat(x[:, 2], a), np.minimum.reduceat(x[:, 3], a), x[b - 1, 4], np.add.reduceat(x[:, 5], a), np.add.reduceat(x[:, 6], a)]
    return out[b - a == k]


def outcomes(s, d, hold):
    """R of the standard trade entered at every close, side d; nan where the data ends before it is decided."""
    h, l, c = (s.h, s.l, s.c) if d == 1 else (-s.l, -s.h, -s.c)
    risk = STOP * s.a
    out, open_ = np.full(s.n, np.nan), np.isfinite(risk) & (risk > 0)
    for k in range(1, hold + 1):
        hi, lo = np.r_[h[k:], np.full(k, np.nan)], np.r_[l[k:], np.full(k, np.nan)]
        with np.errstate(invalid="ignore"):
            lost = open_ & (lo <= c - risk)
            won = open_ & ~lost & (hi >= c + REWARD * risk)
        out[lost], out[won] = -1., REWARD
        open_ &= ~lost & ~won
    end = np.r_[c[hold:], np.full(hold, np.nan)]
    out[open_] = ((end - c) / risk)[open_]
    return out


def score(s, tf, t0):
    """{rule: array [blocks, FIELDS]} of one coin."""
    _hours, hold, days = TFS[tf]
    move = np.full(s.n, np.nan)
    move[3:] = (s.c[3:] - s.c[:-3]) / s.a[3:]
    age = (s.ts - t0) // DAY
    year = (age >= SPLIT_DAYS).astype(int)
    block = age // days
    raw, base = {}, {}
    for d in (1, -1):
        raw[d], base[d] = outcomes(s, d, hold), np.full(s.n, np.nan)
        for y in (0, 1):
            ok = np.flatnonzero((year == y) & np.isfinite(move) & np.isfinite(raw[d]))
            if len(ok) >= GROUPS * 5:
                for part in np.array_split(ok[np.argsort(move[ok], kind="stable")], GROUPS):
                    base[d][part] = raw[d][part].mean()
    cost = COST * s.c / (STOP * s.a)
    out, size = {}, int(2 * SPLIT_DAYS // days) + 2
    for rid, a in engine.speak(s).items():
        if RULES[rid].kind == "note":
            continue
        side = np.where(a != np.r_[0, a[:-1]], a, 0) if RULES[rid].kind == "state" else a
        got = np.zeros((size, FIELDS))
        for d in (1, -1):
            i = np.flatnonzero((side == d) & np.isfinite(base[d]))
            r = raw[d][i]
            for f, v in enumerate((np.ones(len(i)), r - cost[i], r, r - base[d][i], r > 0, (r - cost[i]) * (d == 1))):
                got[:, f] += np.bincount(block[i], v, minlength=size)[:size]
        out[rid] = got
    return out


def shift_int(x, k):
    """An event series k candles later."""
    return np.r_[np.zeros(k, x.dtype), x[:-k]]


def ratio(sums, counts):
    """Mean per trade with a 95 % interval and the one-sided p that it is above 0, blocks as the unit."""
    use = counts > 0
    b, n = int(use.sum()), counts.sum()
    if b < 5 or not n:
        return None
    m = sums.sum() / n
    se = np.sqrt(b / (b - 1) * ((sums[use] - m * counts[use]) ** 2).sum()) / n
    t = stats.t(b - 1)
    return float(m), float(m - t.ppf(.975) * se), float(m + t.ppf(.975) * se), float(t.sf(m / se)) if se > 0 else 1.


def numbers(got, days):
    """The table row of one rule on one timeframe."""
    cut = int(np.ceil(SPLIT_DAYS / days))
    out, r = {"n": int(got[:, 0].sum())}, lambda x, f: ratio(x[:, f], x[:, 0])  # noqa: E731
    if not out["n"]:
        return None
    net, gross, edge = r(got, 1), r(got, 2), r(got, 3)
    if net is None:
        return None
    out.update(net=net[0], net_lo=net[1], net_hi=net[2], gross=gross[0], edge=edge[0], edge_lo=edge[1], edge_hi=edge[2], won=float(got[:, 4].sum() / got[:, 0].sum()))
    for name, x in (("first", got[:cut]), ("second", got[cut:])):
        net, edge = r(x, 1), r(x, 3)
        if net and edge:
            out[name] = {"n": int(x[:, 0].sum()), "net": net[0], "net_lo": net[1], "p": net[3], "edge": edge[0], "edge_lo": edge[1]}
    return out


def table(total):
    """{tf: {rule: numbers}} with Holm's correction over everything that had enough trades in the first year."""
    res = {tf: {rid: x for rid, got in rules.items() if (x := numbers(got, TFS[tf][2]))} for tf, rules in total.items()}
    tried = sorted((x["first"]["p"], tf, rid) for tf, rules in res.items() for rid, x in rules.items() if x.get("first", {}).get("n", 0) >= MIN_N)
    top = 0.
    for k, (p, tf, rid) in enumerate(tried):
        top = max(top, min(1., p * (len(tried) - k)))
        res[tf][rid]["first"]["p_all"] = top
    clean = lambda v: {k: clean(x) for k, x in v.items()} if isinstance(v, dict) else round(v, 5) if isinstance(v, float) else v  # noqa: E731
    return clean(res), len(tried)


def add(total, part):
    for tf, rules in part.items():
        for rid, got in rules.items():
            total.setdefault(tf, {})[rid] = total.get(tf, {}).get(rid, 0) + got


def coin(job):
    name, t0 = job
    x = np.load(DATA / f"{name}.npz")["x"]
    b = np.load(DATA / "BTCUSDT.npz")["x"]
    fund = np.load(DATA / f"{name}-funding.npz")["x"] if (DATA / f"{name}-funding.npz").exists() else None
    out = {}
    for tf, (k, _hold, _days) in TFS.items():
        y, bb = resample(x, k), resample(b, k)
        if len(y) < 300:
            continue
        at = np.searchsorted(bb[:, 0], y[:, 0])
        btc = bb[np.minimum(at, len(bb) - 1), 4] if name != "BTCUSDT" and np.array_equal(bb[np.minimum(at, len(bb) - 1), 0], y[:, 0]) else None
        rate = None
        if fund is not None and len(fund):
            j = np.searchsorted(fund[:, 0], y[:, 0] + k * HOUR, "right") - 1
            rate = np.where(j >= 0, fund[np.maximum(j, 0), 1], np.nan)
        out[tf] = score(Series(y, btc=btc, funding=rate), tf, t0)
    return out


def random_coin(seed):
    from agents.A009_Technical_Pattern_Intelligence.tests.test_a009_rulebook import market
    x, btc, fund = market(17_520, HOUR, 1000 + seed)
    out, t0 = {}, int(x[0, 0])
    for tf, (k, _h, _d) in TFS.items():
        y = resample(x, k)
        out[tf] = score(Series(y, btc=btc[k - 1::k][:len(y)], funding=fund[k - 1::k][:len(y)]), tf, t0)
    return out


def markdown(res, tried, chance):
    names, lines = engine.catalog(), ["# The exam of the rule book: results", "", "Rules and pass rule: PREREGISTRATION.md. R = the 2 ATR at risk; net = after 0.10 % cost; edge = against the same trade after a like move.", ""]
    ok = [(tf, rid) for tf in res for rid in res[tf] if engine.passed(res[tf][rid])]
    lines += [f"**Passed: {len(ok)}** of {tried} rule and timeframe pairs with enough trades. {', '.join(f'{rid} on {tf}' for tf, rid in ok)}", "",
              f"On random prices, 10 batches: {chance['passed']} passed, {chance['outside']} % of the edges outside their 95 % interval (5 is right)."]
    for tf, rules in res.items():
        lines += ["", f"## {tf}", "", "| rule | name | trades | won % | net R [95 %] | edge R [95 %] | year 1 net / year 2 net | verdict |", "|---|---|---|---|---|---|---|---|"]
        for rid, x in sorted(rules.items(), key=lambda kv: -kv[1]["net"]):
            y = [f"{x[k]['net']:+.3f}" if k in x else "-" for k in ("first", "second")]
            v = "PASSED" if engine.passed(x) else "too few" if x["n"] < 200 else "loses" if x["net_hi"] < 0 else "no edge"
            lines.append(f"| {rid} | {names.get(rid, {}).get('name', '')} | {x['n']} | {100 * x['won']:.0f} | {x['net']:+.3f} [{x['net_lo']:+.3f}, {x['net_hi']:+.3f}] | {x['edge']:+.3f} [{x['edge_lo']:+.3f}, {x['edge_hi']:+.3f}] | {y[0]} / {y[1]} | {v} |")
    return "\n".join(lines) + "\n"


def run(fn, jobs, say=40):
    total = {}
    with ProcessPoolExecutor(3) as pool:
        for i, part in enumerate(pool.map(fn, jobs, chunksize=2), 1):
            add(total, part)
            if i % say == 0 or i == len(jobs):
                print(i, "of", len(jobs), flush=True)
    return table(total)


def main(argv):
    if argv[1:] == ["random"]:
        # Many rules are cousins and are right or wrong together, so one batch says little: ten separate batches of 12 series.
        batches = [{} for _ in range(10)]
        with ProcessPoolExecutor(3) as pool:
            for i, part in enumerate(pool.map(random_coin, range(120), chunksize=2)):
                add(batches[i % 10], part)
        got = [table(b) for b in batches]
        rows = {tf: [[x for x in res[tf].values() if x["n"] >= 200] for res, _tried in got] for tf in TFS}
        share = lambda xs: 100 * sum(x["edge_lo"] > 0 or x["edge_hi"] < 0 for x in xs) / len(xs)  # noqa: E731
        out = {"tried": got[0][1], "batches": 10, "passed": sum(engine.passed(x) for tf in rows for b in rows[tf] for x in b),
               "outside": round(share([x for tf in rows for b in rows[tf] for x in b]), 1), "outside_by_batch": {tf: [round(share(b), 1) for b in rows[tf]] for tf in rows},
               "mean_edge": round(float(np.mean([x["edge"] for tf in rows for b in rows[tf] for x in b])), 4)}
        (HERE / "random.json").write_text(json.dumps(out), encoding="utf-8")
        print(json.dumps(out))
        return
    coins = [c for c in json.loads((DATA / "coins.json").read_text(encoding="utf-8"))["coins"] if (DATA / f"{c}.npz").exists()]
    t0 = int(np.load(DATA / "BTCUSDT.npz")["x"][0, 0])
    res, tried = run(coin, [(c, t0) for c in coins])
    (HERE / "results.json").write_text(json.dumps({"coins": len(coins), "tried": tried, "results": res}), encoding="utf-8")
    (HERE / "results.md").write_text(markdown(res, tried, json.loads((HERE / "random.json").read_text(encoding="utf-8"))), encoding="utf-8")
    print("passed:", [(tf, rid) for tf in res for rid in res[tf] if engine.passed(res[tf][rid])])


if __name__ == "__main__":
    main(sys.argv)
