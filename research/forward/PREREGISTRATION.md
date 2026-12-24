# Forward paper test of FVG and CCZ on HOMEUSDT: rules fixed before the first run (2026-12-23)

Paper only. No order is sent anywhere, no key is read. Candles: Binance USDⓈ-M HOMEUSDT, public REST.

## The two strategies

- **FVG**: the zone is a fair value gap (A009 `fvgs`). Limit at the near edge.
- **CCZ**: the zone is the 1-2 counter candles (research/ccz `patterns`). Price must first get 2 ATR away, then limit at the near edge.
- Stop beyond the far edge by `stop` x ATR. Target: a multiple of the risk, or (CCZ only) the old peak.
- Fill within `wait` candles. Time exit at the close 100 candles after the fill. Stop and target in one candle = stop.
  The fill candle can stop, not win. Cost 0.10 % round trip. Funding is not counted.

## Two arms for each strategy

- **fixed**: the rules as studied. CCZ: 15m, trend rule, wait 50, target old peak, stop 0.1. FVG: 15m, every gap, wait 50,
  target 2R, stop 0.1.
- **tuned**: every day at 00:00 UTC, the setting with the best mean R after cost among the trades **closed** in the 90 days
  before that moment (at least 30 trades). It is used for the signals of that day only.
  - grid: timeframe 15m, 1h; trend rule off, on; wait 50, 200; stop 0.1, 0.5;
    target CCZ: old peak, 1R, 2R; FVG: 1R, 2R, 3R. 48 settings per strategy.

No model is trained. "Tuning" is this choice and nothing else.

## Counting

- Only signals known after the runner first started count as forward results.
- A verdict needs at least 100 closed forward trades in an arm. "Makes money" = the 95 % day-resampled interval of the
  mean R after cost is wholly above 0. Tuned is "better than fixed" only if its interval lies wholly above fixed's mean.
- Before going live the same daily choice is replayed on past data and on random prices. On random prices it must not
  make money; if it does, the code looks ahead and the run is void.
- Changing anything above starts a new forward test with a new start date.
