"""Top-5 coins, five years, six timeframes: the same booms rules, checks and tests for every coin.

    python study.py find   <COIN>     booms + joined events + coverage
    python study.py verify <COIN>     raw-candle check, completeness, other exchange, patterns with baselines
    python study.py summary           one table over all coins
"""
from __future__ import annotations

import json
import sys
import time
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "eth"), str(HERE.parent / "btc")]
import audit  # noqa: E402
import booms as btc_booms  # noqa: E402
import events  # noqa: E402

from fetch import COINS  # noqa: E402

RAW = HERE / "data" / "raw"
ETH_YEAR = HERE.parent / "eth" / "data" / "raw"
OUT = HERE / "data" / "out"
START = pd.Timestamp("2021-12-01", tz="UTC")
END = pd.Timestamp("2026-12-01", tz="UTC")
MINUTES = {tf: rule[3] for tf, rule in events.RULES.items()}


def root(coin: str) -> Path:
    return HERE.parent / "btc" / "data" / "raw" if coin == "BTC" else RAW


def load(coin: str, tf: str) -> pd.DataFrame:
    df = events.load(f"{coin}USDT", tf, root=root(coin))
    return df[(df.index >= START) & (df.index < END)]


def find(coin: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    found, coverage = [], []
    for tf in events.RULES:
        df = load(coin, tf)
        span = int((df.index[-1] - df.index[0]) / pd.Timedelta(minutes=MINUTES[tf])) + 1
        got = events.find(df, tf)
        coverage.append({"coin": coin, "timeframe": tf, "candles": len(df), "first": df.index[0], "last": df.index[-1],
                         "missing_candles": span - len(df), "booms": len(got),
                         "pumps": sum(e["direction"] == "PUMP" for e in got)})
        found += got
        print(f"{coin} {tf:4} candles={len(df):8} missing={span - len(df):5} booms={len(got):5}", flush=True)
    master = events.cluster([e for e in found if e["timeframe"] in events.FAST])
    pd.DataFrame(found).to_csv(OUT / f"{coin}_booms.csv", index=False)
    pd.DataFrame(master).to_csv(OUT / f"{coin}_events.csv", index=False)
    pd.DataFrame(coverage).to_csv(OUT / f"{coin}_coverage.csv", index=False)


def read(coin: str, kind: str) -> pd.DataFrame:
    return pd.read_csv(OUT / f"{coin}_{kind}.csv", parse_dates=["start_utc", "end_utc"])


def check_rows(coin: str, table: pd.DataFrame) -> int:
    """Rows whose time, prices or move do not agree with the raw candles."""
    bad = 0
    for tf, g in table.groupby("timeframe"):
        df = load(coin, tf)
        i, j = df.index.get_indexer(g.start_utc), df.index.get_indexer(g.end_utc)
        close, high, low = (df[c].to_numpy(float) for c in ("close", "high", "low"))
        for r, a, b in zip(g.itertuples(), i, j):
            if a < 0 or b <= a:
                bad += 1
                continue
            extreme = high[a + 1: b + 1].max() if r.direction == "PUMP" else low[a + 1: b + 1].min()
            floor = events.RULES[tf][1] * 100
            bad += int(abs(r.price_start / close[a] - 1) > 1e-6 or abs(r.price_extreme / extreme - 1) > 1e-6
                       or abs((extreme / close[a] - 1) * 100 - r.move_pct) > 0.02 or abs(r.move_pct) < floor - 0.006
                       or (b - a) * MINUTES[tf] != r.duration_min
                       or (df.index[b] - df.index[a]) / pd.Timedelta(minutes=1) != r.duration_min)
    return bad


def completeness(coin: str, table: pd.DataFrame, tf: str) -> dict:
    df = load(coin, tf)
    inside = btc_booms.qualifying(df, tf)
    covered = np.zeros(len(df), dtype=bool)
    window = events.RULES[tf][0]
    for r in table[table.timeframe == tf].itertuples():
        a, b = df.index.get_indexer([r.start_utc, r.end_utc])
        covered[max(a - window, 0): b + window + 1] = True
    return {"candles_in_a_qualifying_move": int(inside.sum()), "not_near_any_listed_boom": int((inside & ~covered).sum())}


def thin(c: pd.DataFrame | None, expected: int) -> bool:
    """Too few traded candles to say what the price did: not a comparison, whatever the numbers say."""
    return c is None or len(c[c.volume > 0]) < 0.5 * expected or c.high.max() == c.low.min()


def _get(url: str):
    req = urllib.request.Request(url, headers={"User-Agent": "research-client"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())


def coinbase(coin: str, t0, t1, gran: int) -> pd.DataFrame | None:
    url = (f"https://api.exchange.coinbase.com/products/{coin}-USD/candles?granularity={gran}"
           f"&start={(t0 - pd.Timedelta(seconds=gran)).strftime('%Y-%m-%dT%H:%M:%SZ')}&end={t1.strftime('%Y-%m-%dT%H:%M:%SZ')}")
    try:
        return pd.DataFrame(_get(url), columns=["t", "low", "high", "open", "close", "volume"]).sort_values("t")
    except Exception:
        return None


def okx(coin: str, t0, t1, gran: int) -> pd.DataFrame | None:
    bar = {60: "1m", 300: "5m", 3600: "1H"}[gran]
    rows, after = [], int(t1.timestamp() * 1000)
    try:
        for _ in range(8):
            got = _get(f"https://www.okx.com/api/v5/market/history-candles?instId={coin}-USDT&bar={bar}&limit=100&after={after}")["data"]
            if not got:
                break
            rows += got
            after = int(got[-1][0])
            if after <= int((t0 - pd.Timedelta(seconds=gran)).timestamp() * 1000):
                break
            time.sleep(0.25)
    except Exception:
        return None
    if not rows:
        return None
    c = pd.DataFrame([[int(r[0]) // 1000, float(r[3]), float(r[2]), float(r[1]), float(r[4]), float(r[5])] for r in rows],
                     columns=["t", "low", "high", "open", "close", "volume"]).sort_values("t")
    return c


def other_exchange(coin: str, master: pd.DataFrame, n: int = 15) -> dict:
    rows = []
    big = master.reindex(master.move_pct.abs().sort_values(ascending=False).index).head(n)
    for e in big.itertuples():
        t0 = e.start_utc + pd.Timedelta(minutes=MINUTES[e.timeframe])
        t1 = e.end_utc + pd.Timedelta(minutes=MINUTES[e.timeframe])
        seconds = (t1 - t0).total_seconds()
        gran = 60 if seconds <= 290 * 60 else 300 if seconds <= 290 * 300 else 3600
        expected = max(int(seconds // gran), 1)
        row = {"date": str(e.start_utc)[:16], "binance_pct": e.move_pct}
        for venue, fn in (("coinbase", coinbase), ("okx", okx)):
            c = fn(coin, t0, t1, gran)
            time.sleep(0.4)
            if c is None:
                continue
            before, inside = c[c.t < int(t0.timestamp())], c[(c.t >= int(t0.timestamp())) & (c.t < int(t1.timestamp()))]
            if before.empty or inside.empty or thin(inside, expected):
                continue
            far = inside.high.max() if e.direction == "PUMP" else inside.low.min()
            row.update({"venue": venue, "other_pct": round(float(far / before.close.iloc[-1] - 1) * 100, 2)})
            break
        else:
            row["error"] = "no comparable trading elsewhere"
        rows.append(row)
    got = [r for r in rows if "other_pct" in r]
    diff = [abs(r["other_pct"] - r["binance_pct"]) for r in got]
    return {"checked": len(got), "not_available": len(rows) - len(got),
            "same_direction": sum((r["other_pct"] > 0) == (r["binance_pct"] > 0) for r in got),
            "median_abs_diff": round(float(np.median(diff)), 3) if diff else None,
            "over_1_point": sum(d > 1 for d in diff), "rows": rows}


def patterns(coin: str, master: pd.DataFrame) -> dict:
    ge3 = master[master.move_pct.abs() >= 3]
    h = load(coin, "1h")
    rng = (h.high - h.low) / h.close
    span_days = (END - START).days
    years = []
    for year, g in ge3.groupby(ge3.start_utc.dt.year):
        yr = rng[rng.index.year == year]
        first = max(START, pd.Timestamp(f"{year}-01-01", tz="UTC"))
        last = min(END, pd.Timestamp(f"{year + 1}-01-01", tz="UTC"))
        base = audit.clustering_baseline(g.start_utc, (last - first).days)  # the days actually observed
        years.append({"year": int(year), "events_3pct": int(len(g)), "pumps": int((g.direction == "PUMP").sum()),
                      "us_hours_share": round(float(g.start_utc.dt.hour.between(12, 16).mean()), 3),
                      "us_hours_range_share": round(float(yr[(yr.index.hour >= 12) & (yr.index.hour < 17)].sum() / yr.sum()), 3),
                      "again_within_24h": base["observed"], "by_chance": base["random_mean"]})
    out = {"events_3pct": int(len(ge3)), "pumps": int((ge3.direction == "PUMP").sum()),
           "us_hours_share": round(float(ge3.start_utc.dt.hour.between(12, 16).mean()), 3),
           "us_hours_range_share": round(float(rng[(rng.index.hour >= 12) & (rng.index.hour < 17)].sum() / rng.sum()), 3),
           "clustering": audit.clustering_baseline(ge3.start_utc, span_days), "by_year": years}
    if coin != "BTC":
        btc = load("BTC", "5m")
        with_btc = []
        for e in ge3.itertuples():
            t0 = e.start_utc + pd.Timedelta(minutes=MINUTES[e.timeframe])
            t1 = e.end_utc + pd.Timedelta(minutes=MINUTES[e.timeframe])
            before = btc.close.asof(t0 - pd.Timedelta("5min"))
            part = btc.loc[t0 - pd.Timedelta("5min"): t1 - pd.Timedelta("1min")]
            if len(part) and before == before:
                far = part.high.max() if e.direction == "PUMP" else part.low.min()
                with_btc.append((far / before - 1) * 100 / e.move_pct >= 0.5)
        out["btc_moved_half_as_much"] = round(float(np.mean(with_btc)), 3)
    return out


def verify(coin: str) -> None:
    table, master = read(coin, "booms"), read(coin, "events")
    out = {"booms": int(len(table)), "boom_mismatches": check_rows(coin, table),
           "events": int(len(master)), "event_mismatches": check_rows(coin, master)}
    print(coin, out, flush=True)
    out["completeness"] = {tf: completeness(coin, table, tf) for tf in ("1d", "4h", "1h", "15m")}
    out["other_exchange"] = other_exchange(coin, master)
    out["patterns"] = patterns(coin, master)
    (OUT / f"{coin}_verify.json").write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")
    print(coin, "missed:", {k: v["not_near_any_listed_boom"] for k, v in out["completeness"].items()},
          "| coinbase", {k: v for k, v in out["other_exchange"].items() if k != "rows"}, flush=True)
    p = out["patterns"]
    print(coin, "3%+", p["events_3pct"], "pumps", p["pumps"], "| US hours", p["us_hours_share"], "vs range", p["us_hours_range_share"],
          "| cluster", p["clustering"]["observed"], "chance", p["clustering"]["random_mean"], "| with BTC", p.get("btc_moved_half_as_much"))


def summary() -> None:
    for coin in COINS:
        path = OUT / f"{coin}_verify.json"
        if path.exists():
            v = json.loads(path.read_text())
            print(coin, v["booms"], v["boom_mismatches"], v["events"], v["event_mismatches"], v["patterns"]["events_3pct"])


if __name__ == "__main__":
    command = sys.argv[1]
    if command == "summary":
        summary()
    else:
        {"find": find, "verify": verify}[command](sys.argv[2])
