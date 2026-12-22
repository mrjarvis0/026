"""Does price treat fair value gaps and broken levels differently from fake ones? Rules: PREREGISTRATION.md.

    python research/fvg/study.py <folder with COIN-USDT_15m.csv.gz and COIN-USDT_1h.csv.gz>

Writes results.json and results.md next to this file. Offline; reads only that folder.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from agents.A009_Technical_Pattern_Intelligence import structure as s  # noqa: E402

COINS = "BNB BTC DOGE ENA ETH NEAR ONE PEPE SOL SUI TRX UNI XRP ZEC".split()
TFS = ("15m", "1h", "4h", "1d")
SPLIT = pd.Timestamp("2025-11-07", tz="UTC")
N_FAKE, POOL, SEED = 5, 200, 26
HORIZONS = (10, 50, 200)
METRICS = [f"{k}{h}" for k in ("touch", "half", "full") for h in HORIZONS] + ["bounce", "broke", "went", "failed"]


def fake_zone(d, dist, size, close, atr):
    """(top, bottom) of a zone as far from this close, and as tall, as the real one was, in ATR units."""
    near = close - d * dist * atr
    far = near - d * size * atr
    return (near, far) if d == 1 else (far, near)


def matched(moves, target, rng):
    """N_FAKE positions among the POOL entries of the sorted `moves` closest to `target`."""
    p = int(np.searchsorted(moves, target))
    lo, hi = max(0, p - POOL), min(len(moves), p + POOL)
    near = lo + np.argsort(np.abs(moves[lo:hi] - target), kind="stable")[:POOL]
    return rng.choice(near, size=min(N_FAKE, len(near)), replace=False)


def different(diff, coin_diffs, year1, year2):
    sign = 1 if diff > 0 else -1
    return bool(abs(diff) >= 3 and sum(sign * x > 0 for x in coin_diffs) >= 11 and sign * year1 > 0 and sign * year2 > 0)


def load(folder, coin, tf):
    d = pd.read_csv(folder / f"{coin}-USDT_{'15m' if tf == '15m' else '1h'}.csv.gz", parse_dates=["ts"])
    assert d.ts.diff().dropna().nunique() == 1, f"{coin} {tf}: gap in the candles"
    if tf in ("4h", "1d"):
        g = d.set_index("ts").resample("4h" if tf == "4h" else "1D")
        d = g.agg({"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"})[g.size() == (4 if tf == "4h" else 24)].reset_index()
    return d


def values(o, i, n, level):
    row = [np.nan if i + h >= n else float(o[k] is not None and o[k] <= h) for k in ("touch", "half", "full") for h in HORIZONS]
    react, follow = o["react"], o["follow"] if level else None
    row += [np.nan if react is None else float(react == x) for x in ("bounce", "break")]
    row += [np.nan if follow is None else float(follow == x) for x in ("went", "failed")]
    return row


def measure(h, l, c, year, rng):
    """One row per real event and per fake: [real, event candle, kind, year, trend (+1 with, -1 against), fib (+1 in band, -1 out), *METRICS]."""
    n, a = len(c), s.atr(h, l, c)
    move = np.full(n, np.nan)
    move[3:] = (c[3:] - c[:-3]) / a[3:]
    trend, sw, rows = s.trend(h, l), s.swings(h, l), []
    for kind, events in (("gap", s.fvgs(h, l, c)), ("level", s.breakouts(h, l, c))):
        used = np.zeros(n, bool)
        used[[e["i"] for e in events]] = True
        ok = np.flatnonzero(~used & np.isfinite(move))
        pool = ok[np.argsort(move[ok], kind="stable")]
        sorted_moves = move[pool]
        for e in events:
            i, d = e["i"], e["dir"]
            if not np.isfinite(move[i]):
                continue
            top, bottom = (e["top"], e["bottom"]) if kind == "gap" else (e["level"], e["level"])
            dist, size = d * (c[i] - (top if d == 1 else bottom)) / a[i], (top - bottom) / a[i]
            fib = {None: 0, True: 1, False: -1}[s.in_fib_band(h, l, e, sw)] if kind == "gap" else 0
            tags = [kind, year[i], int(trend[i] * d), fib]  # fakes carry the real event's tags, so groups compare like with like
            rows.append([1, i, *tags, *values(s.outcome(h, l, c, i, d, top, bottom, a[i]), i, n, kind == "level")])
            for k in pool[matched(sorted_moves, move[i], rng)]:
                t, b = fake_zone(d, dist, size, c[k], a[k])
                rows.append([0, i, *tags, *values(s.outcome(h, l, c, k, d, t, b, a[k]), k, n, kind == "level")])
    return pd.DataFrame(rows, columns=["real", "i", "kind", "year", "trend", "fib", *METRICS])


def counts(folder):
    rng, parts = np.random.default_rng(SEED), []
    for tf in TFS:
        for coin in COINS:
            d = load(folder, coin, tf)
            year = np.where(d.ts < SPLIT, 1, 2)
            df = measure(d.High.to_numpy(float), d.Low.to_numpy(float), d.Close.to_numpy(float), year, rng)
            long = df.melt(["real", "kind", "year", "trend", "fib"], METRICS, "metric", "x").dropna(subset=["x"])
            g = long.groupby(["kind", "metric", "real", "year", "trend", "fib"]).x.agg(["sum", "count"]).reset_index()
            parts.append(g.assign(tf=tf, coin=coin))
            print(tf, coin, int(df.real.sum()), "events", flush=True)
    return pd.concat(parts, ignore_index=True)


def rate(t, real):
    t = t[t.real == real]
    return 100 * t["sum"].sum() / t["count"].sum() if t["count"].sum() else float("nan")


def compare(t):
    """real %, fake %, difference in points and the number of real events."""
    r, f = rate(t, 1), rate(t, 0)
    return {"real": round(r, 1), "fake": round(f, 1), "diff": round(r - f, 1), "n": int(t[t.real == 1]["count"].sum())}


def summarise(all_counts):
    out = {}
    for (tf, kind, metric), t in all_counts.groupby(["tf", "kind", "metric"]):
        row = compare(t)
        coins = [compare(c)["diff"] for _, c in t.groupby("coin")]
        y1, y2 = compare(t[t.year == 1])["diff"], compare(t[t.year == 2])["diff"]
        sign = 1 if row["diff"] > 0 else -1
        row.update(coins=int(sum(sign * x > 0 for x in coins)), year1=y1, year2=y2, different=different(row["diff"], coins, y1, y2))
        if kind == "gap":
            row["trend"] = {name: compare(t[t.trend == v]) for name, v in (("with", 1), ("against", -1), ("sideways", 0))}
            row["fib"] = {name: compare(t[t.fib == v]) for name, v in (("in_band", 1), ("outside", -1))}
        out.setdefault(tf, {}).setdefault(kind, {})[metric] = row
    return out


NAMES = {
    "gap": {"touch10": "came back within 10 candles", "touch50": "came back within 50", "touch200": "came back within 200",
            "half50": "reached the middle within 50", "full50": "filled completely within 50", "full200": "filled completely within 200",
            "bounce": "after touching: turned 1 ATR away", "broke": "after touching: closed through"},
    "level": {"touch10": "retested within 10 candles", "touch50": "retested within 50", "bounce": "after retest: held",
              "broke": "after retest: broke", "went": "went 1 ATR further first", "failed": "closed back first (false breakout)"},
}


def markdown(res):
    lines = ["# Fair value gaps and breakouts: results", "",
             "Real % against fake-zone %, 14 coins, 2024-11-07 to 2026-11-06. Rules and pass rule: PREREGISTRATION.md.", ""]
    for tf in TFS:
        for kind, title in (("gap", "Fair value gaps"), ("level", "Breakout levels")):
            lines += [f"## {title}, {tf}", "", "| measure | n | real % | fake % | difference | coins | year 1 | year 2 | verdict |",
                      "|---|---|---|---|---|---|---|---|---|"]
            for m, name in NAMES[kind].items():
                r = res[tf][kind][m]
                verdict = ("BETTER than fake" if r["diff"] > 0 else "LOWER than fake") if r["different"] else "no different"
                lines.append(f"| {name} | {r['n']} | {r['real']} | {r['fake']} | {r['diff']:+} | {r['coins']}/14 | {r['year1']:+} | {r['year2']:+} | {verdict} |")
            lines.append("")
    lines += ["## Splits of the gaps (real minus fake, points; no pass rule)", "",
              "| timeframe | measure | with trend | against | sideways | in fib 50-61.8 | outside |", "|---|---|---|---|---|---|---|"]
    for tf in TFS:
        for m in ("touch50", "bounce"):
            r = res[tf]["gap"][m]
            cells = [r["trend"][k] for k in ("with", "against", "sideways")] + [r["fib"][k] for k in ("in_band", "outside")]
            lines.append(f"| {tf} | {NAMES['gap'][m]} | " + " | ".join(f"{x['diff']:+} (n {x['n']})" for x in cells) + " |")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    res = summarise(counts(Path(sys.argv[1])))
    (HERE / "results.json").write_text(json.dumps(res), encoding="utf-8")
    (HERE / "results.md").write_text(markdown(res), encoding="utf-8")
    print(markdown(res))
