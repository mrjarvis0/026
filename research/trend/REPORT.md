# Daily trend rules - result (2026-12-08)

Rules and pass condition: `PREREGISTRATION.md` (committed before the run). Code: `trend.py`, `check.py`.

| BTC 2019-07..2026-08 | per year | Sharpe | worst fall | switches |
|---|---|---|---|---|
| SMA50 | 49.4 % | 1.19 | -58.5 % | 142 |
| MOM28 | 44.3 % | 1.10 | -45.8 % | 218 |
| SMA200 | 25.5 % | 0.74 | -64.4 % | 60 |
| Buy and hold | 32.5 % | 0.77 | -76.6 % | 0 |

SMA50 and MOM28 passed all four pre-registered periods (BTC full, 2019-22, 2023-26, ETH 2023-26). SMA200 failed.

**Tried to break it:** independent loop matches exactly; future data does not change past decisions;
beats 99.8 % of 500 circularly shifted timings; most neighbouring lengths also beat holding (SMA20 and
MOM90 do not); still above holding's Sharpe at 0.5 % cost per side for SMA50; 57 later days: +4.1 % /
+4.8 % vs +2.7 % holding.

**What it is not:** not high-frequency (about 20-30 switches a year); not loss-free (2022: -51 % / -39 %;
2019: -19 % / -39 %); weak lately (2025: +3 % / -10 %); in 2023-26 SMA50 only matched holding's return,
its gain was the smaller fall. Rules are well-known ones, so their popularity already carries hindsight;
two correlated coins; one history. Licenses paper trading only.

## ETH and SOL (rules: PREREG_SOL.md, run 2026-12-12, fresh Binance daily closes)

| coin, last 2 years | SMA50 per year | buy and hold | SMA50 worst fall | hold worst fall |
|---|---|---|---|---|
| ETH | **+42.6 %** | -36.8 % | -29.8 % | -72.5 % |
| SOL | **-10.7 %** | -48.1 % | -60.4 % | -78.4 % |
| BTC (whole history) | +49.4 % | +32.5 % | -58.5 % | -76.6 % |

Whole history: ETH SMA50 +53.9 % a year (hold +18.3 %), SOL SMA50 +113.5 % (hold +56.9 %).

Pre-registered pass (Sharpe higher AND drawdown smaller than holding, in both periods): **SMA50 passes on BTC,
ETH and SOL**; MOM28 passes on all three; SMA200 passes on ETH and SOL, fails on BTC.

**The honest difference:** on ETH the rule made money in both periods. **On SOL it lost 10.7 % a year over the
last 2 years** - it only beat holding, which lost 48 %. Beating a falling market is not the same as earning.
So the evidence supports ETH; SOL's rule is "less bad than holding", measured on one coin's short history.
