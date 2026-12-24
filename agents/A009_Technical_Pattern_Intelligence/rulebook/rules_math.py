"""Rules worked out by formula: averages, oscillators, volatility, volume, statistics, time, funding and chart transforms.

Standard settings only, written in docs/rules/*.md next to each id. Nothing was tuned on our data.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .rules_price import day_slices, value_areas
from .series import DAY, HOUR, cross, ema, ev, first, hold, roll, rule, shift, side, was

np.seterr(invalid="ignore", divide="ignore")


def turn(x, low, high):
    """An oscillator coming back from its extreme: up through `low`, down through `high`."""
    return ev(cross(x, np.full(len(x), low)) == 1, cross(x, np.full(len(x), high)) == -1)


def zero(x): return cross(x, np.zeros(len(x)))


def divergence(s, x, hidden=False):
    """Price and `x` disagree at two swings of one kind, 5 to 60 candles apart; known with the second swing."""
    got, last = [], {}
    for w in s.swings():
        kind, i = w["kind"], w["i"]
        p, d = last.get(kind), 1 if kind == "L" else -1
        if p is not None and 5 <= i - p[0] <= 60 and np.isfinite(x[i]) and np.isfinite(x[p[0]]):
            price, osc = d * (w["price"] - p[1]), d * (x[i] - x[p[0]])
            if (price > 0 > osc) if hidden else (price < 0 < osc):
                got.append((w["known"], d))
        last[kind] = (i, w["price"])
    return s.mark(got)


# ---------------------------------------------------------------- I indicators

rule("I01", "state")(lambda s: side(s.c, s.sma(50)))
rule("I02")(lambda s: cross(s.sma(50), s.sma(200)))
rule("I03")(lambda s: ev((shift(s.rsi()) < 30) & (s.c > shift(s.c)), (shift(s.rsi()) > 70) & (s.c < shift(s.c))))
rule("I04")(lambda s: divergence(s, s.rsi()))


def macd(s, a=12, b=26, n=9):
    m = s.ema(a) - s.ema(b)
    return m, ema(m, n)


rule("I05")(lambda s: cross(*macd(s)))


def bands(s, n=20, k=2.0): return s.sma(n) - k * s.std(n), s.sma(n) + k * s.std(n)


@rule("I06")
def _(s):
    lo, hi = bands(s)
    return ev((shift(s.c) < shift(lo)) & (s.c > lo), (shift(s.c) > shift(hi)) & (s.c < hi))


@rule("I07")
def _(s):
    lo, hi = bands(s)
    width = (hi - lo) / s.sma(20)
    tight = width <= pd.Series(width).rolling(120).quantile(.1).to_numpy()
    recent = roll(tight.astype(float), 10, "max") == 1
    up, dn = recent & (s.c > hi), recent & (s.c < lo)
    return ev(up & ~was(up), dn & ~was(dn))


@rule("I09", "state")
def _(s): return supertrend(s, 10, 3)


def supertrend(s, n, k):
    a, mid = roll(s.tr, n), (s.h + s.l) / 2
    up, dn, c = (mid - k * a).tolist(), (mid + k * a).tolist(), s.c.tolist()
    out, d, stop = np.zeros(s.n, np.int8), 0, None
    for i in range(n, s.n):
        if d == 0:
            d, stop = (1, up[i]) if c[i] > c[i - 1] else (-1, dn[i])
        elif d == 1:
            stop = max(stop, up[i])
            if c[i] < stop:
                d, stop = -1, dn[i]
        else:
            stop = min(stop, dn[i])
            if c[i] > stop:
                d, stop = 1, up[i]
        out[i] = d
    return out


@rule("I10")
def _(s):
    up, dn = s.c > shift(roll(s.c, 20, "max")), s.c < shift(roll(s.c, 20, "min"))
    return ev(up & ~was(up), dn & ~was(dn))


rule("I11", "note", needs="volume")(lambda s: (s.rvol >= 1.5).astype(np.int8))


def cvd(s): return s.get("cvd", lambda: np.cumsum(2 * s.tb - s.v))


rule("I12", needs="taker")(lambda s: divergence(s, cvd(s)))


@rule("I13")
def _(s):
    k = s.stoch()
    d = roll(k, 3)
    x = cross(k, d)
    return ev((x == 1) & (d < 20), (x == -1) & (d > 80))


# ---------------------------------------------------------------- J trend tools

def wma(x, n):
    w = np.arange(1, n + 1) / (n * (n + 1) / 2)
    out = np.full(len(x), np.nan)
    good = np.flatnonzero(np.isfinite(x))
    if len(good) and len(x) - good[0] >= n:
        out[good[0] + n - 1:] = np.convolve(x[good[0]:], w[::-1], "valid")
    return out


@rule("J01", "state")
def _(s):
    h = wma(2 * wma(s.c, 10) - wma(s.c, 20), 4)
    return side(h, shift(h))


@rule("J02", "state")
def _(s):
    short, long = np.array([s.ema(n) for n in (3, 5, 8, 10, 12, 15)]), np.array([s.ema(n) for n in (30, 35, 40, 45, 50, 60)])
    return ev(short.min(0) > long.max(0), short.max(0) < long.min(0))


@rule("J03", "state")
def _(s):
    slope = (s.ema(20) - shift(s.ema(20), 5)) / s.a
    return ev(slope > .5, slope < -.5)


def ichimoku(s):
    def mid(n): return (s.hh(n, 0) + s.ll(n, 0)) / 2
    t, k = mid(9), mid(26)
    a, b = shift((t + k) / 2, 26), shift(mid(52), 26)
    return t, k, np.maximum(a, b), np.minimum(a, b)


@rule("J04", "state")
def _(s):
    t, k, top, low = ichimoku(s)
    return ev((s.c > top) & (t > k), (s.c < low) & (t < k))


@rule("J05")
def _(s):
    t, k, top, low = ichimoku(s)
    x = cross(t, k)
    return ev((x == 1) & (s.c > top), (x == -1) & (s.c < low))


@rule("J06", "state")
def _(s):
    h, l, out = s.h.tolist(), s.l.tolist(), np.zeros(s.n, np.int8)
    d, sar, top, af = 1, l[0], h[0], .02
    for i in range(1, s.n):
        sar += af * (top - sar)
        if d == 1:
            sar = min(sar, l[i - 1], l[max(i - 2, 0)])
            if l[i] < sar:
                d, sar, top, af = -1, top, l[i], .02
            elif h[i] > top:
                top, af = h[i], min(af + .02, .2)
        else:
            sar = max(sar, h[i - 1], h[max(i - 2, 0)])
            if h[i] > sar:
                d, sar, top, af = 1, top, h[i], .02
            elif l[i] < top:
                top, af = l[i], min(af + .02, .2)
        out[i] = d
    return out


def dmi(s, n=14):
    def make():
        up, dn = np.diff(s.h, prepend=np.nan), -np.diff(s.l, prepend=np.nan)
        pos, neg = np.where((up > dn) & (up > 0), up, 0.), np.where((dn > up) & (dn > 0), dn, 0.)
        t = ema(s.tr, alpha=1 / n)
        p, m = 100 * ema(pos, alpha=1 / n) / t, 100 * ema(neg, alpha=1 / n) / t
        adx = ema(100 * np.abs(p - m) / np.maximum(p + m, 1e-12), alpha=1 / n)
        adx[:2 * n] = np.nan
        return p, m, adx
    return s.get("dmi", make)


@rule("J07", "state")
def _(s):
    p, m, adx = dmi(s)
    return ev((adx > 25) & (p > m), (adx > 25) & (p < m))


@rule("J08", "state")
def _(s):
    n = 25
    win = np.lib.stride_tricks.sliding_window_view
    up, dn = np.full(s.n, np.nan), np.full(s.n, np.nan)
    if s.n > n:
        up[n:] = 100 * (n - win(s.h, n + 1)[:, ::-1].argmax(1)) / n
        dn[n:] = 100 * (n - win(s.l, n + 1)[:, ::-1].argmin(1)) / n
    return ev((up >= 70) & (dn <= 30), (dn >= 70) & (up <= 30))


@rule("J09")
def _(s):
    t = roll(s.tr, 14, "sum")
    return cross(roll(np.abs(s.h - shift(s.l)), 14, "sum") / t, roll(np.abs(s.l - shift(s.h)), 14, "sum") / t)


@rule("J10", "state")
def _(s):
    a = roll(s.tr, 22)
    return hold(ev(s.c > shift(s.ll(22, 0) + 3 * a), s.c < shift(s.hh(22, 0) - 3 * a)))


def efficiency(s, n=10): return np.abs(s.c - shift(s.c, n)) / np.maximum(roll(np.abs(np.diff(s.c, prepend=np.nan)), n, "sum"), 1e-12)


@rule("J11", "state")
def _(s):
    e, move = efficiency(s), s.c - shift(s.c, 10)
    return ev((e >= .6) & (move > 0), (e >= .6) & (move < 0))


def fit(x, n):
    """Straight line through the last n values: its value now, its slope, the spread around it and R squared."""
    t = np.arange(n) - (n - 1) / 2
    vt, mean, var = (t ** 2).sum(), roll(x, n), pd.Series(x).rolling(n).var(ddof=0).to_numpy()
    slope = np.full(len(x), np.nan)
    if len(x) >= n:
        slope[n - 1:] = np.convolve(np.nan_to_num(x), t[::-1], "valid") / vt
    part = slope ** 2 * vt / n
    return mean + slope * (n - 1) / 2, slope, np.sqrt(np.maximum(var - part, 0)), part / np.maximum(var, 1e-30)


@rule("J12")
def _(s):
    mid, _slope, sd, _r = fit(s.c, 100)
    return ev((shift(s.c) < shift(mid - 2 * sd)) & (s.c > mid - 2 * sd), (shift(s.c) > shift(mid + 2 * sd)) & (s.c < mid + 2 * sd))


@rule("J13", "state")
def _(s):
    mid = (s.h + s.l) / 2
    jaw, teeth, lips = shift(ema(mid, alpha=1 / 13), 8), shift(ema(mid, alpha=1 / 8), 5), shift(ema(mid, alpha=1 / 5), 3)
    return ev((lips > teeth) & (teeth > jaw) & (s.c > lips), (lips < teeth) & (teeth < jaw) & (s.c < lips))


@rule("J14", "state")
def _(s):
    hc = (s.o + s.h + s.l + s.c) / 4
    ho = np.empty(s.n)
    ho[0] = (s.o[0] + s.c[0]) / 2
    ho[1:] = ema(np.r_[ho[0], hc[:-1]], alpha=.5)[1:]  # the running mean of the last open and close
    up, dn = (hc > ho) & (np.minimum(s.l, ho) >= ho), (hc < ho) & (np.maximum(s.h, ho) <= ho)
    return ev(up & was(up), dn & was(dn))


@rule("J16", "note")
def _(s):
    far = np.abs(s.c - s.sma(50)) >= 4 * s.a
    tired = (np.abs(divergence(s, s.rsi())) == 1)
    return (far | (roll(tired.astype(float), 10, "max") == 1) & (np.abs(s.c - s.sma(50)) >= 2 * s.a)).astype(np.int8)


@rule("J17", "state")
def _(s):
    m = s.sma(150)
    rise = m - shift(m, 10)
    return ev((s.c > m) & (rise > .25 * s.a), (s.c < m) & (rise < -.25 * s.a))


@rule("J18")
def _(s):
    """A line over the last two falling highs (under two rising lows): the first close through it."""
    got, last = [], {}
    for w in s.swings():
        p, d = last.get(w["kind"]), 1 if w["kind"] == "H" else -1
        if p is not None and d * w["price"] < d * p["price"] and w["i"] - p["i"] >= 5:
            j = s.beyond(w["known"], d, (w["i"], w["price"], (w["price"] - p["price"]) / (w["i"] - p["i"])))
            if j:
                got.append((j, d))
        last[w["kind"]] = w
    return s.mark(got)


@rule("J19")
def _(s):
    e = s.ema(20)
    up, dn = (s.ema(50) > s.ema(200)) & (s.l <= e) & (s.c > e) & (shift(s.l) > shift(e)), (s.ema(50) < s.ema(200)) & (s.h >= e) & (s.c < e) & (shift(s.h) < shift(e))
    return ev(up, dn)


rule("J20", "state")(lambda s: s.from_higher(4, lambda u: side(u.c, u.sma(50))))


# ---------------------------------------------------------------- O oscillators

def typical(s): return (s.h + s.l + s.c) / 3


@rule("O01")
def _(s):
    t, win = typical(s), np.lib.stride_tricks.sliding_window_view
    dev = np.full(s.n, np.nan)
    if s.n >= 20:
        w = win(t, 20)
        dev[19:] = np.abs(w - w.mean(1, keepdims=True)).mean(1)
    return turn((t - roll(t, 20)) / (.015 * np.maximum(dev, 1e-12)), -100, 100)


rule("O02")(lambda s: turn(s.stoch(14) - 100, -80, -20))
rule("O03")(lambda s: zero(s.c / shift(s.c, 10) - 1))


@rule("O04")
def _(s):
    m = np.diff(s.c, prepend=s.c[0])
    x = 100 * ema(ema(m, 25), 13) / np.maximum(ema(ema(np.abs(m), 25), 13), 1e-12)
    return cross(x, ema(x, 7))


@rule("O05")
def _(s):
    m = (s.h + s.l) / 2
    return zero(roll(m, 5) - roll(m, 34))


@rule("O06", "state")
def _(s):
    m, sig = macd(s)
    e, h = s.ema(13), m - sig
    return ev((e > shift(e)) & (h > shift(h)), (e < shift(e)) & (h < shift(h)))


@rule("O07")
def _(s):
    r, big = s.rsi(2), s.sma(200)
    up, dn = (r < 10) & (s.c > big), (r > 90) & (s.c < big)
    return ev(up & ~was(up), dn & ~was(dn))


@rule("O08")
def _(s):
    d = np.sign(np.diff(s.c, prepend=s.c[0]))
    streak, run = np.zeros(s.n), 0.
    for i, x in enumerate(d.tolist()):
        run = 0. if x == 0 else run + x if run * x > 0 else x
        streak[i] = run
    rank = 100 * pd.Series(s.c / shift(s.c) - 1).rolling(100).rank(pct=True).to_numpy()
    x, big = (s.rsi(3) + s.rsi(2, streak) + rank) / 3, s.sma(200)
    up, dn = (x < 10) & (s.c > big), (x > 90) & (s.c < big)
    return ev(up & ~was(up), dn & ~was(dn))


@rule("O09")
def _(s):
    r = s.rsi()
    k = 100 * (r - roll(r, 14, "min")) / np.maximum(roll(r, 14, "max") - roll(r, 14, "min"), 1e-12)
    k = np.round(roll(k, 3), 6)  # pinned at 0 or 100 the two lines are equal, not crossing
    d = np.round(roll(k, 3), 6)
    x = cross(k, d)
    return ev((x == 1) & (d < 20), (x == -1) & (d > 80))


@rule("O10")
def _(s):
    m = np.diff(s.c, prepend=np.nan)
    return turn(100 * roll(m, 14, "sum") / np.maximum(roll(np.abs(m), 14, "sum"), 1e-12), -50, 50)


@rule("O11")
def _(s):
    m = (s.h + s.l) / 2
    x = 2 * (m - roll(m, 10, "min")) / np.maximum(roll(m, 10, "max") - roll(m, 10, "min"), 1e-12) - 1
    x = np.clip(ema(x, 5), -.999, .999)
    f = ema(np.log((1 + x) / (1 - x)) / 2, alpha=.5)
    c = cross(f, shift(f))
    return ev((c == 1) & (f < -1), (c == -1) & (f > 1))


@rule("O12")
def _(s):
    x = ema(ema(s.ema(15), 15), 15)
    return zero(x / shift(x) - 1)


@rule("O13")
def _(s):
    before = shift(s.c)
    bp, t = s.c - np.minimum(s.l, before), s.tr
    avg = lambda n: roll(bp, n, "sum") / np.maximum(roll(t, n, "sum"), 1e-12)  # noqa: E731
    return turn(100 * (4 * avg(7) + 2 * avg(14) + avg(28)) / 7, 30, 70)


@rule("O14")
def _(s):
    m = s.ema(23) - s.ema(50)
    for _i in range(2):
        lo, hi = roll(m, 10, "min"), roll(m, 10, "max")
        m = ema(100 * (m - lo) / np.maximum(hi - lo, 1e-12), alpha=.5)
    return turn(m, 25, 75)


@rule("O15")
def _(s):
    t = typical(s)
    e = ema(t, 10)
    x = ema((t - e) / np.maximum(.015 * ema(np.abs(t - e), 10), 1e-12), 21)
    y = roll(x, 4)
    c = cross(x, y)
    return ev((c == 1) & (x < -53), (c == -1) & (x > 53))


@rule("O16")
def _(s):
    """RSI failure swing: below 30, back above 30 to a peak, a higher low above 30, then through that peak."""
    out = np.zeros(s.n, np.int8)
    for d, r in ((1, s.rsi()), (-1, 100 - s.rsi())):
        stage, low, peak, start = 0, 0., 0., 0
        for i, x in enumerate(r.tolist()):
            if not x == x:
                continue
            if x < 30:
                stage, low, start = 1, x if stage != 1 else min(low, x), i
            elif stage == 1:
                stage, peak = 2, x
            elif stage == 2:
                if x > peak:
                    peak = x
                elif x < peak - 5:
                    stage = 3
            elif stage == 3 and x > peak:
                out[i], stage = d if i - start <= 60 else 0, 0
    return out


rule("O17")(lambda s: divergence(s, s.rsi(), hidden=True))


@rule("O18")
def _(s):
    """RSI in its trend range: in an up trend it turns up from 40-50, in a down trend it turns down from 50-60."""
    r, up = s.rsi(), s.ema(50) > s.ema(200)
    low = roll(r, 3, "min")
    top = roll(r, 3, "max")
    a, b = up & (low >= 40) & (low <= 50) & (r > shift(r)) & (shift(r) <= shift(r, 2)), ~up & (top <= 60) & (top >= 50) & (r < shift(r)) & (shift(r) >= shift(r, 2))
    return ev(a, b)


@rule("O19")
def _(s):
    k, adx, up = roll(s.stoch(14), 3), dmi(s)[2], s.from_higher(4, lambda u: side(u.c, u.sma(50)))
    x = cross(k, np.full(s.n, 80.))
    y = cross(k, np.full(s.n, 20.))
    return ev((x == 1) & (adx < 20) & (up == 1), (y == -1) & (adx < 20) & (up == -1))


@rule("O20")
def _(s):
    calm = shift(roll(s.rng, 10)) <= .8 * shift(s.a, 10)
    wide, at = s.rng >= 2 * shift(s.a), (s.c - s.l) / s.rng
    return ev(calm & wide & (at >= .8), calm & wide & (at <= .2))


@rule("O21")
def _(s):
    e = s.ema(13)
    bull, bear, up = s.h - e, s.l - e, e > shift(e)
    return ev(up & (bear < 0) & (bear > shift(bear)) & (shift(bear) <= shift(bear, 2)), ~up & (bull > 0) & (bull < shift(bull)) & (shift(bull) >= shift(bull, 2)))


@rule("O22", "state")
def _(s):
    r = ema(s.rsi(), 5)
    band = 4.236 * ema(ema(np.abs(r - shift(r)), alpha=1 / 27), alpha=1 / 27)
    out, d, stop = np.zeros(s.n, np.int8), 0, 0.
    for i, (x, b) in enumerate(zip(r.tolist(), band.tolist())):
        if not (x == x and b == b):
            continue
        if d == 1:
            stop = max(stop, x - b)
            d, stop = (d, stop) if x >= stop else (-1, x + b)
        elif d == -1:
            stop = min(stop, x + b)
            d, stop = (d, stop) if x <= stop else (1, x - b)
        else:
            d, stop = 1, x - b
        out[i] = d
    return out


@rule("O23")
def _(s):
    roc = lambda n: 100 * (s.c / shift(s.c, n) - 1)  # noqa: E731
    k = roll(roc(10), 10) + 2 * roll(roc(15), 10) + 3 * roll(roc(20), 10) + 4 * roll(roc(30), 15)
    return cross(k, roll(k, 9))


@rule("O24")
def _(s):
    x = wma(100 * (s.c / shift(s.c, 14) - 1) + 100 * (s.c / shift(s.c, 11) - 1), 10)
    return ev((x < 0) & (x > shift(x)) & (shift(x) <= shift(x, 2)), False)


@rule("O25")
def _(s): return zero(roll(s.body / s.rng, 14))


@rule("O26", "state")
def _(s):
    k = roll(s.stoch(14), 3)
    return ev(roll(k, 3, "min") > 80, roll(k, 3, "max") < 20)


# ---------------------------------------------------------------- K volatility

def keltner(s, k): return s.ema(20) - k * roll(s.tr, 20), s.ema(20) + k * roll(s.tr, 20)


@rule("K01")
def _(s):
    lo, hi = keltner(s, 2)
    up, dn = s.c > hi, s.c < lo
    return ev(up & ~was(up), dn & ~was(dn))


@rule("K02", "state")
def _(s):
    lo, hi = bands(s, 20, 1)
    return ev(s.c > hi, s.c < lo)


@rule("K03", "state")
def _(s):
    lo, hi = bands(s)
    return ev(roll((s.c >= hi).astype(float), 5, "sum") >= 3, roll((s.c <= lo).astype(float), 5, "sum") >= 3)


@rule("K04")
def _(s):
    (bl, bh), (kl, kh) = bands(s), keltner(s, 1.5)
    on = (bh < kh) & (bl > kl)
    mid = (s.hh(20, 0) + s.ll(20, 0)) / 2
    mom = fit(np.nan_to_num(s.c - (mid + s.sma(20)) / 2), 20)[0]
    out = was(on) & ~on & (roll(on.astype(float), 6, "sum") >= 5)
    return ev(out & (mom > 0), out & (mom < 0))


@rule("K05")
def _(s):
    got = []
    for i in np.flatnonzero(s.rng <= roll(s.rng, 7, "min")):
        hits = [(j, d) for d, x in ((1, s.h[i]), (-1, s.l[i])) for j in [s.beyond(i, d, x, 3)] if j]
        if hits and i >= 14:
            got.append(min(hits))
    return s.mark(got)


def chop(s, n=14): return 100 * np.log10(roll(s.tr, n, "sum") / np.maximum(s.hh(n, 0) - s.ll(n, 0), 1e-12)) / np.log10(n)


rule("K06", "note")(lambda s: (chop(s) >= 61.8).astype(np.int8))


@rule("K07", "note")
def _(s):
    p = pd.Series(s.a / s.c).rolling(250).rank(pct=True).to_numpy()
    return (p >= .9).astype(np.int8)


@rule("K08", needs="intraday")
def _(s):
    h, l, c, o = s.prior_day()
    got = []
    for i, j in day_slices(s).values():
        if np.isfinite(h[i]):
            hits = [(i + k, d) for d in (1, -1) for k in [first(d * s.c[i:j] > d * (o[i] + d * .5 * (h[i] - l[i])))] if k is not None]
            if hits:
                got.append(min(hits))
    return s.mark(got)


@rule("K09")
def _(s):
    """Volatility contraction: three pullbacks, each at most 70 % of the one before, then a close above the last high."""
    got = []
    for t, p in s.pivots:
        if len(p) >= 6 and p[-1][1] == "L":
            q = p[-6:]
            dip = [q[k][2] - q[k + 1][2] for k in (0, 2, 4)]
            if dip[0] > 0 and dip[1] <= .7 * dip[0] and dip[2] <= .7 * dip[1] and s.c[t] > s.sma(200)[t]:
                j = s.beyond(t, 1, max(q[2][2], q[4][2]), cancel=q[5][2])
                if j:
                    got.append((j, 1))
    return s.mark(got)


@rule("K10")
def _(s):
    top = roll(s.c, 22, "max")
    x = 100 * (top - s.l) / top
    hot = (x >= roll(x, 20) + 2 * pd.Series(x).rolling(20).std(ddof=0).to_numpy()) | (x >= .85 * roll(x, 50, "max"))
    return ev(was(hot) & ~hot & (s.c > s.o), False)


@rule("K11")
def _(s):
    e = ema(s.h - s.l, 9)
    m = roll(e / ema(e, 9), 25, "sum")
    hot = roll((m > 27).astype(float), 15, "max") == 1
    done = hot & (m < 26.5) & (shift(m) >= 26.5)
    up = s.ema(9) > shift(s.ema(9), 5)
    return ev(done & ~up, done & up)


rule("K12", "note")(lambda s: (s.tr >= 2 * shift(roll(s.tr, 14))).astype(np.int8))


@rule("K13", "note", needs="intraday")
def _(s):
    h, l, c, o = s.prior_day()
    per = int(DAY // s.step)
    usual = roll(h - l, 14 * per)  # the last 14 finished days, each counted once per candle
    out = np.zeros(s.n, np.int8)
    for i, j in day_slices(s).values():
        out[i:j] = (np.maximum.accumulate(s.h[i:j]) - np.minimum.accumulate(s.l[i:j])) >= usual[i:j]
    return out


# ---------------------------------------------------------------- Q volume

def flow(s): return s.v * ((s.c - s.l) - (s.h - s.c)) / s.rng


def obv(s): return s.get("obv", lambda: np.cumsum(np.sign(np.diff(s.c, prepend=s.c[0])) * s.v))


rule("Q01", "state", needs="volume")(lambda s: side(obv(s), roll(obv(s), 20)))
rule("Q02", needs="volume")(lambda s: divergence(s, obv(s)))
rule("Q03", needs="volume")(lambda s: divergence(s, np.cumsum(flow(s))))


@rule("Q04", "state", needs="volume")
def _(s):
    x = roll(flow(s), 20, "sum") / np.maximum(roll(s.v, 20, "sum"), 1e-12)
    return ev(x > .05, x < -.05)


@rule("Q05", needs="volume")
def _(s):
    t = typical(s)
    d, m = np.diff(t, prepend=np.nan), t * s.v
    up, dn = roll(np.where(d > 0, m, 0.), 14, "sum"), roll(np.where(d < 0, m, 0.), 14, "sum")
    return turn(100 * up / np.maximum(up + dn, 1e-12), 20, 80)


def vwap(s):
    """The day's volume-weighted price so far and the spread around it (UTC day)."""
    def make():
        t, day = typical(s), pd.Series(s.day)
        v = pd.Series(s.v).groupby(day).cumsum().to_numpy()
        m = pd.Series(t * s.v).groupby(day).cumsum().to_numpy() / np.maximum(v, 1e-12)
        q = pd.Series(t * t * s.v).groupby(day).cumsum().to_numpy() / np.maximum(v, 1e-12)
        return m, np.sqrt(np.maximum(q - m * m, 0))
    return s.get("vwap", make)


rule("Q06", "state", needs="volume intraday")(lambda s: side(s.c, vwap(s)[0]))


@rule("Q07", needs="volume intraday")
def _(s):
    m, sd = vwap(s)
    late = s.ts % DAY >= 4 * HOUR  # before that the day has too little trading for a spread
    same = s.day == shift(s.day)
    return ev(late & same & (shift(s.c) < shift(m - 2 * sd)) & (s.c > m - 2 * sd), late & same & (shift(s.c) > shift(m + 2 * sd)) & (s.c < m + 2 * sd))


@rule("Q08", "state", needs="volume")
def _(s):
    """Price against the volume-weighted average since the last big swing low and since the last big swing high."""
    cv, cp = np.cumsum(s.v), np.cumsum(typical(s) * s.v)
    lines = {}
    for kind in "HL":
        line = np.full(s.n, np.nan)
        for w in s.swings(20):
            if w["kind"] == kind:
                i, k = w["i"], w["known"]
                line[k:] = (cp[k:] - (cp[i - 1] if i else 0)) / np.maximum(cv[k:] - (cv[i - 1] if i else 0), 1e-12)
        lines[kind] = line
    return ev((s.c > lines["H"]) & (s.c > lines["L"]), (s.c < lines["H"]) & (s.c < lines["L"]))


@rule("Q09", needs="volume")
def _(s):
    hot, at = (s.rvol >= 3) & (s.rng >= 2 * shift(s.a)), (s.c - s.l) / s.rng
    return ev(hot & s.fell & (at >= .4), hot & s.rose & (at <= .6))


rule("Q10", "note", needs="volume")(lambda s: (roll(s.v, 3) <= .5 * roll(s.v, 50)).astype(np.int8))


@rule("Q11", needs="volume")
def _(s):
    up, dn = s.c > shift(roll(s.c, 20, "max")), s.c < shift(roll(s.c, 20, "min"))
    return ev(up & ~was(up) & (s.rvol >= 1.5), dn & ~was(dn) & (s.rvol >= 1.5))


rule("Q12", needs="volume")(lambda s: zero(ema(np.diff(s.c, prepend=s.c[0]) * s.v, 13)))


@rule("Q13", needs="volume")
def _(s):
    m = (s.h + s.l) / 2
    return zero(roll((m - shift(m)) * s.rng / np.maximum(s.v, 1e-12), 14))


@rule("Q14", needs="volume")
def _(s):
    t = np.where(s.h + s.l + s.c > shift(s.h + s.l + s.c), 1, -1)
    dm, cm = s.rng, np.empty(s.n)
    cm[0] = dm[0]
    for i in range(1, s.n):
        cm[i] = (cm[i - 1] if t[i] == t[i - 1] else dm[i - 1]) + dm[i]
    force = s.v * np.abs(2 * dm / cm - 1) * t * 100
    k = ema(force, 34) - ema(force, 55)
    return cross(k, ema(k, 13))


@rule("Q15", "state", needs="volume")
def _(s):
    r = np.where(s.v < shift(s.v), s.c / shift(s.c) - 1, 0.)
    n = np.cumsum(np.log1p(np.nan_to_num(r)))
    return side(n, ema(n, 255))


@rule("Q16", needs="volume")
def _(s):
    worst = shift(roll(np.where(s.c < shift(s.c), s.v, 0.), 10, "max"))
    return ev((s.c > shift(s.c)) & (s.v > worst) & (s.c > s.sma(50)) & (s.l <= 1.02 * s.sma(10)), False)


@rule("Q17", "state", needs="volume")
def _(s):
    d = np.diff(s.c, prepend=np.nan)
    x = roll(np.where(d > 0, s.v, 0.), 50, "sum") / np.maximum(roll(np.where(d < 0, s.v, 0.), 50, "sum"), 1e-12)
    return ev(x >= 1.25, x <= .8)


@rule("Q18", needs="volume")
def _(s):
    stuck = (s.rvol >= 2) & (s.rng <= .7 * shift(s.a))
    return ev(stuck & s.fell, stuck & s.rose)


@rule("Q19", needs="volume")
def _(s):
    quiet = (s.v < shift(s.v)) & (s.v < shift(s.v, 2)) & (s.rng <= .7 * s.a)
    return ev(quiet & (s.c < shift(s.c)) & (s.trend == 1), quiet & (s.c > shift(s.c)) & (s.trend == -1))


@rule("Q20", needs="volume")
def _(s):
    hot, at = s.rvol >= 2.5, (s.c - s.l) / s.rng
    return ev(hot & s.fell & (s.l < s.ll(10)) & (at >= .5), hot & s.rose & (s.h > s.hh(10)) & (at <= .5))


@rule("Q21", needs="volume")
def _(s):
    """A quiet test after a stopping candle: dips under the last low on small volume and closes in its upper half."""
    hot = roll(((s.rvol >= 2.5) & s.fell).astype(float), 20, "max") == 1
    return ev(hot & (s.l < shift(s.l)) & (s.rvol <= .7) & (s.rng <= s.a) & ((s.c - s.l) / s.rng >= .5), False)


@rule("Q22", needs="volume hourly")
def _(s):
    got, va = [], value_areas(s)
    for d0, (i, j) in day_slices(s).items():
        if d0 - 1 in va:
            _p, low, top = va[d0 - 1]
            d = 1 if s.o[i] < low else -1 if s.o[i] > top else 0
            if d:
                back = (d * s.c[i:j] > d * (low if d == 1 else top))
                k = first(back & was(back))
                if k is not None:
                    got.append((i + k, d))
    return s.mark(got)


@rule("Q26", needs="taker")
def _(s):
    """Absorption: buyers take far more than usual and the candle still does not rise (and the mirror)."""
    x = (2 * s.tb - s.v) / np.maximum(s.v, 1e-12)
    z = (x - shift(roll(x, 100))) / shift(pd.Series(x).rolling(100).std(ddof=0).to_numpy())
    return ev((z <= -2) & (s.c >= s.o) & s.fell, (z >= 2) & (s.c <= s.o) & s.rose)


@rule("Q27", "state", needs="taker")
def _(s):
    x = roll(2 * s.tb - s.v, 24, "sum") / np.maximum(roll(s.v, 24, "sum"), 1e-12)
    return ev(x >= .05, x <= -.05)


# ---------------------------------------------------------------- N statistics

@rule("N01")
def _(s): return turn((s.c - s.sma(100)) / np.maximum(s.std(100), 1e-12), -2.5, 2.5)


@rule("N02")
def _(s):
    p = pd.Series(s.c / shift(s.c) - 1).rolling(250).rank(pct=True).to_numpy()
    return ev(p <= .01, p >= .99)


@rule("N03")
def _(s):
    d = np.diff(s.c, prepend=np.nan)
    dn, up = roll((d < 0).astype(float), 5, "sum") == 5, roll((d > 0).astype(float), 5, "sum") == 5
    return ev(dn & ~was(dn), up & ~was(up))


@rule("N04", "state")
def _(s):
    r = pd.Series(np.diff(np.log(s.c), prepend=np.nan))
    ac, last = r.rolling(100).corr(r.shift(1)).to_numpy(), np.sign(r.to_numpy())
    return np.where(np.abs(ac) >= .2, np.nan_to_num(last * np.sign(ac)), 0).astype(np.int8)


@rule("N05", "note")
def _(s):
    """Variance ratio over 200 candles: above 1.2 moves tend to go on, which is when trend rules have their best chance."""
    r = np.diff(np.log(s.c), prepend=np.nan)
    return (pd.Series(np.log(s.c) - np.log(shift(s.c, 10))).rolling(200).var().to_numpy() / (10 * pd.Series(r).rolling(200).var().to_numpy()) >= 1.2).astype(np.int8)


@rule("N06")
def _(s):
    r = np.diff(np.log(s.c), prepend=np.nan)
    z = ((r - shift(roll(r, 200))) / shift(pd.Series(r).rolling(200).std().to_numpy())).tolist()
    out, up, dn = np.zeros(s.n, np.int8), 0., 0.
    for i, x in enumerate(z):
        if x == x:
            up, dn = max(0., up + x - .5), max(0., dn - x - .5)
            if up > 8 or dn > 8:
                out[i], up, dn = (1 if up > dn else -1), 0., 0.
    return out


def btc_link(s):
    a, b = pd.Series(np.diff(np.log(s.c), prepend=np.nan)), pd.Series(np.diff(np.log(s.btc), prepend=np.nan))
    return a, b


@rule("N07", "note", needs="btc")
def _(s):
    a, b = btc_link(s)
    return (a.rolling(100).corr(b).to_numpy() >= .7).astype(np.int8)


@rule("N09", needs="btc")
def _(s):
    """BTC moved 2 of its usual moves over 3 candles and this coin, normally tied to it, less than a quarter of that."""
    a, b = btc_link(s)
    tie, beta = a.rolling(100).corr(b).to_numpy(), (a.rolling(100).cov(b) / b.rolling(100).var()).to_numpy()
    mb, ma, sd = b.rolling(3).sum().to_numpy(), a.rolling(3).sum().to_numpy(), b.rolling(100).std().to_numpy() * 3 ** .5
    late = (tie >= .6) & (np.sign(mb) * ma <= .25 * beta * np.abs(mb))
    return ev(late & (mb >= 2 * sd), late & (mb <= -2 * sd))


@rule("N11", "note")
def _(s):
    r = np.diff(np.log(s.c), prepend=np.nan)
    return (np.abs(r) >= 4 * shift(pd.Series(r).rolling(100).std().to_numpy())).astype(np.int8)


@rule("N13", "state")
def _(s):
    _v, slope, _sd, r2 = fit(s.c, 50)
    return ev((r2 >= .7) & (slope > 0), (r2 >= .7) & (slope < 0))


# ---------------------------------------------------------------- D time (UTC)

@rule("D01", needs="hourly")
def _(s):
    """Opening range of the New York day, 13:30 UTC in winter: the 13:00-14:00 UTC hour, broken by a close before 21:00."""
    got, hour, n = [], s.ts % DAY // HOUR, int(HOUR // s.step)
    for i in np.flatnonzero((hour == 13) & (s.ts % HOUR == 0)):
        top, low, a, b = s.h[i:i + n].max(), s.l[i:i + n].min(), i + n - 1, 7 * n
        hits = [(j, d) for d, x in ((1, top), (-1, low)) for j in [s.beyond(a, d, x, b)] if j]
        if hits and i + n <= s.n:
            got.append(min(hits))
    return s.mark(got)


@rule("D03", "state")
def _(s):
    t = s.ts.astype("datetime64[ms]")
    ahead = (t + np.timedelta64(DAY, "ms")).astype("datetime64[M]") != t.astype("datetime64[M]")  # the last day of the month
    dom = (t.astype("datetime64[D]") - t.astype("datetime64[M]").astype("datetime64[D]")).astype(int)
    return ev(ahead | (dom < 3), False)


@rule("D04", needs="hourly")
def _(s): return ev((s.ts + s.step) % DAY == 21 * HOUR, False)


@rule("D05", "note")
def _(s): return np.isin((s.day + 3) % 7, (5, 6)).astype(np.int8)


@rule("D07", "note")
def _(s):
    t = s.ts.astype("datetime64[ms]").astype("datetime64[D]")
    friday = (t.astype(int) + 3) % 7 == 4
    return (friday & ((t + np.timedelta64(7, "D")).astype("datetime64[M]") != t.astype("datetime64[M]"))).astype(np.int8)


# ---------------------------------------------------------------- F funding, X transforms, B strength against BTC

@rule("F01", needs="funding")
def _(s):
    up, dn = s.funding <= -.0005, s.funding >= .0005  # shorts crowded: up; longs crowded: down
    return ev(up & ~was(up), dn & ~was(dn))


rule("B05", "state", needs="btc")(lambda s: side(s.c / s.btc, roll(s.c / s.btc, 50)))


def boxes_(s, back):
    """Price in 1 % steps: the side of the last full step, turning only after `back` steps the other way (Renko 2, point and figure 3)."""
    x, out = (np.log(s.c) / np.log(1.01)).tolist(), np.zeros(s.n, np.int8)
    d, tip = 0, np.floor(x[0])
    for i, v in enumerate(x):
        if d >= 0 and v >= tip + 1:
            d, tip = 1, np.floor(v)
        elif d <= 0 and v <= tip - 1:
            d, tip = -1, np.ceil(v)
        elif d == 1 and v <= tip - back:
            d, tip = -1, np.ceil(v)
        elif d == -1 and v >= tip + back:
            d, tip = 1, np.floor(v)
        out[i] = d
    return out


rule("X01", "state")(lambda s: boxes_(s, 2))
rule("X02", "state")(lambda s: boxes_(s, 3))


@rule("X03", "state")
def _(s):
    lines, d, out = [float(s.c[0])], 0, np.zeros(s.n, np.int8)
    for i, v in enumerate(s.c.tolist()):
        last = lines[-4:]
        if v > max(last) and (d >= 0 or len(last) == 4):
            d = 1
            lines.append(v)
        elif v < min(last) and (d <= 0 or len(last) == 4):
            d = -1
            lines.append(v)
        out[i] = d
    return out


@rule("X05", "state")
def _(s):
    f = lambda u: side(u.c, u.sma(50))  # noqa: E731
    one, two, three = f(s), s.from_higher(4, f), s.from_higher(16, f)
    return ev((one == 1) & (two == 1) & (three == 1), (one == -1) & (two == -1) & (three == -1))


@rule("X07", "note")
def _(s): return ((dmi(s)[2] >= 25) & (chop(s) <= 50)).astype(np.int8)
