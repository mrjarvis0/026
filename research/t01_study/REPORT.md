# T01 entry threshold - result (2026-12-09)

Rules and the pass condition: `PREREGISTRATION.md` (committed before the run). Code: `replay.py`, `check.py`, tests in `test_replay.py`.

**Answer: no threshold pays, on 15-minute or 1-hour bars, in either half.** The pre-registered rule picked 3.0 (15 m) and 1.0 (1 h): both lose on the holdout.

| 15 m, holdout (BTC fell 28 %) | trades | win % | before fees | after fees | result on 1000 |
|---|---|---|---|---|---|
| threshold 1.0 | 1476 | 30.6 | -0.011 % | -0.210 % | -647 |
| threshold 2.1 (the app) | 634 | 30.3 | -0.025 % | -0.225 % | -380 |
| threshold 3.0 | 256 | 28.5 | -0.055 % | -0.255 % | -196 |

Higher thresholds lose less only because they trade less. 1 h bars at 2.0/2.1 came closest (-0.10 % per trade, interval -0.25..+0.04 %), still negative, and negative with slippage.

**Why:** before fees every threshold earns about 0. The fee is 0.2 % per round trip.
- Random entries with the same stops, targets and fees: gross -0.01..+0.00 %, net about -0.20 % per trade: T01 looks like them.
- Mean move of the next 16 bars after a score of 2 or more: -0.011 %; after a low score -0.05 %. The vote has almost no information.
- So the replay has no hidden bias against T01, and the loss is fees on a signal without edge.

**Limits:** BTC only, one 2.8-year history, learned filters (reflection, self-tune) and the T03 veto not replayed, fills at the next open without slippage unless stated, stop wins when one bar touches both.

## Does a daily trend gate rescue it? (rules: PREREG_GATE.md, run 2026-12-09)
No. Holdout (BTC -28 %): T01 at 2.1 loses 380$; gated by the 50-day condition it loses 202$ with the same
-0.20 % per trade, i.e. it only trades less (334 trades instead of 634). Exiting when the trend turns off changes nothing.
The trend rule alone ends the holdout at 1072.6 (+7 %), buy and hold at 717. On the train half (a bull run) it
ends at 1749 against 2668 for holding: the rule gives up part of a rally.
Pre-registered conclusion: the T01 vote adds nothing to the trend rule; replace T01's entry, do not gate it.
