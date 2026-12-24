# Liquidity sweeps on crypto candles - written 2026-12-23, before any trade result was computed

Asked by the operator: mark yesterday's high and low, equal highs and lows and sweeps on the chart, then test them on 1h
and 4h with fees. Seen so far: only how many levels and sweeps a chart holds. No return, win rate or profit.

**Definitions** (`docs/rules/02-liquidity.md` L01, L02, L03, L06; `09-setups.md` M03), one set, no search. Code:
`agents/A009_Technical_Pattern_Intelligence/liquidity.py`, the same code the chart uses.
- Levels: swing high/low (5 candles each side); equal highs/lows (within 0.2 ATR, no close beyond between them);
  the finished UTC day's and week's high/low. "Strong" = all but the single swing.
- Sweep: price goes past an untouched level and closes back inside on that candle or the next. A sweep below points
  up, a sweep above points down. A level counts once. Several levels swept by one close are one event, filed under
  the strongest: week, day, equal, swing.

**Test 1, the sweep alone.** Enter at the close that confirms it. Stop 0.1 ATR beyond the wick. Targets 1R and 2R.
Close after 100 candles.

**Test 2, M03 (sweep, fast break, gap), strong levels.** Within 10 candles after the sweep a fast candle (body at least
1.5 times the average of 20 and 60 % of its range) closes beyond the last swing and leaves a gap of 0.25 ATR or more.
Limit order at the near edge of the gap for 10 candles. Stop 0.1 ATR beyond the wick. Targets 1R, 2R, and "liquidity":
the nearest untouched strong level on the other side (else the nearest swing), 0.1 ATR before it, only when that is
at least 1.5R away. Level and entry are on the same timeframe (the rule's 1h level with a 15m entry is not tested).

**Cost** 0.10 % of the entry price for the round trip (perpetual taker fee); no slippage or funding. A candle that holds
both stop and target counts as the stop.

**Fake trades (the control), 5 for each real one, seed 26.**
- Test 1: another candle of the same coin and timeframe with no sweep that way, chosen among the 200 whose distance
  from the close to the wick end is closest in ATR. Same entry, stop and targets. So it has the wick but no level.
- Test 2: another candle among the 200 with the closest 3-candle move; same order distance, risk and target in ATR.

**Data:** Binance spot, 15m candles 2024-12-23 to 2026-12-23, already on disk; 1h and 4h built from them.
Group A: 13 coins (BNB BTC DOGE ENA ETH NEAR PEPE SOL SUI TRX UNI XRP ZEC). Group B: the other coins of the
green-run study's list of 200. 15m uses group A and 40 coins of B drawn with the seed; 1h and 4h use all.

**Method check first:** the same test on 24 random price series. What real minus fake shows there is the test's own
tilt.

**Verdicts, 1h and 4h; 95 % intervals from resampling whole days.** Main cells: test 1 strong levels at 2R, test 2
at the liquidity target.
- "Makes money": average R after cost, interval above 0 in A **and** in B.
- "The level adds something": real minus fake, interval above 0 and above the random-price tilt, in A **and** in B.
Everything else (15m, 1R, each kind of level) is reported and decides nothing.

**Honesty:** nothing is tuned afterwards. Today's list of 200 coins leaves out coins that died. A pass would allow a paper
trade, never a real one.
