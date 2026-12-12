# Does the daily trend rule hold up on SOL (and on ETH over a longer history)? - written 2026-12-12, before the run

The operator wants to trade ETH or SOL. `PREREGISTRATION.md` (2026-12-08) tested BTC 2019-2026 and ETH 2023-2026
only; **SOL was never tested**. Same rules, same costs, nothing re-tuned.

**Rules (unchanged):** SMA50, SMA200, MOM28, long or cash, decided on the daily close, applied the next day.
**Costs (unchanged):** 0.10 % fee + 0.05 % slippage per side.
**Data:** Binance daily closes, downloaded fresh for this run: SOLUSDT and ETHUSDT, their full history on Binance
up to the last closed day, plus BTCUSDT over the same window as a reference.
**Periods:** each coin's whole history, and its last 2 years separately.

**Pass (a rule passes for a coin only if BOTH periods pass):** Sharpe higher than buy and hold AND maximum
drawdown smaller than buy and hold. Return is reported, not required.
**Honesty:** every rule, coin and period is reported, pass or fail. A coin whose rule fails is not traded with it.
Passing licenses paper trading only; it is not a promise of profit.
