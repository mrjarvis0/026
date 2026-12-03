# Fixed before the holdout is opened (written 2026-11-30, after validation and stress tests only)

**Recipe, identical for all six timeframes.** Boom score: boosted trees fit on train; alert when the
score is in the top 2 % of train scores; one alert per symbol per horizon. Direction: logistic
regression fit on train booms; every alert gets a side (no "only when sure" filter in the verdict).
Features, labels (k = 3, floors in `explore.CONFIGS`) and splits as in the code. Nothing is refit on
validation.

**Pass criteria, per timeframe** (95 % intervals by resampling whole days; entry one bar late):
1. *Boom warning:* the lower bound of (share of alerts followed by a boom) is at least 2x the usual rate.
2. *Direction:* among alerts followed by a boom, the lower bound of the share with the right side is above 50 %.
3. *Money:* the lower bound of the mean move toward the alerted side, held to the horizon, minus 0.30 %
   cost, is above zero.

Fewer than 30 alerts (or 30 booms for 2): "not enough evidence", never a pass.

**What a pass would still not mean.** The 15 coins were picked by volume at the end of the data
(survivorship); history covers about two years; a holdout is one period, not the future.
