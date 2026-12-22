# FVG traded, and two coins never seen - written 2026-12-22, before any of these numbers were computed

Operator: download all data of new coins (HOMEUSDT, 龙虾USDT), apply the same strategy, and test so that the truth
about fair value gaps comes out. Gap, trend, fib and fake-zone definitions are those of `PREREGISTRATION.md`.

**Data.** New: HOMEUSDT and 龙虾USDT, Binance USDT-M perpetual, listing (2025-06-10, 2026-03-11) to 2026-12-21,
checksum-verified archives from data.binance.vision; 4h and 1d built from 1h. Old: the 14 spot coins of the first
study. The trade below has not been computed on either.

## A. The first study's measures on the two new coins
"Different from fake" only if real minus fake (pooled) is at least 3 points, its 95 % interval from resampling whole
days excludes 0, and both coins have the same sign.

## B. The gap as a trade, old coins and new coins separately
- Entry: limit order at the near edge of the gap, waiting at most 50 candles; not reached = no trade.
- Stop: the far edge, 0.1 ATR beyond. Risk R = entry to stop.
- Target: 2R (main) and 1R. Time exit at the close 100 candles after the fill.
- The fill candle can hit the stop but not the target. A later candle holding both counts as the stop.
- Cost: 0.10 % of the entry price for the round trip (assumed futures taker fee and slippage). Funding not counted.
- Bearish gaps are shorted (for the spot coins this assumes a perpetual).
- Control: the same trade on the 5 fake zones of each gap.
- Reported: trades, target hit %, average R before and after cost, and real minus fake with a 95 % interval (days
  resampled whole, because coins move together).

**Verdicts.** "The gap adds something": real minus fake after cost, interval above 0. "The gap makes money": the real
trades' average R after cost, interval above 0.

## C. Popular filters, chosen now and no others
Gap size 0.25-0.5 / 0.5-1 / over 1 ATR; strong volume (middle candle at least 2 times the average of the 20 before)
or not; with / against / sideways trend; inside / outside the fib 50-61.8 % band. A filter counts only if it passes
a verdict on the old coins AND on the new coins, same timeframe. About 40 looks per group, so single hits are
expected by chance.

Nothing is tuned afterwards.
