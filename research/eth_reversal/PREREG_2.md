# Second test: the bounce without a tight stop - written 2026-12-12, AFTER PREREGISTRATION.md failed

**What is already known (so this is weaker evidence than a first test):** the 96 stop/target rules all lost on
train, validation and holdout. Diagnostics on 2018-2024 showed price does rise after large dumps over 24 h, and
that 63 % of trades were stopped out first. **The holdout has been read once**, for the stop/target rules; this is a
second read of 2025-26, so a marginal pass counts for little. BTC and SOL, which played no part in choosing
anything, are the more independent check.

**Rule family:** signal as before (drop D in 3 h, volume V x, green trigger); buy at the next open; sell at the
close 24 h later (96 bars); an optional disaster stop S below entry. One position at a time: signals during a
position are ignored. Costs 0.30 % round trip.
**Grid:** D 3,4,5 %; V 2,3; S 5 %, 8 %, none = 18 rules.
**Choice:** best mean net return per trade on train (2018-2022) with >= 100 trades and positive validation
(2023-2024).
**Pass:** holdout mean net per trade > 0 AND the lower end of a month-block bootstrap 95 % interval > 0
(dumps cluster inside crashes, so trades are resampled by calendar month, not one by one), >= 30 trades.
**Reported:** all 18 rules on every part; random entries with the same exit; the frozen rule on BTC and SOL.
