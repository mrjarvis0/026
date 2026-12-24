"""What came after the day-trader skill's chart setups on crypto. Rules in PREREGISTRATION.md.
python research/setups/study.py crypto|stock|fx"""
import json
import sys
from pathlib import Path

import numpy as np

HERE, DATA = Path(__file__).resolve().parent, Path(__file__).resolve().parents[2] / "data" / "research"
DAY = 86400000
FEES, AHEAD = {"crypto": 0.002, "stock": 0.0005, "fx": 0.0002}, {"crypto": (1, 7), "stock": (1, 5), "fx": (1, 5)}


def rsi(c, n=14):
    d, out = np.diff(c), np.full(len(c), np.nan)
    if len(d) < n:
        return out
    up, dn = np.maximum(d, 0), np.maximum(-d, 0)
    a, b = up[:n].mean(), dn[:n].mean()
    out[n] = 100 - 100 / (1 + a / b) if b else 100
    for i in range(n, len(d)):
        a, b = (a * (n - 1) + up[i]) / n, (b * (n - 1) + dn[i]) / n
        out[i + 1] = 100 - 100 / (1 + a / b) if b else 100
    return out


def rules(c):
    """{name: (direction, bool per day)} from daily closes; day i uses closes up to i only."""
    n, out = len(c), {}
    f = {k: np.zeros(n, bool) for k in ("breakout", "breakdown", "bull_flag", "bear_flag", "reclaim", "lose", "oversold", "overbought", "bounce", "fade")}
    r = rsi(c)
    for i in range(20, n):
        w, last5, before = c[i - 20:i], c[i - 4:i + 1], c[i - 5] / c[i - 15] - 1
        f["breakout"][i], f["breakdown"][i] = c[i] > w.max(), c[i] < w.min()
        tight = last5.max() / last5.min() - 1 <= 0.05
        f["bull_flag"][i], f["bear_flag"][i] = tight and before > 0.10, tight and before < -0.10
        m0, m1 = c[i - 20:i].mean(), c[i - 19:i + 1].mean()
        f["reclaim"][i], f["lose"][i] = c[i - 1] < m0 and c[i] > m1, c[i - 1] > m0 and c[i] < m1
        f["oversold"][i], f["overbought"][i] = r[i] < 30, r[i] > 70
        f["bounce"][i], f["fade"][i] = r[i - 1] < 30 and c[i] > c[i - 1], r[i - 1] > 70 and c[i] < c[i - 1]
    for k, v in f.items():
        out[k] = (1 if k in ("breakout", "bull_flag", "reclaim", "oversold", "bounce") else -1, v)
    return out


def hours(x, n):
    """[symbol-day, candle of the day, (high, low, close)] and the day of each row; days without all n candles are left out."""
    day = (x[:, 0] // DAY).astype(int)
    u, first, count = np.unique(day, return_index=True, return_counts=True)
    keep = count == n
    return u[keep], np.stack([x[i:i + n, 2:5] for i in first[keep]]) if keep.any() else np.empty((0, n, 3))


def load(market):
    """[(daily closes {symbol: (day numbers, closes)}, opening-range days {symbol: (days, bars)})], one entry for each group that is compared with itself."""
    if market == "crypto":
        day, bars = {}, {}
        for p in sorted((DATA / "green_run").glob("*.npz")):
            x = np.load(p)["x"]
            if len(x) >= 400 * 96:
                bars[p.stem] = hours(x, 96)
                day[p.stem] = (bars[p.stem][0], bars[p.stem][1][:, -1, 2])
        return [(day, bars)]
    groups = {}
    for p in sorted((DATA / "yahoo").glob(f"{market}-*-1d.npz")):
        name = p.stem[len(market) + 1:-3]
        x, h = np.load(p)["x"], np.load(p.with_name(p.name.replace("-1d", "-60m")))["x"]
        g = groups.setdefault(name.endswith(".NS"), ({}, {}))
        d = ((x[:, 0] + 2 * 3600000) // DAY).astype(int)  # a currency day opens at 23:00 or 00:00 UTC
        last = np.r_[np.diff(d) > 0, True]
        g[0][name] = (d[last], x[last, 4])
        if market == "stock":
            g[1][name] = hours(h, 7)
    return list(groups.values())


def main(market):
    fee, ahead, first = FEES[market], AHEAD[market], 4 if market == "crypto" else 1
    found = {}  # (name, ahead) -> [days, results]

    def add(name, h, days, r):
        ok = np.isfinite(r)
        f = found.setdefault((name, h), [[], []])
        f[0].append(days[ok]); f[1].append(r[ok])

    groups = load(market)
    for daily, bars in groups:
        days = np.unique(np.concatenate([d for d, _ in daily.values()]))
        close = np.full((len(daily), len(days)), np.nan)
        for j, (d, c) in enumerate(daily.values()):
            close[j, np.searchsorted(days, d)] = c
        extra = {}
        for h in ahead:
            r = np.c_[close[:, h:] / close[:, :-h] - 1, np.full((len(close), h), np.nan)]
            extra[h] = r - (np.nanmean(r, 1, keepdims=True) if market == "fx" else np.nanmean(r, 0))
        for j in range(len(close)):
            good = np.flatnonzero(np.isfinite(close[j]))
            cut = np.flatnonzero(np.diff(good) > 1)  # a missing day: the rules run on the longest tail without one
            good = good[cut[-1] + 1:] if len(cut) and market == "crypto" else good
            if len(good) < 60:
                continue
            for k, (sign, on) in rules(close[j][good]).items():
                for h in ahead:
                    add(k, f"{h}d", days[good[on]], sign * extra[h][j, good[on]])
        if bars:
            n = next(iter(bars.values()))[1].shape[1]
            all_days = np.unique(np.concatenate([d for d, _ in bars.values()]))
            box = np.full((len(bars), len(all_days), n, 3), np.nan, np.float32)
            for j, (d, b) in enumerate(bars.values()):
                box[j, np.searchsorted(all_days, d)] = b
            c = box[..., 2]
            rest = c[:, :, -1:] / c - 1  # from every candle to the last one of the day
            avg = np.nanmean(rest, 0)
            for k, sign in (("day_range_up", 1), ("day_range_down", -1)):
                beyond = c > box[:, :, :first, 0].max(2)[..., None] if sign > 0 else c < box[:, :, :first, 1].min(2)[..., None]
                beyond[:, :, :first] = beyond[:, :, -1:] = False
                at, (js, ds) = beyond.argmax(2), np.nonzero(beyond.any(2))
                add(k, "end of day", all_days[ds], sign * (rest[js, ds, at[js, ds]] - avg[ds, at[js, ds]]))
    rng, res, tests = np.random.default_rng(19), {}, len(found)
    tail = 100 * 0.05 / tests / 2
    for (name, h), (d, r) in found.items():
        d, r = np.concatenate(d), np.concatenate(r).astype(float)
        u, inv = np.unique((d + 3) // 7, return_inverse=True)  # whole weeks are drawn: prices move together
        s, k = np.bincount(inv, r), np.bincount(inv)
        i = rng.integers(0, len(u), (4000, len(u)))
        lo, hi = np.percentile(s[i].sum(1) / k[i].sum(1), [tail, 100 - tail])
        res[f"{name}|{h}"] = {"n": len(r), "weeks": len(u), **{a: round(100 * float(v), 2) for a, v in (("extra_pct", r.mean()), ("low", lo), ("high", hi), ("after_fee_pct", r.mean() - fee))},
                              "beat_pct": round(100 * float((r > 0).mean()), 1), "passes": bool(lo - fee > 0)}
    out = {"market": market, "symbols": sum(len(g[0]) for g in groups), "from_day": int(min(d.min() for g in groups for d, _ in g[0].values())),
           "to_day": int(max(d.max() for g in groups for d, _ in g[0].values())), "fee_pct": round(100 * fee, 3), "tests": tests, "results": res}
    (HERE / f"results_{market}.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(market, out["symbols"], "symbols", out["to_day"] - out["from_day"], "days", tests, "tests")
    for k, v in res.items():
        print(f"{k:27} n={v['n']:6} extra {v['extra_pct']:+.2f}% [{v['low']:+.2f}, {v['high']:+.2f}] beat {v['beat_pct']}% passes={v['passes']}")


if __name__ == "__main__":
    main(sys.argv[1])
