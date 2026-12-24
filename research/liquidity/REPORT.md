# Liquidity sweeps: report, 2026-12-23

Rules were fixed before the run (`PREREGISTRATION.md`). Full tables: `results.md`. 200 Binance spot coins (13 big ones =
group A, 187 others = group B), 15m candles 2024-12-23 to 2026-12-23. R = the amount risked on one trade.

## Answer

**No verdict passed.** On 1h and 4h neither the sweep alone nor the full setup (sweep, fast break, gap: rule M03) made
money after fees in both groups, and the level did not add anything over a candle with the same wick and no level.

| | 1h, big coins | 1h, others | 4h, big coins | 4h, others |
|---|---|---|---|---|
| Sweep of a strong level, 2R, after fees | -0.20 R | -0.12 R | -0.16 R | -0.08 R |
| ... before fees, real (fake) | -0.05 (-0.00) | -0.02 (-0.01) | -0.08 (-0.01) | -0.03 (-0.02) |
| M03, liquidity target, after fees | -0.02 R (107 trades) | -0.11 R | -0.12 R (129 trades) | +0.06 R [-0.08, +0.19] |

## What this says
1. **A sweep is common, not special.** Price passes a level and closes back so often that the candle after it is a coin toss.
2. **Fees are not the only problem.** Before fees the sweep trade is already about zero or below.
3. **On the 13 big coins at 4h the sweep did worse than the same candle without a level** (-0.07 R, interval -0.12 to
   -0.02): price went on through the level more often. On the other coins this is not there, so it is no rule either.
4. **M03 is much rarer and clearly less bad** (about zero). Its best number, 4h on the smaller coins at 2R, is +0.10 R
   with an interval of -0.005 to +0.22; on the big coins it is -0.03 R. Out of 78 cells one that high is expected by
   chance. It decides nothing.
5. 15m on 40 smaller coins shows a small real difference from fake (+0.03 R), about a sixth of the fees there.

## Checks
- On 24 random price series real minus fake is +0.008 R (sweep, 2R) and -0.006 R (M03): the test does not lean to either side.
- The chart and the test call the same code; cutting the data at any candle gives the same sweeps up to there (test).

## Weak points
- Spot candles, fee 0.10 % the round trip, no slippage or funding: real trades would do worse, most of all on small coins.
- Today's top 200 leaves out coins that died.
- M03's own form (level on 1h, entry on 15m) was not tested; ours has both on one timeframe.
- Thresholds (0.2 ATR for "equal", 1.5 times the average body, 10 candles) are ours and were not searched. Searching
  them now on the same data would only find luck.
- Not tested: a sweep as a filter for another entry, session highs and lows, sweeps together with open interest.

## Use
The marks stay on the chart as a map: where a stop is badly placed, and where price reacted. Not a reason to enter.
