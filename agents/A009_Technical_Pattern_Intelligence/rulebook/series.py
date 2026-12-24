"""One coin on one timeframe, with everything the rules share, worked out once. Finished candles only.

Nothing here or in the rule files may use a later candle: tests/test_a009_rulebook.py cuts the chart at several places and
checks that every rule says the same up to there.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .. import liquidity, structure

DAY, HOUR = 86_400_000, 3_600_000
RULES: dict[str, "Rule"] = {}


class Rule:
    """kind: "event" (speaks on one candle, +1 up, -1 down), "state" (holds a side) or "note" (1 = active, no side)."""

    def __init__(self, rid, kind, needs, fn):
        self.id, self.kind, self.needs, self.fn = rid, kind, needs, fn


def rule(rid, kind="event", needs=""):
    """needs: space-separated extra data ("volume taker btc funding hourly daily"); without it the rule stays silent."""
    def add(fn):
        assert rid not in RULES, rid
        RULES[rid] = Rule(rid, kind, tuple(needs.split()), fn)
        return fn
    return add


# ---------------------------------------------------------------- small vector helpers (all look back only)

def roll(x, n, how="mean"):
    return np.array(getattr(pd.Series(x).rolling(n), how)())


def ema(x, n=None, alpha=None):
    return np.array(pd.Series(x).ewm(alpha=alpha or 2 / (n + 1), adjust=False, ignore_na=True).mean())


def shift(x, k=1):
    out = np.full(len(x), np.nan)
    if k < len(x):
        out[k:] = x[:len(x) - k]
    return out


def was(mask, k=1):
    out = np.zeros(len(mask), bool)
    if k < len(mask):
        out[k:] = mask[:len(mask) - k]
    return out


def ev(up, down):
    return np.where(up, 1, np.where(down, -1, 0)).astype(np.int8)


def cross(a, b):
    b = np.broadcast_to(b, a.shape).astype(float)
    pa, pb = shift(a), shift(b)
    with np.errstate(invalid="ignore"):
        return ev((a > b) & (pa <= pb), (a < b) & (pa >= pb))


def side(a, b=0.0):
    with np.errstate(invalid="ignore"):
        return ev(a > b, a < b)


def hold(events):
    """An event series as a state: the last side spoken stays."""
    e = pd.Series(np.where(events == 0, np.nan, events)).ffill().fillna(0)
    return e.to_numpy().astype(np.int8)


def first(mask):
    k = int(mask.argmax()) if mask.size else 0
    return k if mask.size and mask[k] else None


class Series:
    """candles: rows [open ms, open, high, low, close, volume, taker buy volume]; the last two columns may be missing."""

    def __init__(self, candles, btc=None, funding=None):
        x = np.asarray(candles, dtype=float)
        self.ts, (self.o, self.h, self.l, self.c), self.n = x[:, 0].astype(np.int64), x[:, 1:5].T, len(x)
        self.v = x[:, 5] if x.shape[1] > 5 and (x[:, 5] > 0).any() else None
        self.tb = x[:, 6] if x.shape[1] > 6 and self.v is not None else None
        self.btc, self.funding = btc, funding   # arrays as long as this one: BTC's close, and the last funding rate paid
        self.step = int(np.diff(self.ts).min()) if self.n > 1 else HOUR
        self._memo = {}

    def has(self, need):
        return {"volume": self.v is not None, "taker": self.tb is not None, "btc": self.btc is not None, "funding": self.funding is not None,
                "hourly": self.step <= HOUR, "intraday": self.step < DAY, "daily": self.step == DAY}[need]

    def get(self, key, fn):
        if key not in self._memo:
            self._memo[key] = fn()
        return self._memo[key]

    # candles
    @property
    def a(self): return self.get("atr", lambda: structure.atr(self.h, self.l, self.c))
    @property
    def rng(self): return self.get("rng", lambda: np.maximum(self.h - self.l, 1e-12))
    @property
    def body(self): return self.get("body", lambda: self.c - self.o)
    @property
    def size(self): return np.abs(self.body)
    @property
    def uw(self): return self.h - np.maximum(self.o, self.c)
    @property
    def lw(self): return np.minimum(self.o, self.c) - self.l
    @property
    def usual(self): return self.get("usual", lambda: shift(roll(self.size, 20)))
    @property
    def big(self): return self.get("big", lambda: self.size >= 1.5 * self.usual)
    @property
    def small(self): return self.get("small", lambda: self.size <= .5 * self.usual)
    @property
    def fell(self): return self.get("fell", lambda: roll(self.h, 10, "max") - self.c >= 2 * self.a)
    @property
    def rose(self): return self.get("rose", lambda: self.c - roll(self.l, 10, "min") >= 2 * self.a)
    @property
    def rvol(self): return self.get("rvol", lambda: self.v / np.maximum(shift(roll(self.v, 20)), 1e-12))
    @property
    def tr(self): return self.get("tr", lambda: np.maximum(self.h, np.r_[self.c[0], self.c[:-1]]) - np.minimum(self.l, np.r_[self.c[0], self.c[:-1]]))

    def sma(self, n): return self.get(("sma", n), lambda: roll(self.c, n))
    def ema(self, n): return self.get(("ema", n), lambda: ema(self.c, n))
    def std(self, n): return self.get(("std", n), lambda: pd.Series(self.c).rolling(n).std(ddof=0).to_numpy())
    def hh(self, n, back=1): return self.get(("hh", n, back), lambda: shift(roll(self.h, n, "max"), back) if back else roll(self.h, n, "max"))
    def ll(self, n, back=1): return self.get(("ll", n, back), lambda: shift(roll(self.l, n, "min"), back) if back else roll(self.l, n, "min"))

    def rsi(self, n=14, x=None):
        def make():
            d = np.diff(self.c if x is None else x, prepend=np.nan)
            up, dn = ema(np.where(d > 0, d, np.where(np.isnan(d), np.nan, 0.)), alpha=1 / n), ema(np.where(d < 0, -d, np.where(np.isnan(d), np.nan, 0.)), alpha=1 / n)
            out = 100 * up / np.maximum(up + dn, 1e-12)
            out[:n] = np.nan
            return out
        return self.get(("rsi", n), make) if x is None else make()

    def stoch(self, n=14):
        return self.get(("k", n), lambda: 100 * (self.c - self.ll(n, 0)) / np.maximum(self.hh(n, 0) - self.ll(n, 0), 1e-12))

    # structure
    def swings(self, k=structure.SWING_K): return self.get(("sw", k), lambda: structure.swings(self.h, self.l, k))
    @property
    def trend(self): return self.get("trend", lambda: structure.trend(self.h, self.l))
    @property
    def gaps(self): return self.get("gaps", lambda: structure.fvgs(self.h, self.l, self.c))
    @property
    def levels(self): return self.get("levels", lambda: liquidity.levels(self.ts, self.h, self.l, self.c))
    @property
    def fast(self): return self.get("ctx", lambda: liquidity.context(self.o, self.h, self.l, self.c))[1]

    def breaks(self, k=structure.SWING_K):
        """(candle, side, level, candle of the swing): the first close beyond the latest known swing; a level breaks once."""
        def make():
            out, level, known = [], {1: None, -1: None}, {}
            for w in self.swings(k):
                known.setdefault(w["known"], []).append(w)
            c = self.c.tolist()
            for t in range(self.n):
                for w in known.get(t, ()):
                    level[1 if w["kind"] == "H" else -1] = w
                for d in (1, -1):
                    w = level[d]
                    if w is not None and d * (c[t] - w["price"]) > 0:
                        out.append((t, d, w["price"], w["i"]))
                        level[d] = None
            return out
        return self.get(("br", k), make)

    @property
    def pivots(self):
        """(candle at which it became known, the last pivots then as (i, kind, price)): highs and lows in turn. A higher high
        without a low between replaces the last one, from that candle on."""
        def make():
            out, run = [], []
            for w in sorted(self.swings(), key=lambda w: (w["known"], w["i"])):
                p = (w["i"], w["kind"], w["price"])
                if run and run[-1][1] == p[1]:
                    if (p[2] > run[-1][2]) != (p[1] == "H"):
                        continue
                    run = [*run[:-1], p]
                else:
                    run = [*run[-7:], p]
                out.append((w["known"], tuple(run)))
            return out
        return self.get("piv", make)

    def higher(self, k):
        """The same coin on candles k times as long, and for each candle here the last higher candle already finished (-1 = none)."""
        def make():
            key = self.ts // (self.step * k)
            start = np.flatnonzero(np.r_[True, key[1:] != key[:-1]])
            end = np.r_[start[1:], self.n]
            full = end - start == k
            if full.sum() < 60:
                return None, np.full(self.n, -1)
            rows = np.c_[key[start] * self.step * k, self.o[start], np.maximum.reduceat(self.h, start), np.minimum.reduceat(self.l, start), self.c[end - 1]][full]
            at = np.full(self.n, -1)
            at[end[full] - 1] = np.arange(full.sum())
            return Series(rows), np.maximum.accumulate(at)
        return self.get(("up", k), make)

    def from_higher(self, k, fn):
        up, at = self.higher(k)
        out = np.zeros(self.n, np.int8)
        if up is not None:
            out[at >= 0] = np.asarray(fn(up))[at[at >= 0]]
        return out

    # periods (UTC)
    @property
    def day(self): return self.ts // DAY

    def prior_day(self):
        """For each candle the high, low and close of the finished day before it (nan when that day is not complete)."""
        def make():
            if self.step >= DAY:
                return shift(self.h), shift(self.l), shift(self.c), self.o
            day, size = self.day, DAY // self.step
            start = np.flatnonzero(np.r_[True, day[1:] != day[:-1]])
            end = np.r_[start[1:], self.n]
            full, which = end - start == size, np.searchsorted(start, np.arange(self.n), "right") - 1
            ok = np.r_[False, full[:-1] & (day[start[1:]] - day[start[:-1]] == 1)] if len(start) > 1 else np.array([False])
            put = lambda x: np.where(ok, np.r_[np.nan, x[:-1]], np.nan)[which]  # noqa: E731
            return (put(np.maximum.reduceat(self.h, start)), put(np.minimum.reduceat(self.l, start)), put(self.c[end - 1]), self.o[start][which])
        return self.get("pday", make)

    # turning lists into arrays
    def mark(self, items):
        out = np.zeros(self.n, np.int8)
        for i, d in items:
            if i < self.n:
                out[i] = d
        return out

    def touch(self, zones, wait=200):
        """First return to each zone (known at, side, top, bottom): (candle, side) when that candle does not close beyond the far edge."""
        for i, d, top, bottom in zones:
            near, far = (top, bottom) if d == 1 else (bottom, top)
            k = first((self.l if d == 1 else self.h)[i + 1:i + 1 + wait] * d <= near * d)
            if k is not None and d * self.c[i + 1 + k] > d * far:
                yield i + 1 + k, d

    def beyond(self, t, d, level, wait=40, cancel=None):
        """The first close beyond `level` (a price, or a line as (i, price, price per candle)) after `t`, unless a close beyond `cancel` came first."""
        seg = d * self.c[t + 1:t + 1 + wait]
        if isinstance(level, tuple):
            level = level[1] + level[2] * (np.arange(t + 1, t + 1 + len(seg)) - level[0])
        k = first(seg > d * level)
        if k is None or (cancel is not None and (d * self.c[t + 1:t + 1 + k] < d * cancel).any()):
            return None
        return t + 1 + k
