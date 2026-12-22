# Fair value gaps and breakouts on crypto candles - written 2026-12-22, before any result was seen

Asked by the operator: mark fair value gaps (most important), trend and breakouts on the last 200-300 candles of any
coin and timeframe, check Fibonacci last, then measure on the downloaded data how often price came back.

**Questions**
1. Does price return to a fair value gap more often, or react to it better, than to a fake zone that had no gap?
2. Does a broken swing level get retested, hold or fail differently from a fake level that was never a swing?
3. (Last) Are gaps lying in the 50-61.8 % retracement band better than the other gaps?

**Definitions (fixed, one set, no parameter search).** Closed candles only. Code:
`agents/A009_Technical_Pattern_Intelligence/structure.py`, the same code the chart uses.
- ATR: mean true range of the last 14 candles.
- Bullish gap at candle i: `low[i] > high[i-2]`; zone `high[i-2] .. low[i]`. Bearish: mirror. Known at the close of i.
  Gaps smaller than 0.25 ATR are ignored.
- Swing high: higher than the 5 candles before it and not lower than the 5 after it; known 5 candles later. Low: mirror.
- Trend: last two swing highs and lows both higher = up, both lower = down, else sideways.
- Breakout: the first candle that CLOSES beyond the latest known swing level. A wick does not count.
- Fibonacci leg for a bullish gap: latest known swing low to the highest high since; mirror for bearish.

**Measures**, counted from the candle after the zone or level is known. ATR is the one at that candle.
- Return: price enters the zone (also: reaches its middle, its far edge) within 10, 50, 200 candles. A horizon counts
  only events that have that many later candles.
- Reaction, for touched gaps and retested levels, within 20 candles of the touch: **bounce** = price moves 1 ATR away
  from the near edge; **break** = a close beyond the far edge. The touch candle can only break, never bounce, and if
  one candle does both, it is a break.
- Breakout follow-through, within 20 candles: **went** = 1 ATR beyond the breakout close before a close back through
  the level; **failed** = that close back first.

**Fake zone (the control).** For each real event: 5 other candles of the same coin and timeframe that had no gap
(no breakout) there, chosen at random among the 200 whose 3-candle move is closest in ATR units; same direction, same
distance from the close and same size in ATR units. So it differs from the real one by having no gap (not a swing
level). Random seed 26.

**Data:** T03 research klines, Binance spot, 14 coins (BNB BTC DOGE ENA ETH NEAR ONE PEPE SOL SUI TRX UNI XRP ZEC),
15m and 1h, 2024-11-07 to 2026-11-06, no gaps. 4h and 1d are built from 1h.

**Pass rule, per timeframe and measure.** "Different from fake" only if all three hold: real minus fake is at least
3 percentage points in one direction; the same sign in at least 11 of 14 coins; the same sign in year 1
(to 2025-11-06) and year 2. Anything else is reported as "no different from fake".

**Honesty:** every timeframe and measure is reported. Nothing is tuned afterwards; a changed definition needs data
after 2026-11-06. A return rate is not profit: no fees, stops or entries are tested here. Nothing here licenses an
alert or a trade.
