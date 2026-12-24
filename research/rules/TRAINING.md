# Training on the rules - written 2026-12-23, before any of these numbers were computed

The exam (REPORT.md) passed no single rule. The operator asked to find out why, and to tune and train on real data. Two
honest ways are left: choose the settings of single rules, or combine all rules. Both learn on the first year only
(2024-12-23 to 2025-12-22) and are looked at once on the second (to 2026-12-23).

**What is not clean.** The exam already showed the second year's result of every rule with the standard trade. Nothing
below uses those numbers: every choice is made by a formula on the first year. A pass here still needs new data.

**Data:** the exam's 200 coins; 4h and 1d candles. 1h is left out: before fees its rules are at -0.001 R on average and
65 % of them are shown to have less than 0.05 R, so there is nothing to tune.

**Way 1, tuned rules.** For each rule with a side: follow it or trade against it, stop 1, 2 or 3 ATR, target 1, 2 or 4
times the risk, else close after 50 candles (4h) or 20 (1d): 18 settings. Kept: settings with 100 trades or more in year
one. For each rule its best setting by t (average R after 0.10 % cost over its error, blocks of time as in the exam); then
the 10 rules with the highest t. Test: all their trades of year two together.

**Way 2, all rules together.** A ridge regression from what all rules say (an event counts for 3 candles) to the result of
a long and of a short trade (stop 2 ATR, target 4 ATR), penalty 1000, inputs scaled. The last 60 candles of year one are
left out so no trade reaches into year two. Trade in year two when the predicted R after cost is above the 98th percentile
of year one's predictions, long or short. The same with gradient boosted trees (scikit-learn, 200 trees, 15 leaves, on 60,000
candles drawn with seed 26) for 4h.

**Pass, for each of the five:** year two's average R after cost and its edge over the same trade after a like 3-candle
move, both 95 % intervals above 0. Five looks, so a pass at the very edge counts as chance.

**Method check:** both ways on 24 random series, 4h; neither may pass.

Whatever passes may be tried on paper by T01, never with real money. Nothing is tuned after this.
