"""Rules read from the shape of price: structure, liquidity, zones, levels, candles, patterns, Wyckoff, Elliott, harmonics.

The ids are those of docs/rules/*.md, which holds the exact wording. A pattern built on swings speaks when its last swing
is known (5 candles later) or at the close that breaks its line, never earlier.
"""
from __future__ import annotations

import numpy as np

from .. import liquidity
from .series import DAY, HOUR, Series, ev, first, hold, roll, rule, shift, side, was

# ---------------------------------------------------------------- S structure


@rule("S02")
def _(s):
    got, last = [], {}
    for w in s.swings():
        p = last.get(w["kind"])
        if p is not None and (w["kind"] == "L") == (w["price"] > p):
            got.append((w["known"], 1 if w["kind"] == "L" else -1))  # a higher low speaks up, a lower high speaks down
        last[w["kind"]] = w["price"]
    return s.mark(got)


rule("S03", "state")(lambda s: s.trend.astype(np.int8))


@rule("S04")
def _(s): return s.mark((t, d) for t, d, *_ in s.breaks() if t and s.trend[t - 1] == d)


@rule("S05")
def _(s): return s.mark((t, d) for t, d, *_ in s.breaks() if t and s.trend[t - 1] == -d)


@rule("S06")
def _(s): return s.mark((t, d) for t, d, *_ in s.breaks(20))


def ranges(s):
    """(known, top, bottom) while the last two highs and the last two lows each lie within 0.5 ATR and the box is 3 ATR high."""
    for t, p in s.pivots:
        q = p[-4:]
        if len(q) == 4:
            hi, lo = [x[2] for x in q if x[1] == "H"], [x[2] for x in q if x[1] == "L"]
            a = s.a[t]
            if abs(hi[0] - hi[1]) <= .5 * a and abs(lo[0] - lo[1]) <= .5 * a and max(hi) - min(lo) >= 3 * a:
                yield t, max(hi), min(lo)


@rule("S08", "note")
def _(s):
    out = np.zeros(s.n, np.int8)
    for t, top, bottom in s.get("ranges", lambda: list(ranges(s))):
        k = first((s.c[t:] > top) | (s.c[t:] < bottom))
        out[t:s.n if k is None else t + k] = 1
    return out


def fakeouts(s, breaks, wait=5):
    for t, d, level, *_ in breaks:
        k = first(d * s.c[t + 1:t + 1 + wait] < d * level)
        if k is not None:
            yield t + 1 + k, -d


@rule("S09")
def _(s): return s.mark(fakeouts(s, s.breaks()))


def retests(s, breaks, wait=20):
    for t, d, level, *_ in breaks:
        near = False
        for j in range(t + 1, min(t + 1 + wait, s.n)):
            if d * s.c[j] < d * level:
                break
            near = near or d * (s.l if d == 1 else s.h)[j] <= d * level + .25 * s.a[t]
            if near and d * s.body[j] > 0:
                yield j, d
                break


@rule("S10")
def _(s): return s.mark(retests(s, s.breaks()))


def three(s):
    """1-2-3 reversal: an extreme, a bounce, a shallower return, then a close beyond the bounce."""
    for t, p in s.pivots:
        if len(p) >= 5:
            z, _, one, two, thr = p[-5:]
            d = 1 if one[1] == "L" else -1
            if d * one[2] < d * z[2] and d * thr[2] > d * one[2]:
                j = s.beyond(t, d, two[2], cancel=one[2])
                if j:
                    yield j, d


@rule("S11")
def _(s): return s.mark(three(s))


@rule("S12", "state")
def _(s):
    up = s.from_higher(4, lambda u: u.trend)
    return ev((up == 1) & (s.trend == 1), (up == -1) & (s.trend == -1))


@rule("S13")
def _(s): return s.mark((t, d) for t, d, *_ in s.breaks(2))


@rule("S14")
def _(s):
    def got():
        for t, p in s.pivots:
            if len(p) >= 3:
                x, y, z = p[-3:]
                d = 1 if x[1] == "L" else -1
                back = (y[2] - z[2]) / (y[2] - x[2]) if y[2] != x[2] else 9
                j = s.beyond(t, d, y[2], cancel=z[2]) if 1 / 3 <= back <= 2 / 3 else None
                if j:
                    yield j, d
    return s.mark(got())


@rule("S16")
def _(s):
    out, avg = np.zeros(s.n, np.int8), s.ema(20)
    for d, hi, side_ in ((1, s.h.tolist(), s.c > avg), (-1, (-s.l).tolist(), s.c < avg)):
        count, pull = 0, False
        for i in range(21, s.n):
            if not side_[i]:
                count, pull = 0, False
            elif hi[i] < hi[i - 1]:
                pull = True
            elif hi[i] > hi[i - 1] and pull:
                count, pull = count + 1, False
                if count == 2:
                    out[i], count = d, 0
    return out


@rule("S17", needs="volume")
def _(s): return s.mark((t, d) for t, d, *_ in s.breaks(20) if s.rvol[t] >= 1.5)


@rule("S18", "note")
def _(s): return (np.abs(s.c - s.sma(50)) >= 6 * s.a).astype(np.int8)


# ---------------------------------------------------------------- L liquidity

def swept(s, names):
    return ((x["at"], x["dir"]) for x in s.levels if x["state"] == "swept" and x["name"] in names)


@rule("L03")
def _(s): return s.mark(swept(s, liquidity.STRONG))


@rule("L04")
def _(s):
    return s.mark((x["at"], x["dir"]) for x in s.levels if x["state"] == "swept" and x["name"] in ("BSL", "SSL") and x["at"] == x["crossed"]
                  and x["at"] - x["from"] >= 20 and abs(x["extreme"] - x["price"]) >= .25 * s.a[x["at"]])


SESSIONS = ((0, 8), (8, 13), (13, 21))  # Asia, London, New York in UTC (winter), as in L05


def session_levels(s, which=SESSIONS):
    hour, day = s.ts % DAY // HOUR, s.day
    for a, b in which:
        inside = (hour >= a) & (hour < b)
        start = np.flatnonzero(inside & ~was(inside))
        for i in start:
            j = i + int((b - a) * HOUR // s.step)
            if j < s.n and day[j - 1] == day[i]:
                stop = min(s.n, i + int(DAY // s.step) * 2)
                yield {"kind": "H", "price": s.h[i:j].max(), "known": j - 1, "until": stop}
                yield {"kind": "L", "price": s.l[i:j].min(), "known": j - 1, "until": stop}


@rule("L05", needs="hourly")
def _(s):
    got = (liquidity.fate(s.h, s.l, s.c, x) for x in session_levels(s))
    return s.mark((f["at"], f["dir"]) for f in got if f["state"] == "swept")


@rule("L06", needs="intraday")
def _(s): return s.mark(swept(s, ("PDH", "PDL", "PWH", "PWL")))


@rule("L09", needs="hourly")
def _(s):
    hour = s.ts % DAY // HOUR
    asia = (liquidity.fate(s.h, s.l, s.c, x) for x in session_levels(s, SESSIONS[:1]))
    got = [(f["at"], f["dir"]) for f in asia if f["state"] == "swept"] + list(swept(s, ("PDH", "PDL")))
    return s.mark((i, d) for i, d in got if hour[i] in (8, 9, 13, 14))


@rule("L10")
def _(s):
    out = np.zeros(s.n, np.int8)
    for d, x in ((1, s.l), (-1, -s.h)):
        old = shift(roll(x, 20, "min"))
        recent = shift(roll(x, 3, "min"))
        with np.errstate(invalid="ignore"):
            out[(x < old) & (d * s.c > old) & (recent > old)] = d  # the old extreme is at least 4 candles old
    return out


def springs(s):
    for t, top, bottom in s.get("ranges", lambda: list(ranges(s))):
        for d, edge, x in ((1, bottom, s.l), (-1, top, s.h)):
            k = first(d * x[t + 1:t + 61] < d * edge)
            if k is not None:
                j = first(d * s.c[t + 1 + k:t + 4 + k] > d * edge)
                if j is not None and (d * s.c[t + 1:t + 1 + k] > d * edge).all():
                    yield t + 1 + k + j, d


@rule("L12")
def _(s): return s.mark(springs(s))


# ---------------------------------------------------------------- Z zones

rule("Z01")(lambda s: s.fast.astype(np.int8))


@rule("Z02")
def _(s): return s.mark((g["i"], g["dir"]) for g in s.gaps)


@rule("Z03")
def _(s): return s.mark(s.touch([(g["i"], g["dir"], g["top"], g["bottom"]) for g in s.gaps]))


@rule("Z04")
def _(s):
    zones = []
    for g in s.gaps:
        d, far = g["dir"], g["bottom"] if g["dir"] == 1 else g["top"]
        k = first(d * s.c[g["i"] + 1:g["i"] + 201] < d * far)
        if k is not None:
            zones.append((g["i"] + 1 + k, -d, g["top"], g["bottom"]))
    return s.mark(s.touch(zones, 100))


@rule("Z05")
def _(s):
    got = []
    for k, g in enumerate(s.gaps):
        for q in reversed(s.gaps[max(0, k - 12):k]):
            if q["dir"] == -g["dir"] and 0 < g["i"] - q["i"] <= 20 and min(g["top"], q["top"]) > max(g["bottom"], q["bottom"]):
                got.append((g["i"], g["dir"]))
                break
    return s.mark(got)


def order_blocks(s):
    """(known, side, top, bottom, first candle): the last opposite candles before a fast candle that breaks a swing."""
    for t, d, level, origin in s.breaks():
        if s.fast[t] != d:
            continue
        i = t
        while i > max(t - 10, 0) and d * s.body[i] >= 0:
            i -= 1
        j = i
        while j > i - 2 and j > 0 and d * s.body[j - 1] < 0:
            j -= 1
        if d * s.body[i] < 0:
            yield t, d, s.h[j:i + 1].max(), s.l[j:i + 1].min(), j


@rule("Z06")
def _(s): return s.mark(s.touch([z[:4] for z in order_blocks(s)], 100))


def breakers(s):
    """After a swept extreme a fast close breaks the swing between: the candles that ran into the extreme become the zone."""
    done = {}
    for x in s.levels:
        if x["state"] == "swept":
            done.setdefault(x["dir"], []).append(x["at"])
    for t, d, level, origin in s.breaks():
        if s.fast[t] == d and any(t - 20 <= at < t and at > origin for at in done.get(d, ())):
            tip = origin + 1 + int((d * (s.l if d == 1 else s.h)[origin + 1:t + 1]).argmin())
            red = [i for i in range(origin, tip + 1) if d * s.body[i] < 0]
            if red:
                yield t, d, s.h[red].max(), s.l[red].min()


@rule("Z07")
def _(s): return s.mark(s.touch(breakers(s), 100))


@rule("Z08")
def _(s):
    zones, sweeps = [], {(x["at"], x["dir"]) for x in s.levels if x["state"] == "swept"}
    for t, d, level, origin in s.breaks():
        if t and s.trend[t - 1] == -d and not any((i, d) in sweeps for i in range(t - 20, t)):
            tip = max(0, t - 20) + int((d * (s.l if d == 1 else s.h)[max(0, t - 20):t]).argmin())
            same = [i for i in range(max(0, tip - 5), tip + 1) if d * s.body[i] < 0]
            if same:
                zones.append((t, d, s.h[same[-1]], s.l[same[-1]]))
    return s.mark(s.touch(zones, 100))


@rule("Z09")
def _(s):
    return s.mark((x["at"], x["dir"]) for x in s.levels if x["state"] == "swept" and x["at"] == x["crossed"]
                  and (s.lw if x["dir"] == 1 else s.uw)[x["at"]] >= .5 * s.rng[x["at"]])


@rule("Z10")
def _(s):
    zones, calm = [], s.size < s.usual
    for i in np.flatnonzero(s.fast):
        j = i
        while j > max(0, i - 5) and calm[j - 1]:
            j -= 1
        if j < i:
            d, base = int(s.fast[i]), slice(j, i)
            tops, lows = np.maximum(s.o, s.c)[base], np.minimum(s.o, s.c)[base]
            zones.append((i, d, tops.max() if d == 1 else s.h[base].max(), s.l[base].min() if d == 1 else lows.min()))
    return s.mark(s.touch(zones, 100))


def legs(s):
    """(known, side, start price, end price) of the leg behind every structure break: from the extreme before it to its own extreme."""
    for t, d, level, origin in s.breaks():
        x = s.l if d == 1 else s.h
        i = origin + int((d * x[origin:t + 1]).argmin())
        yield t, d, x[i], (s.h if d == 1 else s.l)[i:t + 1].max() if d == 1 else s.l[i:t + 1].min()


@rule("Z11", "state")
def _(s):
    mid = np.full(s.n, np.nan)
    for t, d, a, b in legs(s):
        mid[t:] = (a + b) / 2
    return side(-s.c, -mid)


def pullbacks(s, lo, hi, dead, wait=60):
    """First dip of a structure leg into its lo-hi retracement that does not close past `dead`."""
    for t, d, a, b in legs(s):
        size = b - a
        k = first(d * (s.l if d == 1 else s.h)[t + 1:t + 1 + wait] <= d * (b - lo * size))
        if k is not None and d * s.c[t + 1 + k] > d * (b - dead * size) and d * (s.l if d == 1 else s.h)[t + 1 + k] >= d * (b - hi * size):
            yield t + 1 + k, d


@rule("Z12")
def _(s): return s.mark(pullbacks(s, .62, .79, 1.0))


@rule("Z13")
def _(s):
    got = []
    for x in s.levels:
        if x["state"] == "swept":
            t, d = x["at"], x["dir"]
            i = x["crossed"]
            while i > 0 and d * s.body[i] >= 0 and i > x["crossed"] - 3:
                i -= 1
            while i > 0 and d * s.body[i - 1] < 0:
                i -= 1
            j = s.beyond(t, d, s.o[i], 10, cancel=x["extreme"])
            if j:
                got.append((j, d))
    return s.mark(got)


@rule("Z14")
def _(s):
    out = np.zeros(s.n, np.int8)
    for d in (1, -1):
        with_, hi, lo = d * s.body > 0, (s.h if d == 1 else -s.l), (s.l if d == 1 else -s.h)
        run, i = 0, 0
        while i < s.n - 3:
            if with_[i]:
                run, i = run + 1, i + 1
                continue
            k = 1 if with_[i + 1] else 2 if with_[i + 2] else 0
            if run >= 3 and k:
                peak = hi[i - run:i + k].max()
                new = first(hi[i + k:i + k + 10] > peak)
                if new is not None:
                    t, zone = i + k + new, (hi[i:i + k].max(), lo[i:i + k].min())
                    j = first(lo[t + 1:t + 101] <= zone[0])
                    if j is not None and d * s.c[t + 1 + j] > zone[1]:
                        out[t + 1 + j] = d
            run, i = 0, i + max(k, 1)
    return out


@rule("Z16")
def _(s):
    before = shift(s.c)
    with np.errstate(invalid="ignore"):
        return ev((s.o - before >= .1 * s.a) & (s.l <= shift(s.h)), (before - s.o >= .1 * s.a) & (s.h >= shift(s.l)))


@rule("Z19")
def _(s):
    zones = [(g["i"], g["dir"], (g["top"] + g["bottom"]) / 2 if g["dir"] == 1 else g["top"], g["bottom"] if g["dir"] == 1 else (g["top"] + g["bottom"]) / 2) for g in s.gaps]
    return s.mark(s.touch(zones))


@rule("Z20")
def _(s):
    bare = s.big & ev(s.lw <= .02 * s.rng, False).astype(bool) & (s.body > 0), s.big & (s.uw <= .02 * s.rng) & (s.body < 0)
    zones = [(int(i), d, s.o[i] + (0 if d == 1 else .5 * s.a[i]), s.o[i] - (.5 * s.a[i] if d == 1 else 0)) for d, m in zip((1, -1), bare) for i in np.flatnonzero(m & np.isfinite(s.a))]
    return s.mark(s.touch(zones))


# ---------------------------------------------------------------- V levels

@rule("V01")
def _(s):
    """Two swings within 0.5 ATR make a zone; price enters it and closes back out the side it came from."""
    zones, seen = [], {"H": [], "L": []}
    for w in s.swings():
        old = seen[w["kind"]]
        if any(abs(p - w["price"]) <= .5 * s.a[w["known"]] for p in old[-6:]):
            d, x = (1, w["price"]) if w["kind"] == "L" else (-1, w["price"])
            zones.append((w["known"], d, x + .25 * s.a[w["known"]], x - .25 * s.a[w["known"]]))
        old.append(w["price"])
    return s.mark((i, d) for i, d in s.touch(zones, 100) if d * s.body[i] > 0)


@rule("V02")
def _(s):
    pools = [x for x in s.levels if x["name"] in ("EQH", "EQL") and x["state"] == "broken"]
    return s.mark(retests(s, [(x["at"], -x["dir"], x["price"]) for x in pools]))


@rule("V03")
def _(s):
    return s.mark((t + 2, d) for t, d, level, *_ in s.breaks() if t + 2 < s.n and (d * s.c[t + 1:t + 3] > d * level).all())


@rule("V06", needs="intraday")
def _(s):
    got, week = [], (s.day + 3) // 7
    monday = (s.day + 3) % 7 == 0
    for w in np.unique(week):
        i = np.flatnonzero(monday & (week == w))
        if len(i) == DAY // s.step:
            until = int(np.searchsorted(week, w + 1))
            for kind, price in (("H", s.h[i].max()), ("L", s.l[i].min())):
                f = liquidity.fate(s.h, s.l, s.c, {"kind": kind, "price": price, "known": int(i[-1]), "until": until})
                if f["state"] == "swept":
                    got.append((f["at"], f["dir"]))
    return s.mark(got)


@rule("V07")
def _(s): return s.mark(pullbacks(s, .618, .786, .786))


@rule("V09", needs="hourly volume")
def _(s):
    """Yesterday's point of control: the first touch today that closes back on the side the day opened."""
    got, poc = [], value_areas(s)
    for d0, (i, j) in day_slices(s).items():
        if d0 - 1 in poc:
            p = poc[d0 - 1][0]
            d = 1 if s.o[i] > p else -1
            k = first(d * (s.l if d == 1 else s.h)[i:j] <= d * p)
            if k is not None and d * s.c[i + k] > d * p:
                got.append((i + k, d))
    return s.mark(got)


def day_slices(s):
    def make():
        cut = np.flatnonzero(np.r_[True, s.day[1:] != s.day[:-1]])
        return {int(s.day[i]): (int(i), int(j)) for i, j in zip(cut, np.r_[cut[1:], s.n])}
    return s.get("days", make)


def value_areas(s):
    """{day: (point of control, value area low, high)}: each candle's volume spread evenly over its range in 50 steps, 70 % around the peak."""
    def make():
        out = {}
        for d, (i, j) in day_slices(s).items():
            if j - i != DAY // s.step:
                continue
            lo, hi = s.l[i:j].min(), s.h[i:j].max()
            edge = np.linspace(lo, hi, 51)
            part = np.clip(np.minimum(s.h[i:j, None], edge[1:]) - np.maximum(s.l[i:j, None], edge[:-1]), 0, None)
            prof = (part / np.maximum(part.sum(1, keepdims=True), 1e-12) * s.v[i:j, None]).sum(0)
            a = b = int(prof.argmax())
            need = .7 * prof.sum()
            while prof[a:b + 1].sum() < need:
                up, dn = prof[b + 1] if b < 49 else -1, prof[a - 1] if a else -1
                a, b = (a, b + 1) if up >= dn else (a - 1, b)
            out[d] = ((edge[prof.argmax()] + edge[prof.argmax() + 1]) / 2, edge[a], edge[b + 1])
        return out
    return s.get("va", make)


@rule("V10", "note", needs="hourly")
def _(s): return np.isin(s.ts % DAY // HOUR, (7, 8, 9, 12, 13, 14, 15, 16)).astype(np.int8)


@rule("V11", "state")
def _(s):
    def opened(key):
        start = np.r_[True, key[1:] != key[:-1]]
        at = np.maximum.accumulate(np.where(start, np.arange(s.n), 0))
        return np.where(at > 0, s.o[at], np.nan)  # the first period may have begun before the chart
    week, month = opened((s.day + 3) // 7), opened(s.ts.astype("datetime64[ms]").astype("datetime64[M]").astype(int))
    with np.errstate(invalid="ignore"):
        return ev((s.c > week) & (s.c > month), (s.c < week) & (s.c < month))


@rule("V12")
def _(s):
    n = int(365 * DAY // s.step)
    top, low = shift(roll(s.c, n, "max")), shift(roll(s.c, n, "min"))
    with np.errstate(invalid="ignore"):
        up, dn = s.c > top, s.c < low
    return ev(up & ~was(up), dn & ~was(dn))


# ---------------------------------------------------------------- G pivots and Gann

def pivot(s):
    h, l, c, o = s.prior_day()
    return (h + l + c) / 3, h, l, c, h - l


def fade(s, low, high):
    """A wick past a level that closes back inside, once per crossing."""
    with np.errstate(invalid="ignore"):
        return ev((s.l <= low) & (s.c > low) & (shift(s.c) > low), (s.h >= high) & (s.c < high) & (shift(s.c) < high))


@rule("G01")
def _(s):
    p, h, l, c, r = pivot(s)
    return fade(s, 2 * p - h, 2 * p - l)


@rule("G02")
def _(s):
    p, h, l, c, r = pivot(s)
    return fade(s, c - r * 1.1 / 4, c + r * 1.1 / 4)


@rule("G03")
def _(s):
    p, h, l, c, r = pivot(s)
    top, low, before = c + r * 1.1 / 2, c - r * 1.1 / 2, shift(s.c)
    with np.errstate(invalid="ignore"):
        return ev((s.c > top) & (before <= top), (s.c < low) & (before >= low))


@rule("G04", "state")
def _(s):
    p, h, l, c, r = pivot(s)
    return side(s.c, (h + l + 2 * c) / 4)


@rule("G05")
def _(s):
    p, h, l, c, r = pivot(s)
    return fade(s, p - .618 * r, p + .618 * r)


@rule("G06", "state")
def _(s):
    p, h, l, c, r = pivot(s)
    mid = (h + l) / 2
    top, low = np.maximum(mid, 2 * p - mid), np.minimum(mid, 2 * p - mid)
    with np.errstate(invalid="ignore"):
        return ev(s.c > top, s.c < low)


# ---------------------------------------------------------------- C candles (f, r: prices fell or rose into the pattern)

def after(mask, k): return was(mask, k)


def shape(s):
    """Lower wick twice the body, body in the top third, no upper wick (hammer), and its mirror."""
    ham = (s.lw >= 2 * s.size) & (s.uw <= .1 * s.rng) & (s.lw >= s.rng / 3)
    inv = (s.uw >= 2 * s.size) & (s.lw <= .1 * s.rng) & (s.uw >= s.rng / 3)
    return ham, inv


@rule("C01")
def _(s): return ev(shape(s)[0] & s.fell, False)


@rule("C02")
def _(s): return ev(shape(s)[1] & s.fell, False)


@rule("C03")
def _(s): return ev(False, shape(s)[1] & s.rose)


@rule("C04")
def _(s): return ev(False, after(shape(s)[0] & s.rose, 1) & (s.c < np.minimum(shift(s.o), shift(s.c))))


def engulf(s):
    up, dn, po = s.body > 0, s.body < 0, shift(s.o)
    larger = s.size > shift(s.size)
    with np.errstate(invalid="ignore"):
        return ev(was(s.fell) & was(dn) & up & (s.c > po) & larger, was(s.rose) & was(up) & dn & (s.c < po) & larger)


rule("C05")(engulf)


def harami(s):
    hi, lo = np.maximum(s.o, s.c), np.minimum(s.o, s.c)
    with np.errstate(invalid="ignore"):
        inside = was(s.big) & (hi <= shift(hi)) & (lo >= shift(lo)) & (s.size <= .5 * shift(s.size))
    return ev(inside & was(s.fell) & was(s.body < 0), inside & was(s.rose) & was(s.body > 0))


rule("C06")(harami)
rule("C07", "note")(lambda s: (s.size <= .1 * s.rng).astype(np.int8))


@rule("C08", "note")
def _(s): return ((s.size > .1 * s.rng) & (s.size <= s.rng / 3) & (s.uw > s.size) & (s.lw > s.size)).astype(np.int8)


@rule("C09")
def _(s): return np.where((s.size >= .95 * s.rng) & s.big, np.sign(s.body), 0).astype(np.int8)


@rule("C10")
def _(s):
    with np.errstate(invalid="ignore"):
        return ev((s.lw >= .66 * s.rng) & (s.l < s.ll(5)), (s.uw >= .66 * s.rng) & (s.h > s.hh(5)))


def star(s):
    mid = shift((s.o + s.c) / 2, 2)
    with np.errstate(invalid="ignore"):
        return ev(was(s.fell, 2) & was(s.big & (s.body < 0), 2) & was(s.small) & (s.body > 0) & (s.c > mid),
                  was(s.rose, 2) & was(s.big & (s.body > 0), 2) & was(s.small) & (s.body < 0) & (s.c < mid))


rule("C11")(lambda s: np.maximum(star(s), 0))
rule("C12")(lambda s: np.minimum(star(s), 0))


@rule("C13")
def _(s):
    mid, po = shift((s.o + s.c) / 2), shift(s.o)
    with np.errstate(invalid="ignore"):
        return ev(was(s.fell) & was(s.big & (s.body < 0)) & (s.body > 0) & (s.c > mid) & (s.c < po),
                  was(s.rose) & was(s.big & (s.body > 0)) & (s.body < 0) & (s.c < mid) & (s.c > po))


@rule("C14")
def _(s):
    wide = s.size > s.usual
    up, dn = wide & (s.body > 0) & (s.uw <= .2 * s.rng), wide & (s.body < 0) & (s.lw <= .2 * s.rng)
    return ev(up & was(up) & was(up, 2) & ~was(s.rose, 3), dn & was(dn) & was(dn, 2) & ~was(s.fell, 3))


@rule("C15")
def _(s):
    h = harami(s)
    with np.errstate(invalid="ignore"):
        return ev(was(h == 1) & (s.c > shift(s.h, 2)), was(h == -1) & (s.c < shift(s.l, 2)))


@rule("C16")
def _(s):
    e = engulf(s)
    return ev(was(e == 1) & (s.c > shift(s.c)), was(e == -1) & (s.c < shift(s.c)))


@rule("C17")
def _(s):
    with np.errstate(invalid="ignore"):
        return ev(was(s.fell) & (np.abs(s.l - shift(s.l)) <= .05 * s.a) & (s.body > 0), was(s.rose) & (np.abs(s.h - shift(s.h)) <= .05 * s.a) & (s.body < 0))


def inside(s):
    with np.errstate(invalid="ignore"):
        return (s.h < shift(s.h)) & (s.l > shift(s.l))


@rule("C18")
def _(s): return ev(was(inside(s)) & (s.c > shift(s.h, 2)), was(inside(s)) & (s.c < shift(s.l, 2)))


def place(s): return (s.c - s.l) / s.rng


@rule("C19")
def _(s):
    out = (s.h > shift(s.h)) & (s.l < shift(s.l))
    return ev(out & (place(s) >= .75), out & (place(s) <= .25))


@rule("C20")
def _(s):
    out = np.zeros(s.n, np.int8)
    for d in (1, -1):
        long = s.big & (d * s.body > 0)
        for k in range(2, 6):
            calm = roll(s.small.astype(float), k, "min") == 1
            held = (shift(roll(s.h, k, "max")) <= shift(s.h, k + 1)) & (shift(roll(s.l, k, "min")) >= shift(s.l, k + 1))
            out[long & was(calm) & held & was(long, k + 1) & (d * s.c > d * shift(s.c, k + 1))] = d
    return out


@rule("C21")
def _(s):
    wide = (s.rng >= roll(s.rng, 7, "max")) & (s.rng >= 1.5 * s.a)
    return ev(wide & (place(s) >= .75), wide & (place(s) <= .25))


@rule("C22")
def _(s):
    doji = s.size <= .1 * s.rng
    return ev(doji & (s.uw <= .1 * s.rng) & s.fell, doji & (s.lw <= .1 * s.rng) & s.rose)


@rule("C23")
def _(s):
    return ev(s.big & (s.body > 0) & (s.lw <= .02 * s.rng) & (s.size >= .7 * s.rng) & was(s.fell), s.big & (s.body < 0) & (s.uw <= .02 * s.rng) & (s.size >= .7 * s.rng) & was(s.rose))


@rule("C24")
def _(s):
    d = s.size <= .1 * s.rng
    t = d & was(d) & was(d, 2)
    return ev(t & was(s.fell, 2), t & was(s.rose, 2))


@rule("C25", "note")
def _(s): return ((s.size <= .25 * s.rng) & (s.uw >= 2 * s.size) & (s.lw >= 2 * s.size) & (s.rng >= s.a)).astype(np.int8)


@rule("C27")
def _(s):
    m = np.where((s.size >= .9 * s.rng) & s.big, np.sign(s.body), 0)
    return ev((m == 1) & was(m == -1), (m == -1) & was(m == 1))


@rule("C30")
def _(s):
    first_, near = was(s.big & (s.body < 0) & s.fell), shift(s.c) + .5 * shift(s.size)
    return ev(False, first_ & (s.body > 0) & (s.c <= near))


@rule("C31")
def _(s):
    same = np.abs(s.c - shift(s.c)) <= .05 * s.a
    return ev(same & was(s.fell) & (s.body < 0) & was(s.body < 0), same & was(s.rose) & (s.body > 0) & was(s.body > 0))


@rule("C32")
def _(s):
    p = place(s)
    return ev(was(s.fell) & was(s.big & (p <= .25)) & s.big & (p >= .75), was(s.rose) & was(s.big & (p >= .75)) & s.big & (p <= .25))


@rule("C33")
def _(s):
    lo, hi = shift(s.l), shift(s.h)
    return ev(was(s.fell, 2) & (lo < shift(s.l, 2)) & (lo < s.l) & (s.c > hi), was(s.rose, 2) & (hi > shift(s.h, 2)) & (hi > s.h) & (s.c < lo))


@rule("C34")
def _(s):
    """Hikkake: an inside candle breaks one way and within 3 candles price closes beyond its other side."""
    got = []
    for i in np.flatnonzero(inside(s)):
        if i + 1 < s.n:
            d = 1 if s.l[i + 1] < s.l[i] and s.h[i + 1] < s.h[i] else -1 if s.h[i + 1] > s.h[i] and s.l[i + 1] > s.l[i] else 0
            if d:
                j = s.beyond(i + 1, d, s.h[i] if d == 1 else s.l[i], 3)
                if j:
                    got.append((j, d))
    return s.mark(got)


@rule("C35")
def _(s):
    wide = s.rng >= 2 * shift(s.a)
    with np.errstate(invalid="ignore"):
        return ev(wide & was(s.fell) & (s.l < s.ll(20)) & (place(s) >= .5), wide & was(s.rose) & (s.h > s.hh(20)) & (place(s) <= .5))


@rule("C36")
def _(s):
    """The Strat 2-1-2: a directional candle, an inside one, then a break the same way."""
    up, dn = (s.h > shift(s.h)) & (s.l >= shift(s.l)), (s.l < shift(s.l)) & (s.h <= shift(s.h))
    i = inside(s)
    return ev(up & was(i) & was(up, 2), dn & was(i) & was(dn, 2))


@rule("C37")
def _(s):
    with np.errstate(invalid="ignore"):
        return ev(s.fell & (s.l < s.ll(10)) & (s.c > shift(s.h)), s.rose & (s.h > s.hh(10)) & (s.c < shift(s.l)))


# ---------------------------------------------------------------- P chart patterns

def line(p, q): return (q[0], q[2], (q[2] - p[2]) / (q[0] - p[0]))


def heads(s):
    """(known, side, neckline, right shoulder) of head and shoulders, tops (-1) and bottoms (+1)."""
    for t, p in s.pivots:
        if len(p) >= 6:
            z, a, n1, b, n2, c = p[-6:]
            d = -1 if a[1] == "H" else 1
            head = d * (min(d * n1[2], d * n2[2]) if d == -1 else 0)
            tall = abs(b[2] - (n1[2] + n2[2]) / 2)
            if d * b[2] < d * a[2] and d * b[2] < d * c[2] and abs(a[2] - c[2]) <= .25 * tall and d * z[2] > d * max(n1[2], n2[2], key=lambda x: -d * x) and tall >= 2 * s.a[t]:
                yield t, d, line(n1, n2), c[2]


def head(s, side_):
    return s.mark((j, d) for t, d, neck, right in s.get("heads", lambda: list(heads(s))) if d == side_ for j in [s.beyond(t, d, neck, cancel=right)] if j)


rule("P01")(lambda s: head(s, -1))
rule("P02")(lambda s: head(s, 1))


def tops(s, n):
    for t, p in s.pivots:
        if len(p) >= 2 * n:
            q = p[-(2 * n - 1):]
            d, ends, mids = -1 if q[0][1] == "H" else 1, q[::2], q[1::2]
            level = max(d * m[2] for m in mids) * d
            if (max(e[2] for e in ends) - min(e[2] for e in ends) <= .5 * s.a[t] and all(b[0] - a[0] >= 10 for a, b in zip(ends, ends[1:]))
                    and min(abs(m[2] - ends[0][2]) for m in mids) >= 2 * s.a[t] and d * p[-2 * n][2] > d * ends[0][2]):
                j = s.beyond(t, d, level, cancel=min(d * e[2] for e in ends) * d)
                if j:
                    yield j, d


rule("P03")(lambda s: s.mark(tops(s, 2)))
rule("P04")(lambda s: s.mark(tops(s, 3)))


def boxes(s):
    """(known, upper line, lower line, move of the highs and of the lows in ATR, height in ATR) of the last two highs and lows."""
    for t, p in s.pivots:
        q = p[-4:]
        if len(q) == 4:
            hi, lo = [x for x in q if x[1] == "H"], [x for x in q if x[1] == "L"]
            a = s.a[t]
            if a > 0:
                yield t, line(*hi), line(*lo), (hi[1][2] - hi[0][2]) / a, (lo[1][2] - lo[0][2]) / a, (max(x[2] for x in hi) - min(x[2] for x in lo)) / a


def out_of(s, want):
    got = []
    for t, up, dn, dh, dl, tall in s.get("boxes", lambda: list(boxes(s))):
        w = want(dh, dl, tall)
        if w:
            hits = [(j, d) for d, ln in ((1, up), (-1, dn)) for j in [s.beyond(t, d, ln)] if j]
            if hits and (w == 2 or min(hits)[1] == w):
                got.append(min(hits))
    return s.mark(got)


rule("P05")(lambda s: out_of(s, lambda dh, dl, tall: 2 if tall >= 2 and ((abs(dh) <= .5 and dl > .5) or (abs(dl) <= .5 and dh < -.5) or (dh < -.5 and dl > .5)) else 0))
rule("P06")(lambda s: out_of(s, lambda dh, dl, tall: -1 if dl > dh > .5 else 1 if dh < dl < -.5 else 0))
rule("P09")(lambda s: out_of(s, lambda dh, dl, tall: 2 if abs(dh) <= .5 and abs(dl) <= .5 and tall >= 3 else 0))


@rule("P12", "note")
def _(s): return s.mark((t, 1) for t, _u, _d, dh, dl, tall in s.get("boxes", lambda: list(boxes(s))) if dh > .5 and dl < -.5)


rule("P24")(lambda s: out_of(s, lambda dh, dl, tall: -1 if dh > .5 and dl > .5 and abs(dh - dl) <= .5 else 1 if dh < -.5 and dl < -.5 and abs(dh - dl) <= .5 else 0))


def flags(s, tight=False):
    """Pole: 4 ATR within 10 candles. Then 5 to 20 calm candles giving back less than half, and a close beyond them."""
    out = np.zeros(s.n, np.int8)
    for d in (1, -1):
        hi, lo, c = (s.h, s.l, s.c) if d == 1 else (-s.l, -s.h, -s.c)
        pole = hi - roll(lo, 10, "min")
        for k in range(5, 21):
            top, low = shift(roll(hi, k, "max")), shift(roll(lo, k, "min"))
            tip, size = shift(hi, k + 1), shift(pole, k + 1)
            with np.errstate(invalid="ignore"):
                ok = (size >= 4 * shift(s.a, k + 1)) & (top <= tip) & (low >= tip - .5 * size) & (c > top) & (shift(c) <= top)
                if tight:  # a pennant: its second half is narrower than its first
                    half = k // 2
                    late = shift(roll(hi, half, "max")) - shift(roll(lo, half, "min"))
                    ok &= late <= .6 * (top - low)
            out[ok] = d
    return out


rule("P07")(lambda s: s.get("flags", lambda: flags(s)))
rule("P08")(lambda s: flags(s, True))


@rule("P10")
def _(s):
    got = []
    for t, p in s.pivots:
        if len(p) >= 5 and p[-1][1] == "L":
            a, cup, b, handle = p[-4], p[-3], p[-2], p[-1]
            deep = a[2] - cup[2]
            if (b[0] - a[0] >= 30 and abs(a[2] - b[2]) <= .05 * a[2] and deep >= 3 * s.a[t] and handle[2] >= cup[2] + .5 * deep
                    and .3 <= (cup[0] - a[0]) / (b[0] - a[0]) <= .7):
                j = s.beyond(t, 1, max(a[2], b[2]), cancel=handle[2])
                if j:
                    got.append((j, 1))
    return s.mark(got)


@rule("P14", needs="daily")
def _(s):
    out = np.zeros(s.n, np.int8)
    for k in range(15, 36, 5):
        top, low, tip = shift(roll(s.h, k, "max")), shift(roll(s.l, k, "min")), shift(s.h, k + 1)
        base = shift(roll(s.l, 56, "min"), k + 1)
        with np.errstate(invalid="ignore"):
            out[(tip >= 1.9 * base) & (top <= tip) & (low >= .75 * tip) & (s.c > top) & (shift(s.c) <= top)] = 1
    return out


@rule("P16", needs="daily")
def _(s):
    """A 30 % fall in 10 days, a bounce of 10 to 50 % of it, then a close under the bounce's low."""
    got = []
    for t, p in s.pivots:
        if len(p) >= 3 and p[-1][1] == "H":
            a, b, c = p[-3:]
            if b[0] - a[0] <= 15 and b[2] <= .7 * a[2] and .1 <= (c[2] - b[2]) / (a[2] - b[2]) <= .5:
                j = s.beyond(t, -1, b[2], cancel=c[2])
                if j:
                    got.append((j, -1))
    return s.mark(got)


@rule("P17")
def _(s):
    """V turn: 5 ATR one way in 10 candles, then half of it back within 5."""
    out = np.zeros(s.n, np.int8)
    for d in (1, -1):
        x, y, c = (s.l, s.h, s.c) if d == 1 else (-s.h, -s.l, -s.c)
        tip = roll(x, 5, "min")
        top = shift(roll(y, 10, "max"), 5)
        with np.errstate(invalid="ignore"):
            ok = (top - tip >= 5 * shift(s.a, 5)) & (c >= tip + .5 * (top - tip)) & (tip < shift(roll(x, 20, "min"), 5))
        out[ok & ~was(ok)] = d
    return out


@rule("P19")
def _(s):
    """Wolfe wave: 1-3 and 2-4 converge, and point 5 pokes past the 1-3 line."""
    got = []
    for t, p in s.pivots:
        if len(p) >= 5:
            a, b, c, e, f = p[-5:]
            d = 1 if a[1] == "L" else -1
            if d * c[2] < d * a[2] and d * a[2] < d * e[2] < d * b[2]:
                i, v, m = line(a, c)
                past = d * (v + m * (f[0] - i) - f[2])
                if 0 <= past <= 1.5 * s.a[t]:
                    got.append((t, d))
    return s.mark(got)


@rule("P22")
def _(s):
    got = []
    for t, p in s.pivots:
        if len(p) >= 5:
            q = p[-5:]
            d = 1 if q[0][1] == "L" else -1
            if d * q[0][2] < d * q[2][2] < d * q[4][2]:
                j = s.beyond(t, d, max(d * q[1][2], d * q[3][2]) * d, cancel=q[4][2])
                if j:
                    got.append((j, d))
    return s.mark(got)


@rule("P26", needs="daily")
def _(s):
    top, low, before = shift(roll(s.h, 25, "max")), shift(roll(s.l, 25, "min")), shift(roll(s.l, 60, "min"), 26)
    with np.errstate(invalid="ignore"):
        return ev((low >= .85 * top) & (top >= 1.2 * before) & (s.c > top), False)


@rule("P27")
def _(s):
    got = []
    for t, p in s.pivots:
        if len(p) >= 4 and p[-1][1] == "L":
            z, a, m, b = p[-4:]
            if 0 < a[2] - b[2] <= s.a[t] and b[0] - a[0] >= 10 and m[2] - a[2] >= 2 * s.a[t] and z[2] > m[2]:
                j = s.beyond(t, 1, m[2], cancel=b[2])
                if j:
                    got.append((j, 1))
    return s.mark(got)


# ---------------------------------------------------------------- W Wyckoff

@rule("W01", needs="volume")
def _(s):
    """A volume climax against the move, then within 100 candles a spring (or upthrust) of the range that followed."""
    hot = (s.rvol >= 3) & (s.rng >= 2 * shift(s.a))
    return s.mark((i, d) for i, d in springs(s) if (hot & (s.fell if d == 1 else s.rose))[max(0, i - 100):i].any())


@rule("W03", needs="volume")
def _(s):
    got = []
    for t, top, bottom in s.get("ranges", lambda: list(ranges(s))):
        hits = [(j, d) for d, x in ((1, top), (-1, bottom)) for j in [s.beyond(t, d, x)] if j]
        if hits and s.rvol[min(hits)[0]] >= 1.5:
            got.append(min(hits))
    return s.mark(got)


@rule("W05")
def _(s):
    got = []
    for t, p in s.pivots:
        q = [x for x in p if x[1] == p[-1][1]][-4:]
        if len(q) == 4:
            d = 1 if q[0][1] == "H" else -1
            gain = [d * (b[2] - a[2]) for a, b in zip(q, q[1:])]
            if gain[0] > gain[1] > gain[2] > 0:
                got.append((t, -d))
    return s.mark(got)


# ---------------------------------------------------------------- E Elliott

def counts(s):
    """(known, side, the pivots 0..5, wave lengths 1..5) of every five-swing move that starts at a turn."""
    for t, p in s.pivots:
        if len(p) >= 6:
            q = p[-6:]
            d = 1 if q[0][1] == "L" else -1
            yield t, d, q, [d * (b[2] - a[2]) * (1 if k % 2 == 0 else -1) for k, (a, b) in enumerate(zip(q, q[1:]))]


def fives(s): return s.get("fives", lambda: list(counts(s)))


@rule("E01")
def _(s):
    return s.mark((t, -d) for t, d, q, w in fives(s) if w[1] < w[0] and w[2] >= min(w[0], w[4]) and w[2] > w[1] and d * q[4][2] > d * q[1][2] and w[4] > w[3])


@rule("E02")
def _(s):
    got = []
    for t, p in s.pivots:
        if len(p) >= 4:
            z, a, b, c = p[-4:]
            d = 1 if a[1] == "L" else -1
            one = d * (b[2] - a[2])
            if d * z[2] > d * a[2] and one >= 3 * s.a[t] and .5 <= d * (b[2] - c[2]) / one <= .786:
                j = s.beyond(t, d, b[2], cancel=a[2])
                if j:
                    got.append((j, d))
    return s.mark(got)


@rule("E03")
def _(s):
    got = []
    for t, p in s.pivots:
        if len(p) >= 5:
            q = p[-5:]
            d = 1 if q[0][1] == "L" else -1
            w1, w2, w3, w4 = d * (q[1][2] - q[0][2]), d * (q[1][2] - q[2][2]), d * (q[3][2] - q[2][2]), d * (q[3][2] - q[4][2])
            if 0 < w2 < w1 and w3 > w1 and .236 <= w4 / w3 <= .5 and d * q[4][2] > d * q[1][2] and w2 / w1 > w4 / w3:
                got.append((t, d))
    return s.mark(got)


def abc(s, lo, hi, c_min, c_max):
    """A-B-C against the earlier move, B giving back lo..hi of A, C between c_min and c_max of A."""
    for t, p in s.pivots:
        if len(p) >= 5:
            z, a0, a1, b, c = p[-5:]
            d = 1 if a1[1] == "L" else -1
            a = d * (a0[2] - a1[2])
            if a > 0 and d * (a0[2] - z[2]) > a and lo <= d * (b[2] - a1[2]) / a <= hi and c_min <= d * (b[2] - c[2]) / a <= c_max:
                yield t, d


rule("E04")(lambda s: s.mark((t, d) for t, d in abc(s, .382, .79, .618, 1.618)))
rule("E05")(lambda s: s.mark((t, d) for t, d in abc(s, .9, 1.38, .9, 1.65)))


@rule("E06")
def _(s):
    """Five shrinking swings after a move: a close beyond the B-D side goes on the way the move went."""
    got = []
    for t, p in s.pivots:
        if len(p) >= 7:
            z, o, a, b, c, e, f = p[-7:]
            d = 1 if o[1] == "H" else -1
            if d * (o[2] - z[2]) > d * (o[2] - a[2]) and d * a[2] < d * c[2] < d * f[2] and d * b[2] > d * e[2] and d * o[2] >= d * b[2]:
                j = s.beyond(t, d, line(b, e), cancel=a[2])
                if j:
                    got.append((j, d))
    return s.mark(got)


@rule("E07")
def _(s):
    return s.mark((t, -d) for t, d, q, w in fives(s) if w[1] < w[0] and w[2] > max(w[0], w[1]) and d * q[4][2] > d * q[1][2] and .5 * w[3] <= w[4] < w[3])


@rule("E08")
def _(s):
    return s.mark((t, -d) for t, d, q, w in fives(s) if w[0] > w[2] > w[4] and w[1] > w[3] and d * q[4][2] < d * q[1][2] and w[2] > w[1] and w[4] > w[3])


# ---------------------------------------------------------------- H harmonics (turn at the last point, +-tol on each ratio)

def xabcd(s):
    def make():
        out = []
        for t, p in s.pivots:
            if len(p) >= 5:
                x, a, b, c, e = (q[2] for q in p[-5:])
                d = 1 if p[-1][1] == "L" else -1
                xa, ab, bc, cd = abs(a - x), abs(b - a), abs(c - b), abs(e - c)
                if min(xa, ab, bc, cd) > 0:
                    out.append((t, d, x, a, b, c, e, ab / xa, bc / ab, abs(a - e) / xa, cd / bc))
        return out
    return s.get("xabcd", make)


def near(v, lo, hi=None, tol=.05): return lo - tol <= v <= (lo if hi is None else hi) + tol


def retrace(s, b, ad, tol_d=.05):
    """Gartley family: B's share of XA, C inside A, D's share of XA."""
    return s.mark((t, d) for t, d, x, a, b_, c, e, ab, bc, xd, cd in xabcd(s) if near(ab, *b) and near(bc, .382, .886) and near(xd, ad, tol=tol_d) and d * c < d * a)


rule("H02")(lambda s: retrace(s, (.618,), .786))
rule("H03")(lambda s: retrace(s, (.382, .5), .886))
rule("H04")(lambda s: retrace(s, (.786,), 1.27, .08))
rule("H05")(lambda s: ev((a := retrace(s, (.382, .618), 1.618, .1)) + (b := retrace(s, (.886,), 1.618, .1)) > 0, a + b < 0))


@rule("H01")
def _(s):
    got = []
    for t, p in s.pivots:
        if len(p) >= 4:
            a, b, c, e = (q[2] for q in p[-4:])
            ab, bc, cd = abs(b - a), abs(c - b), abs(e - c)
            if ab and near(bc / ab, .618, .786, .03) and near(cd / ab, 1.0, tol=.08):
                got.append((t, 1 if p[-1][1] == "L" else -1))
    return s.mark(got)


@rule("H06")
def _(s):
    """Shark: X A B C D here is 0 X A B C there. B passes X by 1.13-1.618 of XA; the end lies at 0.886-1.13 of 0X."""
    return s.mark((t, d) for t, d, o, x, a, b, c, ax, ba, oc, cb in xabcd(s) if near(ba, 1.13, 1.618) and near(cb, 1.618, 2.24, .1) and near(abs(c - x) / abs(x - o), .886, 1.13))


@rule("H07")
def _(s):
    return s.mark((t, d) for t, d, x, a, b, c, e, ab, bc, xd, cd in xabcd(s) if near(ab, .382, .618) and near(abs(c - x) / abs(a - x), 1.272, 1.414) and d * c > d * a
                  and near(abs(c - e) / abs(c - x), .786))


@rule("H08")
def _(s):
    return s.mark((t, d) for t, d, x, a, b, c, e, ab, bc, xd, cd in xabcd(s) if near(ab, 1.13, 1.618) and near(bc, 1.618, 2.24, .1) and near(cd, .5))


@rule("H09")
def _(s):
    got = []
    for t, p in s.pivots:
        if len(p) >= 6:
            q = [x[2] for x in p[-6:]]
            d = 1 if p[-1][1] == "H" else -1
            leg = [abs(b - a) for a, b in zip(q, q[1:])]
            if min(leg) > 0 and d * q[1] < d * q[3] < d * q[5] and near(leg[1] / leg[0], .618, .786, .1) and near(leg[3] / leg[2], .618, .786, .1) and near(leg[2] / leg[1], 1.27, 1.618, .1) and near(leg[4] / leg[3], 1.27, 1.618, .1):
                got.append((t, -d))
    return s.mark(got)


# ---------------------------------------------------------------- M setups

@rule("M02")
def _(s):
    r = s.mark(retests(s, s.breaks(20)))
    return np.where(r == s.trend, r, 0).astype(np.int8)


@rule("M03")
def _(s):
    ctx, got = liquidity.context(s.o, s.h, s.l, s.c), []
    for x in s.levels:
        if x["state"] == "swept" and x["name"] in liquidity.STRONG:
            e = liquidity.setup(s.o, s.h, s.l, s.c, x, *ctx)
            if e:
                got.append((e["i"], e["dir"]))
    return s.mark(got)


@rule("M04")
def _(s):
    got = []
    for t, top, bottom in s.get("ranges", lambda: list(ranges(s))):
        hits = [(j, d, x) for d, x in ((1, top), (-1, bottom)) for j in [s.beyond(t, d, x)] if j]
        if hits:
            got += list(fakeouts(s, [min(hits)]))
    return s.mark(got)


@rule("M05")
def _(s):
    up = s.from_higher(4, lambda u: u.trend)
    swept_, gap = {(x["at"], x["dir"]) for x in s.levels if x["state"] == "swept"}, {(g["i"], g["dir"]) for g in s.gaps}
    zones = [z[:4] for z in order_blocks(s) if any((i, z[1]) in swept_ for i in range(z[4], z[0])) and any((i, z[1]) in gap for i in range(z[4], z[0] + 1))]
    return s.mark((i, d) for i, d in s.touch(zones, 100) if up[i] == d)


@rule("M06")
def _(s):
    zones = []
    for t, d, top, bottom in breakers(s):
        for g in s.gaps:
            if g["dir"] == d and t - 5 <= g["i"] <= t and min(top, g["top"]) > max(bottom, g["bottom"]):
                zones.append((t, d, min(top, g["top"]), max(bottom, g["bottom"])))
    return s.mark(s.touch(zones, 100))


@rule("M08", needs="hourly")
def _(s):
    got, hour = [], s.ts % DAY // HOUR
    for i, j in day_slices(s).values():
        n = int(HOUR // s.step)
        if j - i < DAY // s.step or not s.a[i + 8 * n] > 0:
            continue
        top, low = s.h[i:i + 8 * n].max(), s.l[i:i + 8 * n].min()
        if top - low >= 3 * s.a[i + 8 * n]:
            continue
        for d, x, edge in ((1, s.l, low), (-1, s.h, top)):
            k = first((d * x[i + 8 * n:i + 13 * n] < d * edge) & (d * s.c[i + 8 * n:i + 13 * n] > d * edge))
            if k is not None:
                m = s.beyond(i + 8 * n + k, d, max(d * s.o[i], d * s.c[i + 8 * n + k]) * d, 12 * n)
                if m and m < j:
                    got.append((m, d))
                break
    return s.mark(got)


@rule("M09")
def _(s):
    wide = shift(s.rng) >= 1.2 * shift(s.a)
    lo, hi = shift(s.l), shift(s.h)
    return ev(wide & (s.l < lo) & (s.c > lo) & (s.h < hi), wide & (s.h > hi) & (s.c < hi) & (s.l > lo))


@rule("M10", needs="volume")
def _(s):
    f, up = s.get("flags", lambda: flags(s)), s.from_higher(6, lambda u: side(u.c, u.sma(50)))
    return np.where((f == up) & (s.rvol >= 1.5), f, 0).astype(np.int8)


@rule("M11", needs="btc")
def _(s):
    """BTC takes its last swing extreme and this coin does not (or the other way round) within the same 3 candles."""
    b = s.btc
    out = np.zeros(s.n, np.int8)
    for d, x in ((1, s.l), (-1, -s.h)):
        y = d * b
        mine, its = roll(x, 3, "min") < shift(roll(x, 20, "min"), 3), roll(y, 3, "min") < shift(roll(y, 20, "min"), 3)
        turn = d * s.c > d * shift(np.maximum(s.o, s.c) if d == 1 else np.minimum(s.o, s.c))
        ok = (mine != its) & turn & (s.fell if d == 1 else s.rose)
        out[ok & ~was(ok)] = d
    return out
