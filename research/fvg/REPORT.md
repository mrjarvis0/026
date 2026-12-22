# Fair value gaps and breakouts: report, 2026-12-22

Rules were fixed before the run (`PREREGISTRATION.md`). Full tables: `results.md`. 14 coins, two years
(2024-11-07 to 2026-11-06), 15m, 1h, 4h, 1d.

## Did price come back to the gap?

| timeframe | gaps | within 10 candles | within 50 | within 200 | fake zone within 10 / 50 / 200 |
|---|---|---|---|---|---|
| 15m | 112,317 | 78.4 % | 89.7 % | 94.7 % | 78.5 / 89.6 / 94.6 |
| 1h | 24,460 | 75.4 % | 88.3 % | 94.0 % | 76.0 / 88.9 / 94.4 |
| 4h | 6,421 | 77.4 % | 89.0 % | 94.2 % | 76.7 / 88.4 / 93.9 |
| 1d | 1,048 | 75.4 % | 86.4 % | 93.3 % | 74.0 / 87.5 / 93.7 |

**No different from a fake zone.** A high return rate is what any nearby level gets; on purely random candles the
same code reports about 90 % within 50 candles, and real minus fake is about 0 on every measure.

## The rest

- **After touching a gap:** about half turn 1 ATR away, half close through. 15m shows +2.0 points over fake (13 of 14
  coins, both years), under the 3-point bar.
- **Broken level, retested:** holds about 30 % of the time, breaks about 70 %. On 15m "held" is 30.2 % against 26.9 %
  (14 of 14 coins, both years): passes the rule, small. 1h +2.7 (under the bar), 4h nothing, 1d years disagree.
- **False breakout:** about half of breakouts close back before going 1 ATR further. The only other pass is 1d
  (47.9 % against 55.0 %), but nearly all of it is year 1 (-13.3, year 2 -0.7) on 453 events: do not lean on it.
- **Fibonacci 50-61.8 %:** gaps in the band are no better than the rest. **With or against the trend:** no steady
  difference.

## Limits

- One definition of each thing, chosen before the run. Other definitions need candles after 2026-11-06.
- About 50 comparisons; two passes could include luck. Coins move together, so the coin count overstates independence.
- The fake zone matches the 3-candle move, distance and size, not the time of day or the volatility regime.
- Spot candles only. A return or hold rate is not profit; fees, stops and entries are tested in part 2.

## Rerun

    python research/fvg/study.py <folder of COIN-USDT_15m.csv.gz and _1h.csv.gz>

Used here: `data/old-worktree-data/a005-market-feed/agents/T03_Strategy_Intelligence_Hub/data/research/klines`
(git-ignored, about 31 MB; keep it).

## Part 2: the gap traded, and two coins never seen

Rules fixed before the run (`PREREGISTRATION_2.md`). Full tables: `results_trade.md`. New data: HOMEUSDT (from
2025-06-10) and 龙虾USDT (from 2026-03-11), Binance perpetual, to 2026-12-21, checksum-verified, no 1-minute, 15m or
1h candle missing; in `data/research/fvg_new` (git-ignored, 68 MB).

Trade: limit order at the near edge of the gap, stop beyond the far edge, target 2R, fees 0.10 % round trip.
R is the amount risked on one trade.

| coins | timeframe | trades | R before fees | fees | R after fees |
|---|---|---|---|---|---|
| 14 old | 15m | 100,732 | -0.00 | 0.43 | **-0.44** |
| 14 old | 1h | 21,579 | -0.01 | 0.20 | **-0.21** |
| 14 old | 4h | 5,718 | -0.01 | 0.09 | **-0.10** |
| 14 old | 1d | 905 | -0.03 | 0.03 | **-0.06** (could be zero) |
| 2 new | 15m | 7,682 | -0.04 | 0.22 | **-0.26** |
| 2 new | 1h | 1,723 | -0.06 | 0.10 | **-0.16** |
| 2 new | 4h | 415 | -0.08 | 0.04 | **-0.13** |
| 2 new | 1d | 42 | +0.49 | 0.02 | +0.47 (see below) |

- **Does it make money?** No. The one positive row is 42 trades (30 of them HOME) among 16 such rows; the same
  timeframe on 14 coins and 905 trades is -0.06. Not evidence.
- **Does the gap add anything over a fake zone?** By the rule written beforehand: yes on 15m and 1h (+0.035 to
  +0.053 R). **That rule is wrong.** On random prices with no pattern at all (`check_random.py`) it also says yes:
  +0.026 R at 2R, +0.045 R at 1R. The test leans towards the real gap. What is left above the lean is at most about
  0.03 R, on 15m, and uncertain; fees there are 0.43 R.
- **Filters** (gap size, strong volume, trend, fib band): none makes the trade profitable on the old and the new
  coins at the same timeframe.
- **New coins, coming back to the gap:** again no different from a fake zone (15m 78.9 % against 79.1 %, 1h 76.9 %
  against 77.6 %, within 10 candles). On 1h a broken level was retested a little more often (85.2 against 81.7) and
  price closed back through it a little more often (56.6 against 53.0).

Limits: the order of prices inside one candle is unknown, so the fill candle can only lose (the 1-minute data could
refine this; not done). Funding is not counted. One definition of entry, stop and target; nothing was tuned
afterwards. The random-price model is simple, so "0.03 R left over" is a rough figure.

## Rerun part 2

    python -I research/fvg/fetch_new.py data/research/fvg_new HOMEUSDT 龙虾USDT
    python -I research/fvg/trade.py <folder of the 14 old coins> data/research/fvg_new
    python -I research/fvg/check_random.py <empty scratch folder>
