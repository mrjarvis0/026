# The exam of the rule book - written 2026-12-23, before any result was computed

The operator wants every rule in the system and the agents to work by them. So every coded rule that names a side takes
the same exam, and only a rule that passes may suggest a (paper) trade. Seen so far: how often the rules speak on one
coin (SOL). No return of any rule from this set.

**Rules:** all rules in `agents/A009_Technical_Pattern_Intelligence/rulebook/` of kind "event" or "state", as they stand.
Standard settings from the sources or our rule files; none was searched on our data. A state counts on the candle where
it changes to a side.

**The same trade for all.** Enter at the close of the candle where the rule speaks, in its direction. Stop 2 ATR, target
4 ATR, else close after 50 candles (1h, 4h) or 20 (1d). R = the 2 ATR at risk. A candle with both stop and target counts
as the stop. Cost 0.10 % of the entry for the round trip (perpetual taker fee); no slippage, no funding.
This asks one question: does the rule know the direction? Setups have their own stops and targets, so a rule can fail
here and still be useful for something else (a target, a warning, a filter).

**Control.** The same trade on every candle of the same coin, timeframe and year whose last 3-candle move was alike (ten
equal groups by move in ATR). "Edge" = the rule's result minus that average, before cost. It removes what the market did
anyway: a falling year makes every short look clever.

**Data.** About 200 Binance spot coins (the green-run study's list), 1h candles with volume and taker buying, 2 years to
2026-12-23, plus funding rates; 4h and 1d built from 1h. First year = learn, second year = check. 15m is left out: there
the fee alone is about 0.1 to 0.2 R.

**Error bars.** Trades of one time overlap and coins move together, so whole blocks of time are the unit: 7 days (1h),
14 days (4h), 28 days (1d). Means are ratios over blocks, intervals from Student's t.

**A rule passes on a timeframe only if all hold:**
1. First year: average R after cost above 0, with a one-sided p below 0.05 after Holm's correction for every rule and
   timeframe tried together; and the edge's 95 % interval above 0.
2. Second year: average R after cost and edge, both 95 % intervals above 0.
Rules with fewer than 100 trades in the first year are not tried and show as "too few".

**Method check first:** the same exam on random price series. No rule may pass there, and about 5 % of the edges may lie
outside their 95 % interval.

*Added 2026-12-23, still before any real result:* the first check (60 series, one batch) passed no rule but put 13.6 % of
the edges outside. Many rules are cousins and are wrong together, so one batch is one draw, not 592. The check now runs
ten separate batches of 12 series and looks at the average. If that is above 7 %, every interval and p of the real run is
widened by the factor that brings it to 5 %.

**Honesty.** Everything is reported. Nothing is tuned afterwards; a changed rule needs new data. Today's list of coins
leaves out coins that died. Passing allows a paper trade as a suggestion, never a real one.
