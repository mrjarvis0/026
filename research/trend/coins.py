"""Rules: PREREG_SOL.md.  python research/trend/coins.py"""
import json
import sys
import time
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from trend import RULES, CostModel, backtest, stats  # noqa: E402

COINS = ("BTC", "ETH", "SOL")
URL = "https://data-api.binance.vision/api/v3/klines?symbol={s}USDT&interval=1d&limit=1000&startTime={t}"


def daily(symbol: str) -> pd.Series:
    rows, start = [], 0
    while True:
        page = json.load(urllib.request.urlopen(URL.format(s=symbol, t=start), timeout=40))
        rows += page
        if len(page) < 1000:
            break
        start = page[-1][0] + 1
        time.sleep(0.3)
    rows = rows[:-1]                                     # the last day is still forming
    return pd.Series([float(r[4]) for r in rows],
                     index=pd.to_datetime([r[0] for r in rows], unit="ms", utc=True))


def main() -> None:
    passed = {}
    for coin in COINS:
        close = daily(coin)
        print(f"\n=== {coin}: {len(close)} daily closes, {close.index[0]:%Y-%m} .. {close.index[-1]:%Y-%m}")
        for label, series in (("whole history", close), ("last 2 years", close[close.index >= close.index[-1] - pd.Timedelta(days=730)])):
            print(f"  {label}")
            ref = None
            for name, rule in RULES.items():
                net = backtest(rule(close).astype(int), close, CostModel()).loc[series.index]
                if len(net) < 260:
                    continue
                s = stats(net)
                if name == "HOLD":
                    ref = s
                print(f"    {name:<7} per year {s['per_year']:>7.1f}%  Sharpe {s['sharpe']:>5.2f}  worst fall {s['max_fall']:>6.1f}%")
                if name != "HOLD" and ref is not None:
                    ok = s["sharpe"] > ref["sharpe"] and s["max_fall"] > ref["max_fall"]
                    passed[(coin, name)] = passed.get((coin, name), True) and ok
            # HOLD is printed last in RULES order, so re-judge against it now
            for name, rule in RULES.items():
                if name == "HOLD":
                    continue
                net = backtest(rule(close).astype(int), close, CostModel()).loc[series.index]
                if len(net) < 260:
                    continue
                s = stats(net)
                passed[(coin, name)] = passed.get((coin, name), True) and bool(
                    s["sharpe"] > ref["sharpe"] and s["max_fall"] > ref["max_fall"])
    print("\nPRE-REGISTERED PASS (both periods, vs buy and hold):")
    for coin in COINS:
        print(f"  {coin}: " + ", ".join(f"{n}={'PASS' if passed.get((coin, n)) else 'fail'}"
                                        for n in RULES if n != "HOLD"))


if __name__ == "__main__":
    main()
