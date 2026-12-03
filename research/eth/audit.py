"""Re-check the ETH report's claims independently: other code path, other exchange, and the baselines
the report left out.

    python audit.py
"""
from __future__ import annotations

import json
import time
import urllib.request
from datetime import timezone

import numpy as np
import pandas as pd

import events

OUT = events.RAW.parent / "out"


def coinbase_candles(start: pd.Timestamp, end: pd.Timestamp, granularity: int) -> list:
    url = ("https://api.exchange.coinbase.com/products/ETH-USD/candles?"
           f"granularity={granularity}&start={start.isoformat().replace('+00:00', 'Z')}&end={end.isoformat().replace('+00:00', 'Z')}")
    req = urllib.request.Request(url, headers={"User-Agent": "research-client"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())


def cross_exchange(big: pd.DataFrame, n: int = 20) -> list[dict]:
    """Did the same move happen on Coinbase? (a Binance data error or glitch would not)."""
    rows = []
    minutes = {"1m": 1, "5m": 5, "15m": 15, "1h": 60}
    for e in big.reindex(big.move_pct.abs().sort_values(ascending=False).index).head(n).itertuples():
        # the move is measured from the CLOSE of the start candle to the extreme inside the later candles
        t0 = e.start_utc + pd.Timedelta(minutes=minutes[e.timeframe])
        t1 = e.end_utc + pd.Timedelta(minutes=minutes[e.timeframe])
        gran = 60 if (t1 - t0).total_seconds() <= 290 * 60 else 300 if (t1 - t0).total_seconds() <= 290 * 300 else 3600
        first = t0 - pd.Timedelta(seconds=gran)
        try:
            got = coinbase_candles(first, t1, gran)
        except Exception as exc:
            rows.append({"id": e.id, "error": type(exc).__name__})
            time.sleep(1)
            continue
        c = pd.DataFrame(got, columns=["t", "low", "high", "open", "close", "volume"]).sort_values("t")
        before = c[c.t < int(t0.timestamp())]
        inside = c[(c.t >= int(t0.timestamp())) & (c.t < int(t1.timestamp()))]
        if before.empty or inside.empty:
            rows.append({"id": e.id, "error": "no candles"})
            continue
        base = float(before.close.iloc[-1])
        far = float(inside.high.max() if e.direction == "PUMP" else inside.low.min())
        rows.append({"id": e.id, "binance_pct": e.move_pct, "coinbase_pct": round((far / base - 1) * 100, 2)})
        time.sleep(0.4)
    return rows


def clustering_baseline(starts: pd.Series, days: int, seed: int = 0) -> dict:
    """Share of events within 24 h of the previous one, against events scattered at random."""
    observed = float((starts.sort_values().diff().dt.total_seconds().dropna() <= 86400).mean())
    rng = np.random.default_rng(seed)
    sims = []
    for _ in range(5000):
        t = np.sort(rng.uniform(0, days * 86400, len(starts)))
        sims.append(float((np.diff(t) <= 86400).mean()))
    return {"observed": round(observed, 3), "random_mean": round(float(np.mean(sims)), 3),
            "random_95th": round(float(np.quantile(sims, 0.95)), 3), "p_value": round(float(np.mean(np.array(sims) >= observed)), 4)}


def main() -> None:
    ev = pd.read_csv(OUT / "events.csv", parse_dates=["start_utc", "end_utc"])
    big = ev[ev.move_pct.abs() >= 3]
    out: dict = {}
    # 1. independent recount with plain code from the 1h raw candles
    h = events.load("ETHUSDT", "1h")
    out["clustering_3pct"] = clustering_baseline(big.start_utc, 365)
    hours = big.start_utc.dt.hour
    out["us_hours"] = {"share": round(float(((hours >= 12) & (hours < 17)).mean()), 3), "uniform": round(5 / 24, 3),
                       "all_candle_range_share": None}
    # volatility itself is higher in US hours: how much of "booms start then" is just that
    rng = (h.high - h.low) / h.close
    out["us_hours"]["share_of_total_hourly_range"] = round(float(rng[(h.index.hour >= 12) & (h.index.hour < 17)].sum() / rng.sum()), 3)
    out["cross_exchange"] = cross_exchange(ev[ev.move_pct.abs() >= 5])
    (OUT / "audit.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
