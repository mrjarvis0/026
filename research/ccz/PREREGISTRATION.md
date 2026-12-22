# Pullback to the counter candles ("order block" idea) - written 2026-12-22, before any of these numbers were computed

Operator: in a trend, one or two candles of the other colour appear inside a run; price goes to its peak, comes
back to touch them and goes on. The same upside down in a down trend. Test it on HOMEUSDT from 2025-12-21 15:00 to
2026-12-21 18:45 and match the same rule on other coins. Rules agreed in chat ("haan same") before the run.

**Pattern (up; down is the mirror).**
- Trend up (A009 swings: higher high and higher low) at the candle where the pattern is complete.
- At least 3 green candles, then 1 or 2 red, then green candles again, one of which makes a new high over the run.
  That candle is the "known" candle. Green = close above open; a candle closing where it opened is neither.
- Zone: the red candles, high to low. ATR(14) of the known candle is one "average candle".

**Trade.**
- Price must first be 2 ATR above the zone (the peak). If it breaks below the zone before that, no trade.
- Then a limit buy at the top of the zone, placed from the next candle; it has until 50 candles after the known
  candle. Not reached = no trade.
- Stop 0.1 ATR below the zone. Target: the highest price before the fill (the old peak). Time exit at the close 100
  candles after the fill. The fill candle can hit the stop but not the target; a later candle holding both is a stop.
- Cost 0.10 % of the entry for the round trip (assumed). Funding not counted.

**Control.** For every pattern, 5 fake zones: candles with no pattern, same trend direction, also a new 4-candle
high, 3-candle move closest in ATR units; zone as far below the close and as tall. Same trade rules.

**Data.** HOMEUSDT and 龙虾USDT (perpetual, to 2026-12-21) and the 14 spot coins of the FVG study (to 2026-11-06).
15m, 1h, 4h, 1d. HOME is also reported for the operator's window alone. The window 15:00-18:45 on 2026-12-21 is
shown as the example; it is not evidence.

**Reported separately.** (a) How often: of the zones that saw the peak, how many price came back to; of those
trades, how many reached the old peak before the stop. (b) Money: average R per trade after cost. R = the amount
risked. Intervals: 95 %, whole days resampled.

**Verdicts.**
- "Makes money": real trades' average R after cost, interval above 0.
- "The counter candles add something": real minus fake after cost has its interval wholly above the interval of the
  same measure on random prices (`research/fvg/check_random.py` data). Without the random run no such claim.

Also shown, no verdict: up against down, 1 red against 2. No other filters. Nothing is tuned afterwards.

## Added after looking at the example day, before any result of the test was computed
The operator's own example (HOME, 21 Dec 2026, 15:00-18:45 India time, a near-vertical pump) fails two rules above:
no higher-high / higher-low trend had formed yet, and the return to the red candles took more than 50 candles.
So a second version is run and both are reported:

- **A (above):** swing trend required, waits 50 candles.
- **B (as the example shows):** no swing-trend condition (the run is the trend), waits 200 candles. The fake zones
  drop the trend condition too. Everything else the same. No third version.

## Addendum 2: two red candles in one trend, written 2026-12-22 before this count was run
Operator: in the example there are two places with a red candle; how often does price come back to the second (deeper) one.

- **Two-zone trend:** two patterns of the same direction with only trend-colour candles between the two pauses (so one
  unbroken run), zones not overlapping. "Red 1" = the later pause, nearer the peak. "Red 2" = the earlier one, deeper.
- Counted from the later pattern's known candle, no swing-trend condition (version B). Price must first get 2 ATR away
  from red 1 without breaking it, as in `count.py`. Then: back to red 1, and on to red 2, within 50, 200, ever.
- Control: the same two distances and heights on the matched candles with no pattern.
- Up and down reported apart. A count only: no trade, no verdict on profit.
