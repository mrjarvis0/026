# Daily trend rules on BTC and ETH - written 2026-12-08, before any result was seen

**Question:** do published, unfitted trend rules beat simply holding, after costs?

**Rules (fixed, no parameter search):** long or cash, decided on the daily close, applied the next day.
1. SMA50: long while close > 50-day average.
2. SMA200: long while close > 200-day average.
3. MOM28: long while close > close 28 days ago (4-week time-series momentum).

**Costs:** 0.10 % fee + 0.05 % slippage per side (T03 lab `CostModel`).
**Data:** T03 cached Binance daily bars: BTC 2019-01-01..2026-08-30, ETH 2023-01-01..2026-08-30.
**Periods:** BTC full, BTC 2019-2022, BTC 2023-2026, ETH 2023-2026. All rules count from the same
first day (after 200 days of warm-up), for every rule and for buy-and-hold.

**Pass (a rule passes only if all four periods do):** Sharpe higher than holding AND maximum
drawdown smaller than holding. Higher return is reported but not required.
**Honesty:** every rule and period is reported. Nothing is tuned afterwards. Passing is not proof of
future profit and licenses paper trading only.
