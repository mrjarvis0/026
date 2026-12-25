"""Does anything different follow when a coin is crowded against its own past? Rules: PLAN.md.

    python research/positioning/study.py [folder with the rule exam's candles]            writes results.json
    python research/positioning/study.py [folder with the rule exam's candles] second     the one confirmation -> second.json
    python research/positioning/study.py [folder with the rule exam's candles] plain      the same in plain numbers -> plain.json
"""
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from agents.A005_Market_Data_Intelligence.core import crowding as live  # noqa: E402

HOUR, DAY = 3_600_000, 86_400_000
START, MIDDLE = 1_734_912_000_000, 1_766_448_000_000  # 2024-12-23, 2025-12-23 UTC
LEVEL = 0.05 / 12
FEE = 0.10  # percent, in and out
METRICS = {"funding": (live.FUNDING_DAYS, live.MIN_FUNDING_DAYS), "oi_change": (live.STATS_DAYS, live.MIN_STATS_DAYS),
           "long_short": (live.STATS_DAYS, live.MIN_STATS_DAYS)}


def states(t: np.ndarray, v: np.ndarray, days: int, min_days: int) -> np.ndarray:
    """1 = high, -1 = low, 0 = usual, 9 = unknown, for every value against the `days` before it (= live._judge)."""
    out, first = np.full(len(t), 9), np.searchsorted(t, t - days * DAY)
    for i in range(len(t)):
        past = v[first[i]:i]
        if len(past) and t[i] - t[first[i]] >= min_days * DAY and v[i] == v[i]:
            n = len(past) * live.EXTREME_PCT / 100
            out[i] = 1 if (past < v[i]).sum() >= n else -1 if (past > v[i]).sum() >= n else 0
    return out


def entries(t: np.ndarray, s: np.ndarray, side: int) -> np.ndarray:
    """Times the state was entered; the same state again only after 24 h."""
    out, last = [], -DAY
    for i in range(1, len(t)):
        if s[i] == side and s[i - 1] != side and t[i] - last >= DAY:
            out.append(t[i])
            last = t[i]
    return np.array(out, dtype=np.int64)


class Coin:
    """Hourly outcomes on a full clock: nan where a candle is missing."""

    def __init__(self, x: np.ndarray, clock: np.ndarray):
        at = ((x[:, 0] - clock[0]) // HOUR).astype(int)
        ok = (at >= 0) & (at < len(clock))
        o, h, lo = (np.full(len(clock), np.nan) for _ in range(3))
        o[at[ok]], h[at[ok]], lo[at[ok]] = x[ok, 1], x[ok, 2], x[ok, 3]
        self.ret = np.full(len(clock), np.nan)
        self.ret[:-24] = (o[24:] / o[:-24] - 1) * 100
        known = np.abs(np.r_[np.full(24, np.nan), self.ret[:-24]])  # the 24 h that ended at this open
        usual = rolling(known, 720)
        self.size = np.abs(self.ret) / usual
        wins = np.lib.stride_tricks.sliding_window_view
        rng = np.full(len(clock), np.nan)
        rng[24:] = wins(h, 24)[:-1].max(1) / wins(lo, 24)[:-1].min(1) - 1
        good = np.isfinite(rng) & np.isfinite(self.size)
        self.expected = np.full(len(clock), np.nan)
        if good.sum() > 500:
            fifth = np.searchsorted(np.quantile(rng[good], [.2, .4, .6, .8]), rng)
            for k in range(5):
                pick = good & (fifth == k)
                self.expected[pick] = self.size[pick].mean()


def rolling(x: np.ndarray, n: int) -> np.ndarray:
    """Mean of the last n values, at least two thirds of them known."""
    ok = np.isfinite(x)
    a, b = np.cumsum(np.r_[0, np.where(ok, x, 0)]), np.cumsum(np.r_[0, ok])
    out = np.full(len(x), np.nan)
    have = b[n:] - b[:-n]
    out[n - 1:] = np.where(have >= n * 2 / 3, (a[n:] - a[:-n]) / np.maximum(have, 1), np.nan)
    return out


def interval(values: np.ndarray, weeks: np.ndarray, rng, draws: int = 5000, level: float = LEVEL) -> tuple[float, float]:
    """Interval of the mean, resampling whole weeks: events of one week are one story, not many."""
    _, w = np.unique(weeks, return_inverse=True)
    total, count = np.bincount(w, values), np.bincount(w)
    pick = rng.integers(0, len(count), (draws, len(count)))
    means = total[pick].sum(1) / count[pick].sum(1)
    return tuple(np.quantile(means, [level / 2, 1 - level / 2]))


def judge(rows: np.ndarray, rng, draws: int = 5000) -> dict:
    """rows: (time, size less expected, size, side, up). The verdicts of PLAN.md."""
    out = {"events": len(rows), "weeks": len(np.unique(rows[:, 0] // (7 * DAY)))}
    if len(rows) < 100 or out["weeks"] < 30:
        return {**out, "verdict": "too few"}
    weeks, early = rows[:, 0] // (7 * DAY), rows[:, 0] < MIDDLE
    for name, col, bar in (("size", 1, 0.0), ("side", 3, FEE)):
        lo, hi = interval(rows[:, col], weeks, rng, draws)
        years = [float(rows[p, col].mean()) if p.any() else 0.0 for p in (early, ~early)]
        mean = float(rows[:, col].mean())
        out[name] = {"mean": mean, "low": float(lo), "high": float(hi), "years": years,
                     "proven": bool((lo > 0 or hi < 0) and years[0] * years[1] > 0 and abs(mean) > bar)}
    out["times_usual"], out["up_share"] = float(rows[:, 2].mean()), float(rows[:, 4].mean())
    return out


def load(candles: Path, folder: str = "positioning"):
    clock = np.arange(START, START + 731 * DAY, HOUR)
    files = [p for p in sorted(candles.glob("*.npz")) if not p.stem.endswith("-funding")]
    coins = {p.stem: Coin(np.load(p)["x"], clock) for p in files}
    ret = np.array([c.ret for c in coins.values()])
    known = np.isfinite(ret)
    market = np.where(known.any(0), np.where(known, ret, 0).sum(0) / np.maximum(known.sum(0), 1), np.nan)
    series = {m: {} for m in METRICS}
    for name in coins:
        f = candles / f"{name}-funding.npz"
        if f.exists():
            x = np.load(f)["x"]
            series["funding"][name] = np.array(live.per_8h([(int(t), r) for t, r in x]))
    for p in sorted((ROOT / "data" / "research" / folder).glob("*.npz")):
        x, name = np.load(p)["x"], p.stem + "USDT"
        oi = [(int(t), v) for t, v, _ in x if v == v and v > 0]
        series["oi_change"][name] = np.array(live.change_24h(oi))
        series["long_short"][name] = x[np.isfinite(x[:, 2])][:, [0, 2]]
    return clock, coins, market, series


def outcomes(times: np.ndarray, coin: Coin, market: np.ndarray, clock: np.ndarray) -> np.ndarray:
    at = (times - clock[0]) // HOUR + 1  # the next full hour: the value is published some minutes late
    at = at[(at >= 0) & (at < len(clock))]
    rows = np.c_[clock[at], coin.size[at] - coin.expected[at], coin.size[at], coin.ret[at] - market[at], coin.ret[at] > 0]
    return rows[np.isfinite(rows).all(1)]


def confirm(candles: Path) -> None:
    """PLAN.md, second part: open interest jump -> bigger move, on coins the first run did not have."""
    clock, coins, market, series = load(candles, "positioning_second")
    rng, rows, each = np.random.default_rng(27), [], {}
    for name, x in series["oi_change"].items():
        t = x[:, 0].astype(np.int64)
        got = outcomes(entries(t, states(t, x[:, 1], *METRICS["oi_change"]), 1), coins[name], market, clock)
        rows.append(got)
        each[name] = round(float(got[:, 1].mean()), 3)
    rows = np.concatenate(rows)
    lo, hi = interval(rows[:, 1], rows[:, 0] // (7 * DAY), rng, level=0.05)
    years = [float(rows[p, 1].mean()) for p in (rows[:, 0] < MIDDLE, rows[:, 0] >= MIDDLE)]
    out = {"events": len(rows), "coins": each, "mean": float(rows[:, 1].mean()), "low": float(lo), "high": float(hi), "years": years,
           "times_usual": float(rows[:, 2].mean()), "side": float(rows[:, 3].mean()), "confirmed": bool(lo > 0 and min(years) > 0)}
    (Path(__file__).parent / "second.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps(out, indent=1))


def plain_words(candles: Path) -> None:
    """In plain numbers, all 24 coins, described after the verdict: how often is the next day a big one?"""
    out = {}
    for folder in ("positioning", "positioning_second"):
        clock, coins, market, series = load(candles, folder)
        after, every = [], []
        for name, x in series["oi_change"].items():
            t = x[:, 0].astype(np.int64)
            after.append(outcomes(entries(t, states(t, x[:, 1], *METRICS["oi_change"]), 1), coins[name], market, clock)[:, 2])
            size = coins[name].size
            every.append(size[np.isfinite(size)])
        a, e = np.concatenate(after), np.concatenate(every)
        out[folder] = {f"over_{k}x": [round(float((a > k).mean()), 3), round(float((e > k).mean()), 3)] for k in (1, 2, 3)}
        out[folder]["mean"] = [round(float(a.mean()), 3), round(float(e.mean()), 3)]
    (Path(__file__).parent / "plain.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print("share of days bigger than k usual days: [after a jump, any hour]")
    print(json.dumps(out, indent=1))


def main() -> None:
    candles = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "data" / "research" / "rules"
    if sys.argv[2:] == ["second"]:
        return confirm(candles)
    if sys.argv[2:] == ["plain"]:
        return plain_words(candles)
    clock, coins, market, series = load(candles)
    rng, out, placebo = np.random.default_rng(26), {}, []
    for metric, (days, least) in METRICS.items():
        known = {n: (x[:, 0].astype(np.int64), x[:, 1]) for n, x in series[metric].items() if len(x)}
        got = {n: states(t, v, days, least) for n, (t, v) in known.items()}
        for side, word in ((1, "high"), (-1, "low")):
            events = {n: entries(known[n][0], got[n], side) for n in known}
            rows = np.concatenate([outcomes(e, coins[n], market, clock) for n, e in events.items() if len(e)])
            coin_days = sum((s != 9).sum() * np.median(np.diff(known[n][0])) / DAY for n, s in got.items())
            row = {**judge(rows, rng), "coins": len(known), "per_coin_month": round(len(rows) / coin_days * 30, 2)}
            out[f"{metric}_{word}"] = row
            # the same events moved by a random number of days, all coins together: nothing can follow those
            for _ in range(40):
                shift = int(rng.integers(20, 700)) * DAY
                moved = np.concatenate([outcomes((e - START + shift) % (730 * DAY) + START, coins[n], market, clock)
                                        for n, e in events.items() if len(e)])
                p = judge(moved, rng, 800)
                placebo += [p[k]["proven"] for k in ("size", "side") if k in p]
            print(metric, word, json.dumps(row, default=lambda v: round(v, 3)), flush=True)
    out["placebo_proven"] = [int(sum(placebo)), len(placebo)]
    (Path(__file__).parent / "results.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print("placebo called proven:", out["placebo_proven"])


if __name__ == "__main__":
    main()
