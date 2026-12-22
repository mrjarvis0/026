"""The gap as a trade, real against fake zones, costs counted; and the first study's measures on new coins.
Rules, fixed before the run: PREREGISTRATION_2.md.

    python -I research/fvg/trade.py <folder of the 14 old coins> <folder of the new coins>

Writes results_trade.json, results_trade.md and results_new.json next to this file. Offline.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1])]
import study  # noqa: E402
from agents.A009_Technical_Pattern_Intelligence import structure as s  # noqa: E402

NEW = ("HOME", "龙虾")
WAIT, HOLD, BUFFER, COST, BOOT = 50, 100, 0.1, 0.001, 1000


def _exit(hi, lo, cl, f, entry, stop, risk, rr):
    """Result in R of a trade filled on candle `f`; None when the data ends before it is over."""
    if lo[f] <= stop:
        return -1.0
    stopped = s._first(lo[f + 1:f + HOLD + 1] <= stop)
    won = s._first(hi[f + 1:f + HOLD + 1] >= entry + rr * risk)
    if stopped is not None and (won is None or stopped <= won):
        return -1.0
    if won is not None:
        return float(rr)
    return float((cl[f + HOLD] - entry) / risk) if len(cl) > f + HOLD else None


def trade(h, l, c, i, d, top, bottom, a):
    """Limit order at the near edge of a zone known at candle `i`; None when price never reaches it."""
    end = i + WAIT + HOLD + 2
    hi, lo, cl, top, bottom = s._frame(h[i:end], l[i:end], c[i:end], d, top, bottom)
    entry, stop = top, bottom - BUFFER * a
    f = s._first(lo[1:WAIT + 1] <= entry)
    if f is None:
        return None
    risk = entry - stop
    return {"entry": abs(entry), "risk": risk, "r1": _exit(hi, lo, cl, f + 1, entry, stop, risk, 1), "r2": _exit(hi, lo, cl, f + 1, entry, stop, risk, 2)}


def strong_volume(vol, i):
    """The middle candle of the gap (i - 1) traded at least twice the average of the 20 candles before it."""
    return bool(i >= 21 and vol[i - 1] >= 2 * vol[i - 21:i - 1].mean())


def interval(t, col, rng):
    """Mean of `col` for real and fake rows, their difference, and 95 % intervals from resampling whole days."""
    g = t.dropna(subset=[col]).groupby(["day", "real"])[col].agg(["sum", "count"]).unstack("real", fill_value=0)
    if g.empty or ("count", 1) not in g or ("count", 0) not in g:
        return None
    arr = np.stack([g[("sum", 1)], g[("count", 1)], g[("sum", 0)], g[("count", 0)]], axis=1).astype(float)
    total = arr.sum(0)
    boot = np.array([arr[rng.integers(0, len(arr), len(arr))].sum(0) for _ in range(BOOT)])
    with np.errstate(invalid="ignore", divide="ignore"):
        real, fake = boot[:, 0] / boot[:, 1], boot[:, 2] / boot[:, 3]
    lo, hi = np.nanpercentile(real - fake, [2.5, 97.5])
    real_lo, real_hi = np.nanpercentile(real, [2.5, 97.5])
    r, f = total[0] / total[1], total[2] / total[3]
    return {"real": float(r), "fake": float(f), "diff": float(r - f), "lo": float(lo), "hi": float(hi),
            "real_lo": float(real_lo), "real_hi": float(real_hi), "n": int(total[1])}


def trades(folder, coin, tf, rng):
    """One row per filled trade, real gaps and their fake zones; fakes carry the real gap's tags."""
    d = study.load(folder, coin, tf)
    h, l, c, vol = (d[k].to_numpy(float) for k in ("High", "Low", "Close", "Volume"))
    days = (d.ts.dt.tz_localize(None).to_numpy().astype("datetime64[D]")).astype(int)
    n, a = len(c), s.atr(h, l, c)
    move = np.full(n, np.nan)
    move[3:] = (c[3:] - c[:-3]) / a[3:]
    gaps, sw, trend = s.fvgs(h, l, c), s.swings(h, l), s.trend(h, l)
    used = np.zeros(n, bool)
    used[[g["i"] for g in gaps]] = True
    ok = np.flatnonzero(~used & np.isfinite(move))
    pool = ok[np.argsort(move[ok], kind="stable")]
    sorted_moves, rows = move[pool], []
    for g in gaps:
        i, way = g["i"], g["dir"]
        if not np.isfinite(move[i]):
            continue
        top, bottom = g["top"], g["bottom"]
        dist, size = way * (c[i] - (top if way == 1 else bottom)) / a[i], (top - bottom) / a[i]
        tags = [days[i], 0 if size < 0.5 else 1 if size < 1 else 2, int(strong_volume(vol, i)), int(trend[i] * way),
                {None: 0, True: 1, False: -1}[s.in_fib_band(h, l, g, sw)]]
        zones = [(1, i, top, bottom)] + [(0, k, *study.fake_zone(way, dist, size, c[k], a[k])) for k in pool[study.matched(sorted_moves, move[i], rng)]]
        for real, k, t, b in zones:
            out = trade(h, l, c, k, way, t, b, a[k])
            if out:
                cost = COST * out["entry"] / out["risk"]
                rows.append([real, *tags, *(np.nan if out[x] is None else out[x] for x in ("r1", "r2")), cost])
    return pd.DataFrame(rows, columns=["real", "day", "size", "volume", "trend", "fib", "r1", "r2", "cost"]).assign(coin=coin)


BUCKETS = [("all", None, None), ("gap 0.25-0.5 ATR", "size", 0), ("gap 0.5-1 ATR", "size", 1), ("gap over 1 ATR", "size", 2),
           ("strong volume", "volume", 1), ("normal volume", "volume", 0), ("with trend", "trend", 1), ("against trend", "trend", -1),
           ("sideways", "trend", 0), ("in fib 50-61.8", "fib", 1), ("outside fib", "fib", -1)]


def summarise(t, coins, rng):
    out = {}
    buckets = BUCKETS + ([(f"coin {c}", "coin", c) for c in coins] if len(coins) < 5 else [])
    for name, col, value in buckets:
        sub = t if col is None else t[t[col] == value]
        row = {}
        for rr, key in (("1R", "r1"), ("2R", "r2")):
            x = sub.dropna(subset=[key])
            net = interval(x.assign(net=x[key] - x.cost), "net", rng)
            if net is None:
                continue
            real, fake = x[x.real == 1], x[x.real == 0]
            row[rr] = {"n": net["n"], "win_real": round(100 * float((real[key] == float(rr[0])).mean()), 1),
                       "win_fake": round(100 * float((fake[key] == float(rr[0])).mean()), 1),
                       "gross_real": round(float(real[key].mean()), 3), "gross_fake": round(float(fake[key].mean()), 3),
                       "cost_r": round(float(real.cost.median()), 3),
                       **{k2: round(net[k1], 3) for k1, k2 in (("real", "net_real"), ("fake", "net_fake"), ("diff", "diff"),
                                                               ("lo", "lo"), ("hi", "hi"), ("real_lo", "real_lo"), ("real_hi", "real_hi"))}}
        out[name] = row
    return out


def new_measures(folder, rng):
    """Part A: the first study's measures on the new coins, pooled, with day-resampled intervals."""
    out = {}
    for tf in study.TFS:
        parts = []
        for coin in NEW:
            d = study.load(folder, coin, tf)
            df = study.measure(d.High.to_numpy(float), d.Low.to_numpy(float), d.Close.to_numpy(float), np.ones(len(d), int), rng)
            days = (d.ts.dt.tz_localize(None).to_numpy().astype("datetime64[D]")).astype(int)
            parts.append(df.assign(coin=coin, day=days[df.i.to_numpy()]))
        t = pd.concat(parts, ignore_index=True)
        for kind, names in study.NAMES.items():
            for metric in names:
                sub = t[t.kind == kind]
                r = interval(sub, metric, rng)
                if r is None:
                    continue
                per = {c: interval(sub[sub.coin == c], metric, rng) for c in NEW}
                per = {c: round(100 * v["diff"], 1) for c, v in per.items() if v}
                row = {k: round(100 * r[k], 1) for k in ("real", "fake", "diff", "lo", "hi")}
                row.update(n=r["n"], coins=per, different=bool(abs(row["diff"]) >= 3 and (row["lo"] > 0 or row["hi"] < 0)
                                                               and len({v > 0 for v in per.values()}) == 1))
                out.setdefault(tf, {}).setdefault(kind, {})[metric] = row
    return out


def markdown(res, new):
    lines = ["# FVG as a trade, and the new coins", "", "Rules: PREREGISTRATION_2.md. R = the amount risked on one trade.", ""]
    for group, title in (("old", "14 old coins (spot, 2 years)"), ("new", "HOMEUSDT and 龙虾USDT (perpetuals, from listing)")):
        lines += [f"## Every gap traded: {title}", "",
                  "| timeframe | target | trades | hit target % (fake) | R before cost (fake) | fees, R (average) | R after cost (fake) | real minus fake, 95 % |", "|---|---|---|---|---|---|---|---|"]
        for tf in study.TFS:
            for rr, r in res[group][tf]["all"].items():
                lines.append(f"| {tf} | {rr} | {r['n']} | {r['win_real']} ({r['win_fake']}) | {r['gross_real']:+} ({r['gross_fake']:+}) | {r['gross_real'] - r['net_real']:.3f} | "
                             f"**{r['net_real']:+}** ({r['net_fake']:+}) | {r['diff']:+} [{r['lo']:+}, {r['hi']:+}] |")
        lines += ["", f"### Filters, target 2R: {title}", "", "R after cost, real gaps; in brackets real minus fake.", "",
                  "| filter | " + " | ".join(study.TFS) + " |", "|---|" + "---|" * len(study.TFS)]
        for name in res[group]["1h"]:
            cells = []
            for tf in study.TFS:
                r = res[group][tf].get(name, {}).get("2R")
                cells.append(f"{r['net_real']:+} ({r['diff']:+}{' *' if r['lo'] > 0 else ''}), n {r['n']}" if r else "-")
            lines.append(f"| {name} | " + " | ".join(cells) + " |")
        lines += ["", "`*` = real minus fake interval above 0.", ""]
    lines += ["## New coins, the first study's measures (pooled)", "", "| timeframe | what | n | real % | fake % | difference, 95 % | verdict |", "|---|---|---|---|---|---|---|"]
    for tf in study.TFS:
        for kind, names in study.NAMES.items():
            for metric, name in names.items():
                r = new[tf][kind].get(metric)
                if r:
                    lines.append(f"| {tf} | {kind}: {name} | {r['n']} | {r['real']} | {r['fake']} | {r['diff']:+} [{r['lo']:+}, {r['hi']:+}] | {'DIFFERENT' if r['different'] else 'no different'} |")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    old, fresh = Path(sys.argv[1]), Path(sys.argv[2])
    rng, res = np.random.default_rng(study.SEED), {}
    for group, folder, coins in (("old", old, study.COINS), ("new", fresh, NEW)):
        for tf in study.TFS:
            t = pd.concat([trades(folder, coin, tf, rng) for coin in coins], ignore_index=True)
            res.setdefault(group, {})[tf] = summarise(t, coins, rng)
            print(group, tf, len(t), "trades", flush=True)
    new = new_measures(fresh, rng)
    for name, obj in (("results_trade.json", res), ("results_new.json", new)):
        (HERE / name).write_text(json.dumps(obj), encoding="utf-8")
    (HERE / "results_trade.md").write_text(markdown(res, new), encoding="utf-8")
    print("written")
