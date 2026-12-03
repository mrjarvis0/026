# Fixed before the 2025–2026 test period is opened (written 2026-12-01)

**Question.** At the top of an hour: will a fast BTC boom of 3 % or more start in the next 4 hours
(and, separately, in the next 24 hours)? Which way?

**Data periods.** Model choice: expanding walk-forward folds testing 2022, 2023 and 2024 (training
from 2020-09). Final test: fit on everything before 2025-01-01, judge 2025-01 .. 2026-11 **once**.

**Feature groups.** market / market+smart / market+smart+whale (`signals.py`). **Models:** logistic and
boosted trees; one is picked by mean validation precision of the full feature set over the three folds,
and used for all comparisons. Alert = score above the 97th percentile of training scores; one alert per
horizon. Direction: the same model family fit on hours that were followed by a boom.

**Pass criteria on the test period** (95 % intervals by resampling whole days):
1. *Warning:* lower bound of precision at least 2x the base rate.
2. *Smart money helps:* precision(market+smart) minus precision(market) has a lower bound above 0.
3. *Whales help:* precision(all) minus precision(market+smart) has a lower bound above 0.
4. *Direction:* lower bound of up/down accuracy above 50 %.

Fewer than 30 alerts: "not enough evidence". No pass is claimed from validation numbers.

**Known biases, stated in advance.** The tracked wallets are today's lists (chosen with hindsight);
exchange wallet labels did not necessarily hold in 2020; CoinMetrics flows are revised estimates.
