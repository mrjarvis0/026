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
