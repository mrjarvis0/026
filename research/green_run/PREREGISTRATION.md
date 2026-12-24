# Green-run pullback: rules fixed before the first run (2026-12-23)

The operator's idea: a coin with 8+ green candles (1-2 red ones allowed in between) is in an up trend. When the top
gives 2 or 3 red candles, buy when price comes back to (a) a fair value gap of the run, or (b) the 1-2 red candles
inside the run. Both together. Long only. Paper only: public candles, no key, no order.

## Data

Binance spot, the 200 USDT pairs with the most 24 h volume on the day of the download (stablecoins, fiat, wrapped,
staked and gold tokens left out). 15m candles, last 2 years or from listing, closed candles only. 1h and 4h are built
from them.

Added after the first download list, before any result on real prices: it held 33 tokenized stocks and funds and two
stablecoins (U, RWUSD). They are left out and the next coins by volume take their place.

## The rules

- **Green**: close above open. Everything else counts as red.
- **Run**: starts with a green candle. A pause of 1-2 reds keeps it going. It ends at the third red in a row, or when a
  candle closes below the run's first low.
- **Signal**: the K-th red in a row, when the run already has N greens. Known at that candle's close.
- **Zones** of the run, before the pause that gave the signal:
  - FVG: a rising fair value gap (A009 `fvgs`), all three candles inside the run.
  - RED: a pause of 1-2 red candles, from their high to their low.
  - A zone counts only if price had moved wholly above it and had not come back to it by the signal. Each zone is
    offered once.
- **Trade**: limit buy at the zone's top from the next candle. Stop below the zone's bottom by `stop` x ATR(14).
  Target: the run's high, or a multiple of the risk. Exit at the close 100 candles after the fill. Stop and target in
  one candle = stop. The fill candle can stop, not win. Cost **0.20 %** round trip (Binance spot, 0.10 % a side).
  No slippage counted (so results are a little too good).

## His rules (not tuned)

15m, N=8, K=2, every zone, wait 50 candles, stop 0.1, target the run's high, no minimum stop distance. Also shown on 1h.

## Tuning

Grid, 1152 settings for each strategy: timeframe 15m, 1h, 4h; N 6, 8, 10; K 2, 3; every zone or only the nearest;
wait 50, 200; stop 0.1, 0.5; target run high, 1R, 2R, 3R; skip trades with a stop closer than 1 % (no, yes).

- Every third coin in volume order is **unseen**. Signals before 2026-05-01 are **train**, after it **test**.
- The setting is chosen on train coins in train months (at least 200 trades, best mean R after cost).
- It is judged once on unseen coins in test months.

## What passes

- **Makes money**: on the judged part, the 95 % interval (resampling whole weeks) of the mean R after cost is wholly
  above 0, and the same run on random prices does not pass.
- **"Price comes to the zone with higher chance"**: against fake zones (the same distance below the signal close and
  the same height, in ATR, copied onto another signal of the same coin and timeframe): share that came back within the
  wait, and R. Real minus fake, on the judged part.

## Known weaknesses, stated in advance

The coins are picked by today's volume, so coins that died are missing and coins that rose are in: this flatters a
buy-only strategy. FVG and red-candle zones were already tested without the run filter (research/fvg, research/ccz):
neither made money. The new thing here is the run filter and the 200 coins.

## Change to the control, made after the first real run (2026-12-23)

The first run copied each fake zone onto any other signal of the coin. Real zones crowd into the wild signals, so fakes
were asked in calmer times, where the fee is a larger share of the risk: real looked better than fake for that reason
alone (fake fee 0.650 R against 0.582 R, ATR 0.59 % against 0.65 %). Random prices cannot show this: their volatility
never changes. Now a fake zone moves to another real zone's signal, and real is compared with fake **before fee**.
The strategy, the grid, the split and the money rule are unchanged.
