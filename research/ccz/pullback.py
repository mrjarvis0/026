"""CCZ (Counter Candle Zone) as a trade, real against fake zones, costs counted.
Rules, fixed before the run: PREREGISTRATION.md.

    python -I research/ccz/pullback.py <folder of the 14 old coins> <folder of HOME and 龙虾> <folder of random coins R0..R29>

Writes results.json and results.md next to this file. Offline.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "fvg"), str(HERE.parents[1])]
import study  # noqa: E402
import trade as gap  # noqa: E402  (the FVG study's exit rule and day-resampled interval)
from agents.A009_Technical_Pattern_Intelligence import structure as s  # noqa: E402

PEAK, BUFFER, WAIT, HOLD, COST = 2.0, 0.1, gap.WAIT, gap.HOLD, gap.COST
VARIANTS = {"A": {"trend_rule": True, "wait": WAIT}, "B": {"trend_rule": False, "wait": 200}}
WINDOW = (np.datetime64("2025-12-21T15:00"), np.datetime64("2026-12-21T18:45"))


def patterns(o, h, l, c):
    """3+ candles with the trend's colour, 1-2 of the other, then with-trend candles to a new extreme."""
    col, n, out = np.sign(c - o).astype(int), len(c), []
    for d in (1, -1):
        edge, run = h if d == 1 else -l, 0
        for i in range(n):
            if col[i] == d:
                run += 1
                continue
            if col[i] == -d and run >= 3:
                last = i + 1 if i + 1 < n and col[i + 1] == -d else i
                prior, j = edge[i - run:last + 1].max(), last + 1
                while j < n and col[j] == d and edge[j] <= prior:
                    j += 1
                if j < n and col[j] == d:
                    out.append({"k": j, "dir": d, "top": float(h[i:last + 1].max()), "bottom": float(l[i:last + 1].min()), "reds": last - i + 1})
            run = 0
    return sorted(out, key=lambda x: x["k"])


def trade(h, l, c, k, d, top, bottom, a, wait=WAIT):
    """From the candle `k` where the zone is known: wait for the peak, then a limit order at the near edge aimed at it.
    None when the data ends before the question is settled."""
    end = k + wait + HOLD + 2
    hi, lo, cl, top, bottom = s._frame(h[k:end], l[k:end], c[k:end], d, top, bottom)
    stop, goal, peak = bottom - BUFFER * a, top + PEAK * a, hi[0]
    for t in range(1, min(wait + 1, len(hi))):
        if peak >= goal:
            if lo[t] <= top:
                risk = top - stop
                rr = float((peak - top) / risk)
                return {"peaked": True, "came": True, "entry": float(abs(top)), "risk": float(risk), "rr": rr,
                        "r": gap._exit(hi, lo, cl, t, top, stop, risk, rr)}
        elif lo[t] <= stop:
            return {"peaked": False, "came": False}
        peak = max(peak, hi[t])
    return None if len(hi) <= wait else {"peaked": bool(peak >= goal), "came": False}


def first_at(values, start, level):
    """First position from `start` where values <= level, looking in growing chunks; None if never."""
    step = 64
    while start < len(values):
        hit = s._first(values[start:start + step] <= level)
        if hit is not None:
            return start + hit
        start, step = start + step, step * 4
    return None


def comeback(neg_hi, lo, k, top, bottom, a):
    """(went 2 ATR away, candles from `k` until price was back at the zone or None). Prices in the zone's own direction,
    highs negated. Breaking the zone before getting away ends it; there is no time limit."""
    away = first_at(neg_hi, k, -(top + PEAK * a))
    if away is None:
        return False, None
    broke = first_at(lo, k + 1, bottom - BUFFER * a)
    if broke is not None and broke <= away:
        return False, None
    back = first_at(lo, away + 1, top)
    return True, None if back is None else back - k


def zones(folder, coin, tf, rng, trend_rule=True):
    """Candles and every pattern's zone plus its fake zones: (real, pattern candle, zone's candle, way, reds, top, bottom)."""
    d = study.load(folder, coin, tf)
    o, h, l, c = (d[x].to_numpy(float) for x in ("Open", "High", "Low", "Close"))
    ts = d.ts.dt.tz_localize(None).to_numpy()
    days = ts.astype("datetime64[D]").astype(int)
    n, a, trend, found = len(c), s.atr(h, l, c), s.trend(h, l), patterns(o, h, l, c)
    move = np.full(n, np.nan)
    move[3:] = (c[3:] - c[:-3]) / a[3:]
    zoned = []
    for way in (1, -1):
        edge = h if way == 1 else -l
        mine = [x for x in found if x["dir"] == way]
        new_high = np.zeros(n, bool)
        new_high[4:] = edge[4:] > np.lib.stride_tricks.sliding_window_view(edge, 4)[:-1].max(1)
        used = np.zeros(n, bool)
        used[[x["k"] for x in mine]] = True
        ok = np.flatnonzero(~used & new_high & (trend == way if trend_rule else True) & np.isfinite(move))
        pool = ok[np.argsort(move[ok], kind="stable")]
        sorted_moves = move[pool]
        for x in mine:
            k, top, bottom = x["k"], x["top"], x["bottom"]
            if (trend_rule and trend[k] != way) or not np.isfinite(move[k]):
                continue
            dist = way * (c[k] - (top if way == 1 else bottom)) / a[k]
            size = (top - bottom) / a[k]
            zoned.append((1, k, k, way, x["reds"], top, bottom))
            zoned += [(0, k, q, way, x["reds"], *study.fake_zone(way, dist, size, c[q], a[q])) for q in pool[study.matched(sorted_moves, move[k], rng)]]
    return h, l, c, a, ts, days, zoned


def rows(folder, coin, tf, rng, trend_rule=True, wait=WAIT):
    """The trade on every pattern and fake zone."""
    h, l, c, a, ts, days, zoned = zones(folder, coin, tf, rng, trend_rule)
    out = []
    for real, k, q, way, reds, top, bottom in zoned:
        res = trade(h, l, c, q, way, top, bottom, a[q], wait)
        if res is None:
            continue
        r = res.get("r")
        cost = COST * res["entry"] / res["risk"] if res["came"] else np.nan
        out.append((real, ts[k], days[k], way, reds, float(res["peaked"]), float(res["came"]) if res["peaked"] else np.nan,
                    np.nan if r is None else r, np.nan if r is None else r - cost, res.get("rr", np.nan),
                    np.nan if r is None else float(r == res["rr"]), cost))
    return pd.DataFrame(out, columns=["real", "ts", "day", "dir", "reds", "peaked", "came", "r", "net", "rr", "won", "cost"]).assign(coin=coin)


def summary(t, rng):
    done = t.dropna(subset=["r"])
    net = gap.interval(done, "net", rng) if len(done) else None
    if net is None:
        return None
    real, fake = t[t.real == 1], t[t.real == 0]
    pct = lambda x: round(100 * float(x.mean()), 1)  # noqa: E731
    return {"patterns": len(real), "peaked": pct(real.peaked), "came": pct(real.came), "came_fake": pct(fake.came),
            "n": net["n"], "won": pct(real.won.dropna()), "won_fake": pct(fake.won.dropna()), "rr": round(float(real.rr.median()), 2),
            "gross": round(float(real.r.mean()), 3), "gross_fake": round(float(fake.r.mean()), 3), "cost": round(float(real.cost[real.r.notna()].mean()), 3),
            "net": round(net["real"], 3), "net_fake": round(net["fake"], 3), **{k: round(net[k], 3) for k in ("real_lo", "real_hi", "diff", "lo", "hi")}}


def breakdown(t, rng):
    cuts = {"all": t, "up trend": t[t.dir == 1], "down trend": t[t.dir == -1], "1 counter candle": t[t.reds == 1], "2 counter candles": t[t.reds == 2]}
    return {name: summary(sub, rng) for name, sub in cuts.items()}


GROUPS = [("old", "14 other coins (spot, 2 years)"), ("new", "HOMEUSDT and 龙虾USDT (perpetual, from listing)"),
          ("window", "HOMEUSDT, the operator's window 2025-12-21 to 2026-12-21"), ("random", "random prices, no pattern at all (1h)")]


def markdown(res):
    lines = ["# CCZ (Counter Candle Zone): results", "", "Rules: PREREGISTRATION.md (A: swing trend, waits 50; B: no trend rule, waits 200). R = the amount risked.", ""]
    for variant, key, title in [(v, k, x) for v in VARIANTS for k, x in GROUPS]:
        lines += [f"## Version {variant}: {title}", "",
                  "| timeframe | cut | patterns | peaked % | came back % (fake) | trades | old peak reached % (fake) | median reward, R | R before cost (fake) | cost, R | R after cost (fake) | real minus fake, 95 % |",
                  "|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for tf, cuts in res[variant][key].items():
            for name, r in cuts.items():
                if r:
                    lines.append(f"| {tf} | {name} | {r['patterns']} | {r['peaked']} | {r['came']} ({r['came_fake']}) | {r['n']} | {r['won']} ({r['won_fake']}) | {r['rr']} | "
                                 f"{r['gross']:+} ({r['gross_fake']:+}) | {r['cost']} | **{r['net']:+}** ({r['net_fake']:+}) | {r['diff']:+} [{r['lo']:+}, {r['hi']:+}] |")
        lines.append("")
    return "\n".join(lines)


if __name__ == "__main__":
    old, fresh, noise = (Path(x) for x in sys.argv[1:4])
    rng = np.random.default_rng(study.SEED)
    res = {v: {key: {} for key, _ in GROUPS} for v in VARIANTS}
    for variant, how in VARIANTS.items():
        for tf in study.TFS:
            for key, folder, coins in (("old", old, study.COINS), ("new", fresh, gap.NEW), ("random", noise, [f"R{i}" for i in range(30)])):
                if key == "random" and tf != "1h":
                    continue
                t = pd.concat([rows(folder, coin, tf, rng, **how) for coin in coins], ignore_index=True)
                res[variant][key][tf] = breakdown(t, rng)
                if key == "new":
                    res[variant]["window"][tf] = breakdown(t[(t.coin == "HOME") & (t.ts >= WINDOW[0]) & (t.ts <= WINDOW[1])], rng)
                print(variant, key, tf, len(t), "rows", flush=True)
    (HERE / "results.json").write_text(json.dumps(res), encoding="utf-8")
    (HERE / "results.md").write_text(markdown(res), encoding="utf-8")
    print("written")
