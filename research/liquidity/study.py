"""Do liquidity sweeps make money, and does the level matter? Rules, fixed before the run: PREREGISTRATION.md.

    python -I research/liquidity/study.py random     the method check on random prices, writes random.json
    python -I research/liquidity/study.py            the real run (offline, about 200 coins), writes results.json and results.md
"""
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[1]), str(HERE.parent / "fvg"), str(HERE.parent / "green_run")]
import runup  # noqa: E402
import trade  # noqa: E402
from study import matched  # noqa: E402  (research/fvg/study.py; this file runs as __main__ or liquidity_study)
from agents.A009_Technical_Pattern_Intelligence import liquidity as q  # noqa: E402

KNOWN = [f"{c}USDT" for c in "BNB BTC DOGE ENA ETH NEAR PEPE SOL SUI TRX UNI XRP ZEC".split()]
SEED, SOME, SERIES = 26, 40, 24
RANK = {"PW": 0, "PD": 1, "EQ": 2}  # else 3, a single swing
CLASS = ("week", "day", "equal", "swing")
MIN_RR = 1.5


def play(h, l, c, i, d, entry, stop, rrs, wait=0):
    """R of one trade per target in `rrs` (nan = no such target or the data ends first). wait 0 = entered at the close
    of `i`; else a limit order for `wait` candles. None when it is not filled."""
    end = i + wait + trade.HOLD + 2
    hi, lo, cl = (h[i:end], l[i:end], c[i:end]) if d == 1 else (-l[i:end], -h[i:end], -c[i:end])
    entry, stop, f = d * entry, d * stop, 0
    if wait:
        f = trade.s._first(lo[1:wait + 1] <= entry)
        if f is None:
            return None
        f += 1
    got = [None if not rr else trade._exit(hi, lo, cl, f, entry, stop, entry - stop, rr) for rr in rrs]
    return [np.nan if r is None else r for r in got]


def sweeps(found):
    """One event per confirming candle and direction, filed under its strongest level."""
    best = {}
    for x in found:
        if x["state"] == "swept":
            key, rank = (x["at"], x["dir"]), RANK.get(x["name"][:2], 3)
            if key not in best or rank < best[key][0]:
                best[key] = (rank, x)
    return [(rank, x) for _, (rank, x) in sorted(best.items())]


def next_level(found):
    """(candle, direction, entry) -> price of the level a trade that way heads for."""
    col = {k: np.array([np.inf if x[k] is None else x[k] for x in found]) for k in ("price", "known", "crossed", "until")}
    end, high = np.minimum(col["crossed"], col["until"]), np.array([x["kind"] == "H" for x in found])
    strong = np.array([x["name"] in q.STRONG for x in found])

    def find(i, d, entry):
        ok = (col["known"] <= i) & (end > i) & (high == (d == 1)) & (d * (col["price"] - entry) > 0)
        ok = ok & strong if (ok & strong).any() else ok
        return None if not ok.any() else float(entry + d * np.abs(col["price"][ok] - entry).min())
    return find


def coin_trades(x, rng):
    """Every real and fake trade of one series [open ms, open, high, low, close]."""
    ts, (o, h, l, c) = x[:, 0].astype(np.int64), x[:, 1:5].T
    n, a, rows = len(c), None, []
    if n < 400:
        return rows
    found = q.levels(ts, h, l, c)
    a, fast, breaks, gaps = q.context(o, h, l, c)
    events, day, costs = sweeps(found), ts // q.DAY, trade.COST

    def put(test, real, i, rank, entry, stop, got):
        if got is not None:
            rows.append((test, real, day[i], rank, *got, costs * entry / abs(entry - stop)))

    pools = {}
    for d in (1, -1):
        used = np.zeros(n, bool)
        used[[e["at"] for _, e in events if e["dir"] == d]] = True
        for span in (1, 2):
            tip = (l if d == 1 else -h).copy()
            if span == 2:
                tip[1:] = np.minimum(tip[1:], tip[:-1])
            size = (d * c - tip) / a
            ok = np.flatnonzero(~used & np.isfinite(size) & (size > 0))
            ok = ok[np.argsort(size[ok], kind="stable")]
            pools[d, span] = ok, size[ok], size
    for rank, e in events:
        t, d = e["at"], e["dir"]
        ok, sizes, size = pools[d, t - e["crossed"] + 1]
        if not np.isfinite(size[t]) or not size[t] > 0:
            continue
        for real, k in [(1, t), *((0, k) for k in ok[matched(sizes, size[t], rng)])]:
            stop = c[k] - d * (size[k] + q.STOP_ATR) * a[k]
            put("sweep", real, t, rank, c[k], stop, play(h, l, c, k, d, c[k], stop, (1, 2, None)))

    move = np.full(n, np.nan)
    move[3:] = (c[3:] - c[:-3]) / a[3:]
    orders = {}
    for rank, e in events:
        order = q.setup(o, h, l, c, e, a, fast, breaks, gaps) if rank < 3 else None
        if order and np.isfinite(move[order["i"]]):
            orders[order["i"], order["dir"]] = (rank, order)  # two sweeps before one break are one trade, with the later sweep's stop
    used = np.zeros(n, bool)
    used[[i for i, _ in orders]] = True
    ok = np.flatnonzero(~used & np.isfinite(move))
    ok, find = ok[np.argsort(move[ok], kind="stable")], next_level(found)
    for (i, d), (rank, order) in orders.items():
        entry, stop = order["entry"], order["stop"]
        dist, risk = (c[i] - entry) / a[i], (entry - stop) / a[i]
        goal = find(i, d, entry)
        rr = None if goal is None else (abs(goal - entry) / a[i] - q.STOP_ATR) / abs(risk)
        rrs = (1, 2, rr if rr and rr >= MIN_RR else None)
        for real, k in [(1, i), *((0, k) for k in ok[matched(move[ok], move[i], rng)])]:
            e2 = c[k] - dist * a[k]
            put("m03", real, i, rank, e2, e2 - risk * a[k], play(h, l, c, k, d, e2, e2 - risk * a[k], rrs, q.SETUP_WAIT))
    return rows


def table(rows, **tags):
    return pd.DataFrame(rows, columns=["test", "real", "day", "rank", "r1", "r2", "rl", "cost"]).assign(**tags)


def one(job):
    coin, tf, group = job
    x = runup.resample(np.load(runup.DATA / f"{coin}.npz")["x"], runup.TFS[tf])
    return table(coin_trades(x, np.random.default_rng([SEED, sum(map(ord, coin)), runup.TFS[tf]])), tf=tf, group=group)


def random_series(k, n=17_520, sub=200):
    """Hourly candles without any pattern: a random walk with volatility clusters."""
    rng = np.random.default_rng([7, k])
    vol, x = np.empty(n), 0.0
    for i, z in enumerate(rng.normal(size=n)):
        x = 0.98 * x + 0.15 * z
        vol[i] = x
    path = 100 * np.exp(np.cumsum((rng.normal(size=(n, sub)) * (0.005 * np.exp(vol) / np.sqrt(sub))[:, None]).ravel())).reshape(n, sub)
    close = path[:, -1]
    open_ = np.r_[100.0, close[:-1]]
    ts = 1_735_000_000_000 // q.DAY * q.DAY + np.arange(n) * 3_600_000
    return table(coin_trades(np.c_[ts, open_, np.maximum(path.max(1), open_), np.minimum(path.min(1), open_), close], rng), tf="random", group="R", series=k)


CELLS = [("sweep", name, ranks, key) for name, ranks in (("strong", (0, 1, 2)), ("week", (0,)), ("day", (1,)), ("equal", (2,)), ("swing", (3,)))
         for key in ("r1", "r2")] + [("m03", "strong", (0, 1, 2), key) for key in ("r1", "r2", "rl")]


def summarise(t, rng):
    out = {}
    for test, name, ranks, key in CELLS:
        sub = t[(t.test == test) & t["rank"].isin(ranks)].dropna(subset=[key])
        net = trade.interval(sub.assign(net=sub[key] - sub.cost), "net", rng)
        gross = trade.interval(sub, key, rng)  # real minus fake before cost: a fee is not a pattern
        if net is None:
            continue
        real, fake = sub[sub.real == 1], sub[sub.real == 0]
        won = (lambda f: round(100 * float((f[key] > 0).mean()), 1))
        out[f"{test} {name} {key}"] = {"n": net["n"], "won": won(real), "won_fake": won(fake), "gross": round(gross["real"], 3), "gross_fake": round(gross["fake"], 3),
                                       "diff": round(gross["diff"], 3), "diff_lo": round(gross["lo"], 3), "diff_hi": round(gross["hi"], 3),
                                       "net": round(net["real"], 3), "lo": round(net["real_lo"], 3), "hi": round(net["real_hi"], 3)}
    return out


MAIN = {"The sweep alone, strong levels, 2R": "sweep strong r2", "M03, liquidity target": "m03 strong rl"}


def verdicts(res, tilt):
    """{tf: {main cell: {"money": bool, "level": bool}}}; both groups must agree."""
    out = {}
    for tf in ("1h", "4h"):
        for cell in MAIN.values():
            both = [res[tf][g].get(cell) for g in "AB"]
            floor = max(0, tilt.get(cell, {}).get("diff", 0))
            out.setdefault(tf, {})[cell] = {"money": all(x and x["lo"] > 0 for x in both), "level": all(x and x["diff_lo"] > floor for x in both)}
    return out


def markdown(res, tilt, said):
    say = lambda r: f"| {r['n']} | {r['won']} ({r['won_fake']}) | {r['gross']:+} ({r['gross_fake']:+}) | {r['diff']:+} [{r['diff_lo']:+}, {r['diff_hi']:+}] | **{r['net']:+}** [{r['lo']:+}, {r['hi']:+}] |"  # noqa: E731
    head = ["| test | level | target | trades | won % (fake) | R before cost (fake) | real minus fake, 95 % | R after cost, 95 % |", "|---|---|---|---|---|---|---|---|"]
    goal = {"r1": "1R", "r2": "2R", "rl": "liquidity"}
    lines = ["# Liquidity sweeps: results", "", "Rules: PREREGISTRATION.md. R = the amount risked on one trade. A = 13 big coins, B = the other coins.", "", "## Verdicts", "",
             "| timeframe | test | makes money | the level adds something |", "|---|---|---|---|"]
    lines += [f"| {tf} | {name} | {'YES' if v[cell]['money'] else 'no'} | {'YES' if v[cell]['level'] else 'no'} |" for tf, v in said.items() for name, cell in MAIN.items()]
    for title, r in [(f"{tf}, group {g}", res[tf][g]) for tf in res for g in "AB"] + [("Random prices (the test's own tilt)", tilt)]:
        lines += ["", f"## {title}", "", *head, *(f"| {k.split()[0]} | {k.split()[1]} | {goal[k.split()[2]]} {say(x)}" for k, x in r.items())]
    return "\n".join(lines) + "\n"


def main(argv):
    rng = np.random.default_rng(SEED)
    if argv[1:] == ["random"]:
        with ProcessPoolExecutor(3) as pool:
            t = pd.concat(pool.map(random_series, range(SERIES)), ignore_index=True)
        t["day"] += t.series * 100_000  # the series have nothing to do with each other, so their days are separate days
        tilt = summarise(t, rng)
        (HERE / "random.json").write_text(json.dumps(tilt), encoding="utf-8")
        for k, r in tilt.items():
            print(k, r)
        return
    tilt = json.loads((HERE / "random.json").read_text(encoding="utf-8"))
    others = [c for c in json.loads((runup.DATA / "coins.json").read_text(encoding="utf-8"))["coins"] if c not in KNOWN]
    some, res = sorted(rng.choice(others, SOME, replace=False)), {}
    with ProcessPoolExecutor(3) as pool:
        for tf in ("4h", "1h", "15m"):
            for group, coins in (("A", KNOWN), ("B", some if tf == "15m" else others)):
                t = pd.concat(pool.map(one, [(str(c), tf, group) for c in coins], chunksize=2), ignore_index=True)
                res.setdefault(tf, {})[group] = summarise(t, rng)
                print(tf, group, len(coins), "coins", len(t), "trades", flush=True)
    said = verdicts(res, tilt)
    (HERE / "results.json").write_text(json.dumps({"verdicts": said, **res}), encoding="utf-8")
    (HERE / "results.md").write_text(markdown(res, tilt, said), encoding="utf-8")
    print(json.dumps(said))


if __name__ == "__main__":
    main(sys.argv)
