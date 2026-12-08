"""Try to break the trend result. python research/trend/check.py <T03 data folder>
Robustness only - nothing here changes the pre-registered rules or verdict."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import trend
from trend import CostModel, backtest, stats

folder = sys.argv[1]
btc = trend.load(folder, "BTC")


def plain(close, signal, cost=0.0015):
    """Independent loop: decide on today's close, earn tomorrow's move, pay on every switch."""
    c, s = close.to_numpy(), signal.to_numpy()
    money, held, out = 1.0, False, []
    for i in range(1, len(c)):
        want = bool(s[i - 1])
        r = (c[i] / c[i - 1] - 1) if want else 0.0
        if want != held:
            r -= cost
            held = want
        out.append(r)
    return pd.Series(out, index=close.index[1:])


print("1) independent loop vs T03 engine (max daily difference)")
for name in ("SMA50", "MOM28"):
    sig = trend.RULES[name](btc)
    a, b = backtest(sig.astype(int), btc, CostModel()).iloc[200:], plain(btc, sig).iloc[199:]
    print(f"   {name}: {np.abs(a.to_numpy() - b.to_numpy()).max():.2e}")

print("2) no lookahead: change the future, past decisions must not move")
broken = btc.copy()
broken.iloc[1500:] *= 3
for name in ("SMA50", "MOM28"):
    print(f"   {name}: same={bool((trend.RULES[name](btc).iloc[:1500] == trend.RULES[name](broken).iloc[:1500]).all())}")

print("3) neighbours (BTC full) - a real effect should not live on one number")
hold = stats(backtest(trend.RULES['HOLD'](btc).astype(int), btc, CostModel()).iloc[200:])
for n in (20, 30, 40, 60, 70, 100):
    s = stats(backtest((btc > btc.rolling(n).mean()).astype(int), btc, CostModel()).iloc[200:])
    print(f"   SMA{n:<4} Sharpe {s['sharpe']:.2f}  fall {s['max_fall']:.0f}%")
for n in (14, 21, 35, 56, 90):
    s = stats(backtest((btc > btc.shift(n)).astype(int), btc, CostModel()).iloc[200:])
    print(f"   MOM{n:<4} Sharpe {s['sharpe']:.2f}  fall {s['max_fall']:.0f}%")
print(f"   HOLD    Sharpe {hold['sharpe']:.2f}  fall {hold['max_fall']:.0f}%")

print("4) higher costs (BTC full), Sharpe")
for cost in (0.0015, 0.005, 0.01):
    print(f"   {cost * 100:.2f}% per side: " + "  ".join(
        f"{n} {stats(backtest(trend.RULES[n](btc).astype(int), btc, CostModel(fee=cost, slippage=0)).iloc[200:])['sharpe']:.2f}"
        for n in ("SMA50", "MOM28")))

print("5) random timing with the same number of switches (500 tries, Sharpe)")
rng = np.random.default_rng(1)
for name in ("SMA50", "MOM28"):
    sig = trend.RULES[name](btc).astype(int).iloc[200:].to_numpy()
    real = stats(backtest(trend.RULES[name](btc).astype(int), btc, CostModel()).iloc[200:])["sharpe"]
    scores = []
    for _ in range(500):  # circular shift keeps switches and time in market, destroys the timing
        fake = pd.Series(np.roll(sig, rng.integers(60, len(sig) - 60)), index=btc.index[200:])
        scores.append(stats(backtest(fake, btc.iloc[200:], CostModel()))["sharpe"])
    print(f"   {name}: real {real:.2f}, beats {np.mean(real > np.array(scores)) * 100:.1f}% of random timings")

print("6) year by year, BTC (% return)")
for name in ("SMA50", "MOM28", "HOLD"):
    net = backtest(trend.RULES[name](btc).astype(int), btc, CostModel()).iloc[200:]
    years = (1 + net).groupby(net.index.year).prod() - 1
    print(f"   {name:<6}" + "".join(f" {y}:{v * 100:+.0f}" for y, v in years.items()))

print("7) data neither rule file contains: after 2026-08-30 (from the 1-minute file)")
m = pd.read_csv(Path(folder) / "crypto_BTC-USDT_1m_354e8b08bc.csv", usecols=[0, 4])
m.columns = ["date", "close"]
daily = pd.Series(m["close"].to_numpy(), index=pd.to_datetime(m["date"], utc=True)).resample("1D").last()
joined = pd.concat([btc, daily[daily.index > btc.index[-1]]]).iloc[:-1]  # last day is incomplete
new = joined.index > btc.index[-1]
for name in ("SMA50", "MOM28", "HOLD"):
    net = backtest(trend.RULES[name](joined).astype(int), joined, CostModel())[new]
    curve = (1 + net).cumprod()
    print(f"   {name:<6} {new.sum()} days: {(curve.iloc[-1] - 1) * 100:+.1f}%  worst fall {(curve / curve.cummax().clip(lower=1) - 1).min() * 100:.1f}%")
