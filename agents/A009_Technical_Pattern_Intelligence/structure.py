"""Fair value gaps, swing points, trend and breakouts from finished candles. Marks and measures only, never advice.

Nothing here looks past the candle it is working on: every gap, swing and breakout carries the index at which it became
known. The chart and the backtest (research/fvg/study.py) both call this file, so the measured numbers describe what is
drawn. Definitions were fixed before testing: research/fvg/PREREGISTRATION.md.
"""
from __future__ import annotations

from bisect import bisect_right

import numpy as np

ATR_N = 14
SWING_K = 5          # candles on each side of a swing high or low
MIN_GAP_ATR = 0.25   # smaller gaps are noise
MAX_N = 200          # longest return horizon
REACT_N = 20         # candles watched after a touch or a breakout


def atr(h, l, c, n=ATR_N):
    prev = np.r_[c[0], c[:-1]]
    tr = np.maximum(h - l, np.maximum(np.abs(h - prev), np.abs(l - prev)))
    out = np.full(len(c), np.nan)
    if len(c) >= n:
        out[n - 1:] = np.convolve(tr, np.ones(n) / n, "valid")
    return out


def fvgs(h, l, c):
    """Three-candle gaps, known at the close of the third candle `i`. dir +1 bullish, -1 bearish."""
    a, out = atr(h, l, c), []
    for d, size in ((1, l[2:] - h[:-2]), (-1, l[:-2] - h[2:])):
        for j in np.flatnonzero((size > 0) & (size >= MIN_GAP_ATR * a[2:])):  # an unknown (NaN) ATR compares False
            i = int(j) + 2
            bottom, top = (h[i - 2], l[i]) if d == 1 else (h[i], l[i - 2])
            out.append({"i": i, "dir": d, "top": float(top), "bottom": float(bottom), "atr": float(a[i])})
    return sorted(out, key=lambda g: g["i"])


def swings(h, l, k=SWING_K):
    out = []
    for s in range(k, len(h) - k):
        if h[s] > h[s - k:s].max() and h[s] >= h[s + 1:s + k + 1].max():
            out.append({"i": s, "kind": "H", "price": float(h[s]), "known": s + k})
        if l[s] < l[s - k:s].min() and l[s] <= l[s + 1:s + k + 1].min():
            out.append({"i": s, "kind": "L", "price": float(l[s]), "known": s + k})
    return out


def trend(h, l):
    """Per candle: +1 up (higher high and higher low), -1 down (both lower), 0 sideways."""
    events, e, last = swings(h, l), 0, {"H": [], "L": []}
    out = np.zeros(len(h), int)
    for t in range(len(h)):
        while e < len(events) and events[e]["known"] <= t:
            kind = events[e]["kind"]
            last[kind] = (last[kind] + [events[e]["price"]])[-2:]
            e += 1
        highs, lows = last["H"], last["L"]
        if len(highs) == 2 and len(lows) == 2:
            out[t] = 1 if highs[1] > highs[0] and lows[1] > lows[0] else -1 if highs[1] < highs[0] and lows[1] < lows[0] else 0
    return out


def breakouts(h, l, c):
    """The first CLOSE beyond the latest known swing level; a wick does not count and a level breaks once."""
    a, known, out = atr(h, l, c), {}, []
    for w in swings(h, l):
        known.setdefault(w["known"], []).append(w)
    level = {1: None, -1: None}  # latest unbroken swing high (+1) and swing low (-1)
    for t in range(len(c)):
        for w in known.get(t, []):
            level[1 if w["kind"] == "H" else -1] = w
        for d, w in level.items():
            if w is not None and d * (c[t] - w["price"]) > 0 and not np.isnan(a[t]):
                out.append({"i": t, "dir": d, "level": w["price"], "from": w["i"], "atr": float(a[t])})
                level[d] = None
    return out


def _frame(h, l, c, d, top, bottom):
    """A bearish zone is a bullish one upside down, so every measure is written once."""
    return (h, l, c, top, bottom) if d == 1 else (-l, -h, -c, -bottom, -top)


def _first(mask):
    """Position (from 0) of the first True, else None."""
    if not mask.size:
        return None
    i = int(mask.argmax())
    return i if mask[i] else None


def _reach(lo, top, bottom):
    """Candles (counted from 1) until price enters the zone, reaches its middle and its far edge."""
    hits = {"touch": _first(lo <= top), "half": _first(lo <= (top + bottom) / 2), "full": _first(lo <= bottom)}
    return {k: None if v is None else v + 1 for k, v in hits.items()}


def outcome(h, l, c, i, d, top, bottom, a):
    """What happened after a zone (or a level: top == bottom) that was known at candle `i`, with ATR `a` then.

    react: after a touch, "bounce" (1 ATR away from the near edge), "break" (close beyond the far edge) or "none".
    follow: for a breakout, "went" (1 ATR beyond its close), "failed" (closed back through the level) or "none".
    None means the data ended before it was decided.
    """
    end = i + MAX_N + REACT_N + 2
    hi, lo, cl, top, bottom = _frame(h[i:end], l[i:end], c[i:end], d, top, bottom)
    start = cl[0]
    hi, lo, cl = hi[1:], lo[1:], cl[1:]
    out = _reach(lo[:MAX_N], top, bottom)
    out["react"] = None
    if out["touch"]:
        j = out["touch"] - 1
        broke = _first(cl[j:j + REACT_N + 1] < bottom)
        bounced = _first(hi[j + 1:j + REACT_N + 1] >= top + a)  # the touch candle's own high may be from before the touch
        if broke is not None and (bounced is None or broke <= bounced + 1):
            out["react"] = "break"
        elif bounced is not None:
            out["react"] = "bounce"
        elif len(cl) - j > REACT_N:
            out["react"] = "none"
    went, failed = _first(hi[:REACT_N] >= start + a), _first(cl[:REACT_N] < top)
    if failed is not None and (went is None or failed <= went):
        out["follow"] = "failed"
    elif went is not None:
        out["follow"] = "went"
    else:
        out["follow"] = "none" if len(cl) >= REACT_N else None
    return out


def in_fib_band(h, l, gap, sw):
    """Does the gap overlap the 50-61.8 % retracement of the leg it was made in? None when there is no leg yet."""
    d, i = gap["dir"], gap["i"]
    pos = bisect_right(sw, i, key=lambda w: w["known"])
    while pos and sw[pos - 1]["kind"] != ("L" if d == 1 else "H"):
        pos -= 1
    if not pos:
        return None
    w = sw[pos - 1]
    end = h[w["i"]:i + 1].max() if d == 1 else l[w["i"]:i + 1].min()
    size = end - w["price"]  # negative for a falling leg, which makes the two lines below right for both
    if d * size <= 0:
        return None
    band_lo, band_hi = sorted((end - 0.5 * size, end - 0.618 * size))
    return bool(gap["bottom"] <= band_hi and gap["top"] >= band_lo)


def analyse(candles):
    """What the chart draws. `candles` are finished candles [open_time_ms, open, high, low, close, volume]."""
    a = np.array([r[:6] for r in candles], dtype=float)
    h, l, c = a[:, 2], a[:, 3], a[:, 4]
    sw, previous = swings(h, l), {}
    for w in sw:
        before = previous.get(w["kind"])
        w["label"] = w["kind"] if before is None else ("H" if w["price"] > before else "L") + w["kind"]  # HH LH HL LL
        previous[w["kind"]] = w["price"]
    zones = []
    for g in fvgs(h, l, c):
        i = g["i"]
        _, lo, _, top, bottom = _frame(h[i + 1:], l[i + 1:], c[i + 1:], g["dir"], g["top"], g["bottom"])
        r = _reach(lo, top, bottom)  # the whole rest of the chart, not only MAX_N
        state = "filled" if r["full"] else "half" if r["half"] else "touched" if r["touch"] else "open"
        zones.append({**g, "state": state, "touched_i": i + r["touch"] if r["touch"] else None,
                      "filled_i": i + r["full"] if r["full"] else None, "fib": in_fib_band(h, l, g, sw)})
    now = int(trend(h, l)[-1])
    fib = None
    leg = next((w for w in reversed(sw) if w["kind"] == ("L" if now == 1 else "H")), None) if now else None
    if leg:
        j = leg["i"] + int((h if now == 1 else -l)[leg["i"]:].argmax())
        end = float(h[j] if now == 1 else l[j])
        fib = {"from_i": leg["i"], "from": leg["price"], "to_i": j, "to": end,
               "r50": end - 0.5 * (end - leg["price"]), "r618": end - 0.618 * (end - leg["price"])}
    return {"trend": {1: "up", -1: "down", 0: "sideways"}[now], "swings": sw, "zones": zones,
            "breakouts": breakouts(h, l, c), "fib": fib}
