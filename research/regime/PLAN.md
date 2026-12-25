# Trend or chop: which label is worth keeping? Rules, written before any result (2026-12-25)

A010 (a shared "is the market trending" agent) is dropped. The operator: "keep whichever is best" of what T01 and T03 have.

| Label | Where it lives | Says "trend" when |
|---|---|---|
| `t01_adx` | T01 `signals.py`, on 4h candles (T01's timeframe) | ADX(14) >= 20 |
| `t03_mtf` | T03 `core/futures/mtf.py`, 15m and 1h (its own default) | EMA 9/21 of both point one way and their mean ADX >= 20 |
| `t03_daily` | T03's daily rule on the bus (`t03.trend.regime`) | the last daily close is above its 50-day average |

## Test
- 24 coins (the two dozen of `research/positioning`), every 4th hour, 2024-12-23 to 2026-12-23, candles closed at that moment only.
- **Main:** how straight is the next 24 h? Efficiency = |last - first| / sum of the hourly steps (1 = a straight line).
  Difference of the mean between "trend" and "chop".
- **Also shown:** the next 24 h return when following the direction the label sees (T01 and T03 MTF: EMA 9 against 21 on 1h;
  daily: long only), in "trend" less in "chop", before fees.
- 95 % interval, resampling whole weeks, all coins of a week together.

**Best** = the largest difference whose interval is above zero in total and which is positive in both years.
If none qualifies: no label knows what comes next. Then each stays what it is today, a note in its own bot, and nothing new is
shared or built. No bot's behaviour is changed by this study either way.
