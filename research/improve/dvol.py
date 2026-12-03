"""Hourly Deribit implied volatility index (DVOL) for BTC and ETH. Public, keyless GETs only.

    python dvol.py
"""
from __future__ import annotations

import json
import time
import urllib.request
from pathlib import Path

import pandas as pd

DATA = Path(__file__).resolve().parent / "data"
URL = ("https://www.deribit.com/api/v2/public/get_volatility_index_data"
       "?currency={}&start_timestamp={}&end_timestamp={}&resolution=3600")
START, END = pd.Timestamp("2021-12-01", tz="UTC"), pd.Timestamp("2026-12-01", tz="UTC")


def _get(url: str) -> dict:
    for attempt in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "research-client"}), timeout=60) as r:
                return json.loads(r.read())["result"]
        except Exception:
            if attempt == 3:
                raise
            time.sleep(3 * (attempt + 1))


def fetch(currency: str, get=_get, pause: float = 0.3) -> pd.Series:
    """Close of each hourly bar, indexed by the bar's open time. Pages run backwards from the end."""
    start, end = int(START.timestamp() * 1000), int(END.timestamp() * 1000) - 1
    rows: dict[int, float] = {}
    while True:
        page = get(URL.format(currency, start, end))
        rows.update({r[0]: r[4] for r in page["data"]})
        nxt = page.get("continuation")
        if not nxt or nxt >= end:
            break
        end = nxt
        time.sleep(pause)
    s = pd.Series(rows, dtype=float).sort_index()
    s.index = pd.to_datetime(s.index, unit="ms", utc=True)
    return s


def load(currency: str) -> pd.Series:
    d = pd.read_csv(DATA / f"dvol_{currency}.csv", parse_dates=["t"])
    return pd.Series(d.close.to_numpy(float), index=pd.DatetimeIndex(d.t))


if __name__ == "__main__":
    DATA.mkdir(exist_ok=True)
    for currency in ("BTC", "ETH"):
        s = fetch(currency)
        s.rename("close").rename_axis("t").to_csv(DATA / f"dvol_{currency}.csv")
        span = int((s.index[-1] - s.index[0]) / pd.Timedelta("1h")) + 1
        print(f"{currency}: {len(s)} hours, {s.index[0]} .. {s.index[-1]}, missing {span - len(s)}, "
              f"min {s.min():.1f} max {s.max():.1f}")
