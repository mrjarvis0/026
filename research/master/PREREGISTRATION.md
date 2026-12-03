# Master test, fixed before it is run (written 2026-12-01, before the 5-coin data was examined)

**Coins:** BTC, ETH, BNB, XRP, SOL. **Period:** 2021-12-01 .. 2026-11-30.

**Question.** At the top of an hour: will a big fast boom start in the next 4 h (and, separately, 24 h)?
Which way? "Big" for a coin = 3 % x (its median daily range / BTC's), measured on 2021-12..2023-12 only,
never below 3 %.

**Features.** Per coin: price, volume, taker flow, funding, open interest (`signals.build` market group)
plus BTC's own last-hour and 4-hour return and range. Nothing from the future (tested).

**Model.** One pooled model over the five coins: logistic or boosted trees, chosen by mean precision on
2024 (fit on data before 2024). Alert = score above the 97th percentile of training scores; one alert per
coin per horizon.

**Test:** fit on everything before 2025-01-01, judge 2025-01..2026-11 once, per coin and pooled.
Pass criteria (95 % intervals by resampling whole days):
1. Warning: lower bound of precision >= 2 x the coin's base rate.
2. Calm warning: the same, only on calm hours (last hour < usual range and volume, moved < 0.5 %).
3. Direction: lower bound of up/down accuracy on booms > 50 %.
A simple rule (widest 24 h range, top 3 %) is reported beside the model. Fewer than 30 alerts: "not
enough evidence".

**Known limits, stated in advance.** 2025-2026 BTC and 2025-12..2026-11 ETH were already looked at in
earlier studies; BNB, XRP and SOL are the clean coins. The five coins were picked by today's size
(survivorship). Coins move together, so they are not five independent tests.
