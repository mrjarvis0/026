# Does a daily trend gate rescue T01's entries? - written 2026-12-09, before the run

Same replay, data, split and fees as `PREREGISTRATION.md` (fee 0.1 % per side, fee gate on, no slippage in the headline).

**Trend condition** (from the daily rule that passed `research/trend`): the last COMPLETED day's close is above
its 50-day average. A bar of day d uses day d-1 only.

**Variants, each at threshold 1.0 and 2.1:**
- V0: T01 as it is.
- V1: T01 may open a position only while the trend condition holds.
- V2: V1, and an open position is also closed at the next open when the condition turns off.
**References on the same bars:** TREND ALONE (long while the condition holds, cash otherwise, 0.1 % per side),
buy and hold, do nothing (1000).

**Decisions (fixed now):**
1. A variant "works" only if on HOLDOUT its per-trade mean after fees is above 0, its total is above 0 and the
   95 % bootstrap interval of the mean trade is above 0.
2. A variant "helps" if its holdout total beats V0 at the same threshold.
3. If no variant beats TREND ALONE on the holdout total, the T01 vote adds nothing to the trend rule: the
   recommendation is to replace T01's entry, not to gate it.
Everything is reported; nothing is tuned afterwards.
