"""Saves Yahoo Finance candles (unofficial, no key) of desktop/markets.json for the studies: 10 years of days, 2 years of hours.
Rows are [open_ms, open, high, low, close]; rows Yahoo left empty are dropped, never filled in.  python research/trade_test/fetch_yahoo.py"""
import json
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "research" / "yahoo"


def ticker(market, sym):
    return sym.replace("/", "") + "=X" if market == "fx" else sym


def fetch(job):
    market, sym, tf, span = job
    out = OUT / f"{market}-{sym.replace('/', '')}-{tf}.npz"
    if out.exists():
        return None
    url = f"https://query2.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(ticker(market, sym))}?range={span}&interval={tf}"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=30) as r:
            j = json.load(r)["chart"]["result"][0]
        q = j["indicators"]["quote"][0]
        x = np.array([[t * 1000, o, h, l, c] for t, o, h, l, c in zip(j["timestamp"], q["open"], q["high"], q["low"], q["close"]) if None not in (o, h, l, c)], float)
        good = (x[:, 1:] > 0).all(1) & (x[:, 2] >= x[:, 3])
        np.savez_compressed(out, x=x[good][:-1], tz=j["meta"]["gmtoffset"])  # the last candle may still be open
        return f"{sym} {tf} {len(x)}"
    except Exception as e:  # noqa: BLE001 - one missing symbol must not stop the rest
        return f"{sym} {tf} FAILED {e}"


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    lists = json.loads((ROOT / "desktop" / "markets.json").read_text(encoding="utf-8"))
    jobs = [(m, s, tf, span) for m in ("stock", "fx") for s, _ in lists[m] for tf, span in (("1d", "10y"), ("60m", "2y"))]
    with ThreadPoolExecutor(4) as pool:
        done = [r for r in pool.map(fetch, jobs) if r]
    print(len(done), "fetched;", [d for d in done if "FAILED" in d])
