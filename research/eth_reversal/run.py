"""python research/eth_reversal/run.py <cache folder>   (rules: PREREGISTRATION.md)"""
import gzip
import http.client
import itertools
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from strategy import signals, simulate  # noqa: E402

SPLITS = {"train": ("2018-01-01", "2023-01-01"), "validation": ("2023-01-01", "2025-01-01"),
          "holdout": ("2025-01-01", "2026-12-11")}                  # the inspiring day and later are excluded
EVENT_END = pd.Timestamp("2026-12-11 15:00", tz="UTC")
SEEN_RULE = (0.03, 3, "green", 3, 32)


def load(symbol: str, cache: Path) -> pd.DataFrame:
    """Public klines over one kept-open, compressed connection (16 s a page without it, 0.5 s with it)."""
    path = cache / f"{symbol}_15m.csv.gz"
    if path.exists():
        return pd.read_csv(path, parse_dates=["time"])
    rows, start, conn = [], 0, None
    while True:
        for attempt in range(5):
            try:
                conn = conn or http.client.HTTPSConnection("api.binance.com", timeout=60)
                conn.request("GET", f"/api/v3/klines?symbol={symbol}&interval=15m&limit=1000&startTime={start}",
                             headers={"Accept-Encoding": "gzip"})
                reply = conn.getresponse()
                raw = reply.read()
                if reply.status != 200:
                    raise OSError(f"HTTP {reply.status}")
                page = json.loads(gzip.decompress(raw) if reply.getheader("Content-Encoding") == "gzip" else raw)
                break
            except (OSError, http.client.HTTPException, ValueError):
                conn = None
                time.sleep(3 * (attempt + 1))
        else:
            raise OSError(f"{symbol}: the API kept failing")
        rows += page
        if len(page) < 1000:
            break
        start = page[-1][0] + 1
        time.sleep(0.1)                                              # well inside the public rate limit
    df = pd.DataFrame({"time": pd.to_datetime([r[0] for r in rows], unit="ms", utc=True)})
    for i, name in enumerate(("open", "high", "low", "close", "volume"), 1):
        df[name] = [float(r[i]) for r in rows]
    df = df.iloc[:-1]                                                # the last bar is still forming
    cache.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)
    print(f"  read {symbol}: {len(df)} bars", flush=True)
    return df


def part(df: pd.DataFrame, name: str) -> tuple[int, int]:
    a, b = (pd.Timestamp(x, tz="UTC") for x in SPLITS[name])
    return int(df["time"].searchsorted(a)), int(df["time"].searchsorted(b))


def net_of(trades, lo, hi) -> np.ndarray:
    return np.array([t["net"] for t in trades if lo <= t["signal"] < hi])


def interval(x: np.ndarray) -> tuple[float, float]:
    rng = np.random.default_rng(0)
    means = [rng.choice(x, len(x)).mean() for _ in range(3000)]
    return float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def line(x: np.ndarray) -> str:
    if not len(x):
        return "no trades"
    lo, hi = interval(x)
    return (f"trades {len(x):>5}  win {100 * np.mean(x > 0):>4.1f}%  net/trade {100 * x.mean():+.3f}%  "
            f"95% range [{100 * lo:+.3f}, {100 * hi:+.3f}]")


def grid(df: pd.DataFrame):
    rows, parts = [], {n: part(df, n) for n in SPLITS}
    for D, V, trig in itertools.product((0.02, 0.03, 0.04, 0.05), (2, 3, 5), ("green", "break")):
        at = signals(df, D, V, trig)
        for R, H in itertools.product((2, 3), (16, 32)):
            tr = simulate(df, at, R, H)
            row = {"rule": (D, V, trig, R, H)}
            for name, (a, b) in parts.items():
                x = net_of(tr, a, b)
                row[name] = (len(x), float(x.mean()) if len(x) else float("nan"))
                if name != "holdout":
                    continue
            row["trades"] = tr
            rows.append(row)
    return rows, parts


def name_of(rule) -> str:
    D, V, trig, R, H = rule
    return f"drop {D:.0%} in 3h, volume {V}x, {trig} trigger, target {R}R, time {H} bars"


def similar(df: pd.DataFrame) -> None:
    close = df["close"].to_numpy(float)
    end = int(df["time"].searchsorted(EVENT_END))                    # bars [end-48, end) close by 15:00 UTC
    L = 48
    logs = np.log(close)
    windows = np.lib.stride_tricks.sliding_window_view(logs, L)      # window j covers bars j..j+L-1
    z = windows - windows.mean(axis=1, keepdims=True)
    z /= windows.std(axis=1, keepdims=True) + 1e-12
    template = z[end - L]
    limit = int(df["time"].searchsorted(pd.Timestamp("2026-12-10", tz="UTC"))) - L - 96
    corr = z[:limit] @ template / L
    picked = []
    for j in np.argsort(-corr):
        if all(abs(j - k) >= L for k in picked):
            picked.append(int(j))
        if len(picked) == 100:
            break
    o, h = df["open"].to_numpy(float), df["high"].to_numpy(float)

    def ahead(starts):
        r4 = np.array([close[s + 15] / o[s] - 1 for s in starts])
        r24 = np.array([close[s + 95] / o[s] - 1 for s in starts])
        big = np.array([h[s:s + 16].max() / o[s] - 1 >= 0.027 for s in starts])
        return r4, r24, big

    nxt = [j + L for j in picked]
    base = range(96, limit, 7)
    for label, starts in (("100 most similar past windows", nxt), ("all past windows", list(base))):
        r4, r24, big = ahead(starts)
        print(f"  {label:<30} next 4h: up {100 * np.mean(r4 > 0):>4.1f}%  mean {100 * r4.mean():+.3f}% | "
              f"next 24h: up {100 * np.mean(r24 > 0):>4.1f}%  mean {100 * r24.mean():+.3f}% | "
              f"rose 2.7%+ within 4h: {100 * big.mean():.1f}%")
    print(f"  similarity of the 100: correlation {corr[picked[0]]:.3f} down to {corr[picked[-1]]:.3f}; "
          f"years: {dict(df['time'].iloc[nxt].dt.year.value_counts().sort_index())}")
    print("  the 8 closest:", ", ".join(f"{df['time'].iloc[s]:%Y-%m-%d %H:%M}" for s in nxt[:8]))


def main() -> None:
    cache = Path(sys.argv[1])
    data = {s: load(s, cache) for s in ("ETHUSDT", "BTCUSDT", "SOLUSDT")}
    for s, d in data.items():
        gaps = int((d["time"].diff() > pd.Timedelta(minutes=15)).sum())
        print(f"{s}: {len(d)} bars {d['time'].iloc[0]:%Y-%m-%d} .. {d['time'].iloc[-1]:%Y-%m-%d}, {gaps} gaps")
    eth = data["ETHUSDT"]

    print("\n=== 1) the event itself")
    for t in signals(eth, *SEEN_RULE[:3]):
        if eth["time"].iloc[t] >= pd.Timestamp("2026-12-11", tz="UTC"):
            tr = simulate(eth, [t], *SEEN_RULE[3:])
            print(f"  the rule fires at {eth['time'].iloc[t]:%m-%d %H:%M}Z bar (entry next open "
                  f"{eth['open'].iloc[t + 1]:.2f}), result {('net %+.2f%% (%s)' % (100 * tr[0]['net'], tr[0]['reason'])) if tr else 'still open'}")

    rows, parts = grid(eth)
    print(f"\n=== 2) the whole grid: {len(rows)} rules")
    for n in SPLITS:
        vals = [r[n][1] for r in rows if r[n][0] >= 30]
        print(f"  {n:<10} positive: {sum(v > 0 for v in vals):>2} of {len(vals)} rules with 30+ trades; "
              f"best {100 * max(vals):+.3f}%, median {100 * np.median(vals):+.3f}%, worst {100 * min(vals):+.3f}%")

    eligible = [r for r in rows if r["train"][0] >= 100 and r["validation"][1] > 0]
    print(f"\n=== 3) choice: {len(eligible)} rules have 100+ train trades AND a positive validation")
    pool = eligible or [r for r in rows if r["train"][0] >= 100]
    best = max(pool, key=lambda r: r["train"][1])
    if not eligible:
        print("  (none qualifies: the best-train rule is shown for transparency; it has ALREADY failed)")
    print(f"  chosen: {name_of(best['rule'])}")
    for n, (a, b) in parts.items():
        print(f"  {n:<10} {line(net_of(best['trades'], a, b))}")
    x = net_of(best["trades"], *parts["holdout"])
    lo, _ = interval(x)
    print(f"  PRE-REGISTERED VERDICT: {'PASS' if eligible and x.mean() > 0 and lo > 0 and len(x) >= 30 else 'FAIL'}")
    gross = np.array([t["gross"] for t in best["trades"] if parts["holdout"][0] <= t["signal"] < parts["holdout"][1]])
    print(f"  holdout before costs: {100 * gross.mean():+.3f}% per trade")

    print("\n=== 4) random entries, same stop/target/time exits, holdout")
    a, b = parts["holdout"]
    R, H = best["rule"][3:]
    means = []
    for seed in range(20):
        at = np.sort(np.random.default_rng(seed).choice(np.arange(a, b - H - 2), size=max(len(x), 30), replace=False))
        means.append(net_of(simulate(eth, at, R, H), a, b).mean())
    print(f"  random: net/trade {100 * np.mean(means):+.3f}% (range {100 * min(means):+.3f} to {100 * max(means):+.3f}); "
          f"the rule beat {sum(x.mean() > m for m in means)} of 20")

    print("\n=== 5) the rule exactly as the event looked:", name_of(SEEN_RULE))
    seen = next(r for r in rows if r["rule"] == SEEN_RULE)
    for n, (pa, pb) in parts.items():
        print(f"  {n:<10} {line(net_of(seen['trades'], pa, pb))}")

    print("\n=== 6) the chosen rule on other coins, holdout dates")
    for s in ("BTCUSDT", "SOLUSDT"):
        d = data[s]
        tr = simulate(d, signals(d, *best["rule"][:3]), *best["rule"][3:])
        print(f"  {s}: {line(net_of(tr, *part(d, 'holdout')))}")

    print("\n=== 7) trends shaped like the event (ETH, 12 hours to 15:00 UTC)")
    similar(eth)


if __name__ == "__main__":
    main()
