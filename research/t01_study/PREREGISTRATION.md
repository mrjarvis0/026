# Which entry threshold pays? - written 2026-12-09, before any result was seen

**Question:** T01 buys when its vote score reaches `net_threshold`. Replaying T01's own code on past BTC data,
does any threshold make money after fees, and is the app's current 2.1 one of them?

**What is replayed (T01's real modules, no copies of their rules):** `indicators.compute_all`, `signals.generate_signal`
(score per closed bar), `risk.position_size / stop_loss_price / take_profit_price / maybe_trail_stop /
target_worth_it`, `fees`. App defaults: 1000 start, 2 % risk per trade, ATR stop 1.5 x and target 3 x,
trailing 1.5 %, one position at a time, 0.1 % fee per side, fee gate (target >= 3 round trips) ON.

**Replay assumptions:** decide on a closed bar, fill at the NEXT bar's open; stop and target checked on the
next bars' high/low (both in one bar: the stop wins; a gap fills at the open); the trailing stop moves after a
bar closes; a sell signal exits at the next open. The learned filters (reflection, self-tune) are NOT replayed.

**Data:** BTC/USDT 1-minute history 2024-01-01..2026-10-27 grouped into 15-minute and 1-hour bars.
**Split by bars:** first 60 % = train, last 40 % = holdout.
**Thresholds tried:** 1.0, 1.5, 2.0, 2.1, 2.5, 3.0 (nothing else is varied).

**Rule for the answer:** T* = the threshold with the best expectancy per trade on TRAIN among those with at
least 100 train trades. T* is then judged on HOLDOUT only. It "works" only if on holdout the expectancy per trade
is above 0, the total result is above 0, AND the 95 % bootstrap interval of the mean trade is above 0.
Secondary views, reported but not used to choose: +0.05 % slippage per side; fee gate OFF; threshold 2.1 as it is.
Always shown beside them: do nothing (1000) and buy and hold over the same bars.

**Honesty:** every threshold, both timeframes and both halves are reported. Nothing is tuned afterwards. A pass
licenses paper trading only.
