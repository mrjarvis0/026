# Girke palatna (capitulation reversal) on ETH - written 2026-12-12, before any backtest

**Inspiring event (seen, therefore excluded):** 2026-12-11 14:30-15:00 UTC (20:00-20:30 IST). ETH 15 m fell 3.3 %
in 3 hours with about 4x normal volume, bottomed at 1411.77, then rose 2.7 % in 75 minutes.

**Data:** Binance public 15 m klines, ETHUSDT from the start of its history. Read through the public API.
**Split (by date, the inspiring day excluded):**
- train 2018-01-01 .. 2022-12-31
- validation 2023-01-01 .. 2024-12-31
- holdout 2025-01-01 .. 2026-12-10, looked at ONCE with one frozen rule

**Signal (only bars up to t; evaluated at the close of bar t):**
- drop: close[t] / highest high of the last 12 bars - 1 <= -D
- volume: largest volume of the last 4 bars / median volume of the 96 bars before them >= V
- trigger "green": close[t] > open[t] and close[t] > close[t-1]; or "break": close[t] > high[t-1]
- one signal per 16 bars (4 h)

**Trade:** buy at the NEXT bar's open. Stop = lowest low of the last 4 bars minus 0.1 %. Target = entry +
R x (entry - stop). Otherwise exit at the close after H bars. Both touched in one bar: the stop wins.
**Costs:** 0.10 % fee + 0.05 % slippage per side (0.30 % round trip).

**Grid (all of it, nothing added later):** D 2,3,4,5 %; V 2,3,5; trigger green/break; R 2,3; H 16,32 = 96 rules.
**Choice:** best mean net return per trade on train among rules with >= 100 train trades AND positive mean on
validation. **Pass:** on holdout mean net per trade > 0 with its 95 % bootstrap interval above 0, >= 30 trades.

**Also reported (never used to choose):** how many of the 96 are positive on each part; random entries with the
same stop/target/time exits; the frozen rule on BTC and SOL over the holdout dates; the rule exactly as the
event looked (D 3, V 3, green, R 3, H 32).

**"Find trends like this one" (separate, descriptive):** the 48 closes (12 h) up to 2026-12-11 15:00 UTC,
z-scored log prices; the 100 most correlated non-overlapping past windows before 2026-12-10; what the next 4 h
and 24 h did, next to all windows.

**Prior work:** `research/improve` found that continuation after a big move starts is a coin toss (51-52 %).
This is a different shape (reversal) and was not tested there.
