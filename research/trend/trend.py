"""Run the pre-registered daily trend rules. python research/trend/trend.py <T03 data folder>"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "agents" / "T03_Strategy_Intelligence_Hub"))
from core.lab.engine import CostModel, backtest  # noqa: E402  (reuse T03's cost-aware engine)

FILES = {"BTC": "crypto_BTC-USDT_1d_36dc051526.csv", "ETH": "crypto_ETH-USDT_1d_4070a9b5c6.csv"}
RULES = {
    "SMA50": lambda c: c > c.rolling(50).mean(),
    "SMA200": lambda c: c > c.rolling(200).mean(),
    "MOM28": lambda c: c > c.shift(28),
    "HOLD": lambda c: c > 0,
}
PERIODS = (("BTC", "2019", "2026"), ("BTC", "2019", "2022"), ("BTC", "2023", "2026"), ("ETH", "2023", "2026"))


def load(folder: str, coin: str) -> pd.Series:
    d = pd.read_csv(Path(folder) / FILES[coin])
    d.columns = [c.lower() for c in d.columns]
    return pd.Series(d["close"].to_numpy(float), index=pd.to_datetime(d.iloc[:, 0], utc=True))


def stats(net: pd.Series) -> dict:
    curve = (1 + net).cumprod()
    years = len(net) / 365
    return {"per_year": (curve.iloc[-1] ** (1 / years) - 1) * 100,
            "sharpe": net.mean() / net.std() * np.sqrt(365),
            "max_fall": (curve / curve.cummax().clip(lower=1) - 1).min() * 100}


def run(folder: str) -> dict:
    out, passed = {}, {name: True for name in RULES if name != "HOLD"}
    for coin, first, last in PERIODS:
        close = load(folder, coin)
        res = {}
        for name, rule in RULES.items():
            net = backtest(rule(close).astype(int), close, CostModel())
            res[name] = stats(net.iloc[200:].loc[first:last])  # same first day for every rule
            res[name]["switches"] = int(rule(close).astype(int).iloc[200:].loc[first:last].diff().abs().sum())
        window = close.iloc[200:].loc[first:last]
        out[f"{coin} {window.index[0]:%Y-%m}..{window.index[-1]:%Y-%m}"] = res
        for name in passed:
            passed[name] &= bool(res[name]["sharpe"] > res["HOLD"]["sharpe"]
                                 and res[name]["max_fall"] > res["HOLD"]["max_fall"])
    return {"periods": out, "passed": passed}


if __name__ == "__main__":
    result = run(sys.argv[1])
    for period, res in result["periods"].items():
        print(f"\n{period}")
        for name, s in res.items():
            print(f"  {name:<7} per year {s['per_year']:>7.1f}%  Sharpe {s['sharpe']:>5.2f}  "
                  f"worst fall {s['max_fall']:>6.1f}%  switches {s['switches']:>3}")
    print("\nPASS (pre-registered):", result["passed"])
