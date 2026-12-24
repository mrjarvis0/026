"""Liquidity levels, sweeps and the sweep setup, from finished candles. Marks and measures only, never advice.

Rules: docs/rules/02-liquidity.md (L01 swing levels, L02 equal highs and lows, L03 sweeps, L06 yesterday's and last week's
high and low) and docs/rules/09-setups.md (M03). As in structure.py nothing looks past the candle it is working on, and the
chart and the backtest (research/liquidity/study.py) both call this file.

A level: name, kind ("H" above price, "L" below), price, from (where its line starts), known (the candle at whose close it
is known), until (it stops counting there; None = never), touches. `fate` adds what price did to it.
"""
from __future__ import annotations

import numpy as np

from .structure import _first, atr, breakouts, fvgs, swings

EQUAL_ATR = 0.2      # two highs this close are "equal"
LOOK = 300           # candles back a second equal high may be from the first: the length of the chart
SETUP_WAIT = 10      # M03: candles after the sweep in which the fast break must come
BODY_N, BODY_X, BODY_SHARE = 20, 1.5, 0.6  # Z01: a fast candle
STOP_ATR = 0.1
DAY = 86_400_000
NEAREST = 3          # L01: untouched swing levels shown on each side of the price
STRONG = ("EQH", "EQL", "PDH", "PDL", "PWH", "PWL")


def equal_levels(h, l, c, sw, a):
    """L02. The outer price of two or more swings within 0.2 ATR and no close beyond it between them. A further equal
    swing replaces the level by a stronger one, so one move past them counts once. `members` are positions in `sw`."""
    out, groups = [], {"H": [], "L": []}
    for pos, w in enumerate(sw):
        kind, i, known = w["kind"], w["i"], w["known"]
        d, x = (1, h) if kind == "H" else (-1, l)
        mine = {"price": w["price"], "from": i, "last": i, "members": [pos], "level": None}
        for g in reversed(groups[kind]):
            if i - g["last"] > LOOK:
                break
            price = max(g["price"], w["price"], key=lambda p: d * p)
            if abs(g["price"] - w["price"]) <= EQUAL_ATR * a[known] and (d * (c[g["from"] + 1:i] - price)).max() <= 0:
                level = {"name": "EQ" + kind, "kind": kind, "price": price, "from": g["from"], "known": known, "until": None,
                         "touches": len(g["members"]) + 1, "members": [*g["members"], pos]}
                if g["level"] is not None:
                    g["level"]["until"] = known
                out.append(level)
                mine = {"price": price, "from": g["from"], "last": i, "members": level["members"], "level": level}
                break
        groups[kind].append(mine)
    return out


def swing_levels(sw, pools):
    """L01. Every swing, until it becomes part of an equal level."""
    joined = {}
    for p in pools:
        for m in p["members"]:
            joined.setdefault(m, p["known"])
    return [{"name": "BSL" if w["kind"] == "H" else "SSL", "kind": w["kind"], "price": w["price"], "from": w["i"], "known": w["known"],
             "until": joined.get(k), "touches": 1} for k, w in enumerate(sw)]


def daily(ts, h, l):
    """Finished UTC days made from the candles themselves; a day with a missing candle is left out."""
    if len(ts) < 2:
        return []
    size, day = DAY // int(np.diff(ts).min()), ts // DAY
    first = np.flatnonzero(np.r_[True, day[1:] != day[:-1]])
    full = np.diff(np.r_[first, len(ts)]) == size
    return [[int(t), 0.0, float(x), float(y)] for t, x, y, ok in
            zip(day[first] * DAY, np.maximum.reduceat(h, first), np.minimum.reduceat(l, first), full) if ok]


def prior_levels(days, ts):
    """L06. High and low of the finished UTC day and Monday-to-Sunday week before each candle. `days`: finished daily
    candles [open ms, open, high, low, ...]. A period that lacks a day gives no level."""
    out = []
    if not len(days) or len(ts) < 2:
        return out
    d = np.array([r[:4] for r in days], dtype=float)
    d_open = d[:, 0].astype(np.int64)
    for name, size, key in (("PD", 1, lambda t: t // DAY), ("PW", 7, lambda t: (t // DAY + 3) // 7)):  # 1970-01-01 was a Thursday
        if name == "PD" and ts[1] - ts[0] >= DAY:
            continue
        chart, of_day = key(ts), key(d_open)
        for p in np.unique(chart):
            a, b = np.searchsorted(of_day, [p - 1, p])
            if b - a != size:
                continue
            start, end = (int(x) for x in np.searchsorted(chart, [p, p + 1]))
            earlier = d[(of_day == p) & (d_open < ts[0])]  # days of this period that are not, or only partly, on the chart
            for kind, price, gone in (("H", d[a:b, 2].max(), earlier[:, 2]), ("L", d[a:b, 3].min(), -earlier[:, 3])):
                if len(gone) and gone.max() > (price if kind == "H" else -price):
                    continue  # passed before the chart begins, or perhaps so
                out.append({"name": name + kind, "kind": kind, "price": float(price), "from": start, "known": start - 1, "until": end, "touches": 1})
    return out


def fate(h, l, c, level):
    """L03. alive; swept = a wick beyond, closed back on that or the next candle; broken = both closed beyond;
    testing = the newest candle closed beyond and the next decides; expired = its time ran out first."""
    d, price, n = 1 if level["kind"] == "H" else -1, level["price"], len(c)
    start, end = level["known"] + 1, n if level["until"] is None else min(level["until"], n)
    k = _first((h if d == 1 else l)[start:end] * d > price * d)
    out = {"state": "alive" if level["until"] is None or level["until"] >= n else "expired", "crossed": None, "at": None, "dir": -d, "extreme": None}
    if k is None:
        return out
    t = start + k
    out.update(state="testing", crossed=t, at=t)
    if d * c[t] >= d * price:
        if t + 1 >= n:
            return out
        out["at"] = t + 1
    x = (h if d == 1 else -l)[t:out["at"] + 1].max()
    out.update(state="swept" if d * c[out["at"]] < d * price else "broken", extreme=float(d * x))
    return out


def levels(ts, h, l, c, days=None):
    """Every level of these candles with its fate. Without `days` the days are made from the candles."""
    sw = swings(h, l)
    pools = equal_levels(h, l, c, sw, atr(h, l, c))
    found = [*pools, *prior_levels(daily(ts, h, l) if days is None else days, ts), *swing_levels(sw, pools)]
    return [{**x, **fate(h, l, c, x)} for x in found]


def chart_levels(candles, days=None):
    """What the chart draws: strong levels that are alive or swept, the nearest untouched swings, and swept swings."""
    x = np.array([r[:6] for r in candles], dtype=float)
    ts, h, l, c = x[:, 0].astype(np.int64), x[:, 2], x[:, 3], x[:, 4]
    found = [v for v in levels(ts, h, l, c, days) if v["state"] in ("alive", "testing", "swept")]
    far = {id(v) for name in ("BSL", "SSL") for v in
           sorted((v for v in found if v["name"] == name and v["state"] == "alive"), key=lambda v: abs(v["price"] - c[-1]))[NEAREST:]}
    keep = ("name", "kind", "price", "from", "touches", "state", "crossed", "at", "dir", "extreme")
    return [{k: v[k].item() if isinstance(v[k], np.generic) else v[k] for k in keep} for v in found if id(v) not in far]


def context(o, h, l, c):
    """What `setup` needs from a whole series: ATR, fast candles (+1, -1, 0), breakouts and gaps by candle."""
    body, size = c - o, np.abs(c - o)
    mean = np.full(len(c), np.nan)
    if len(c) > BODY_N:
        mean[BODY_N:] = np.convolve(size, np.ones(BODY_N) / BODY_N, "valid")[:-1]  # the 20 candles before, not this one
    fast = np.where((size > 0) & (size >= BODY_X * mean) & (size >= BODY_SHARE * (h - l)), np.sign(body), 0).astype(int)
    return atr(h, l, c), fast, {(b["i"], b["dir"]) for b in breakouts(h, l, c)}, {(g["i"], g["dir"]): g for g in fvgs(h, l, c)}


def setup(o, h, l, c, sweep, a, fast, breaks, gaps):
    """M03 after one sweep: a fast candle closes beyond the last swing on the other side within 10 candles and leaves a
    gap. Gives the limit order, {i: candle at whose close it can be placed, dir, entry, stop}, or None."""
    d, t = sweep["dir"], sweep["at"]
    for m in range(t + 1, min(t + SETUP_WAIT + 1, len(c))):
        if fast[m] != d or (m, d) not in breaks:
            continue
        g = next((gaps[i, d] for i in range(m + 1, t + 1, -1) if (i, d) in gaps), None)
        if g is None:
            continue
        entry, stop = g["top"] if d == 1 else g["bottom"], sweep["extreme"] - d * STOP_ATR * a[t]
        if d * (entry - stop) > 0:
            return {"i": max(m, g["i"]), "dir": d, "entry": float(entry), "stop": float(stop)}
    return None
