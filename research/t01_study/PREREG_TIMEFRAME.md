# T01's vote on 1h and 4h, many coins - written 2026-12-23, before the run

The vote has no edge on BTC at 15m and 1h (REPORT.md); its loss is the fee. The operator asks to tune the agent. The one
setting that changes the fee's weight is the timeframe. Question: does the vote lose less per unit of risk on 4h than on 1h?

- Code: T01's own indicators, vote, stops, targets, trailing and size (`replay.py`, unchanged). Thresholds 1.0 (now in use) and 2.1.
- Data: `data/research/rules`, 24 coins drawn with seed 26 from those with two full years; 1h on the first 8 of them (time).
- Fees 0.1 % a side, no slippage. Result per trade in % and in R (R = entry to first stop), each year separately.
- Suggest 4h to the operator only if its R per trade is better than 1h's in both years at threshold 1.0. A suggestion about
  losing less, not a claim that it earns. If a timeframe earns after fees in both years with an interval above 0 (weeks
  resampled), that is reported as a candidate for a forward test, nothing more.
