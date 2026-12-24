# T01's vote by timeframe - result, 2026-12-23

Rules: `PREREG_TIMEFRAME.md`. Code: `timeframe.py`. Numbers: `timeframe.json`. 24 coins on 4h, 8 on 1h, two years.

| threshold 1.0 (in use) | trades | after fees, R | before fees, % |
|---|---|---|---|
| 1h, year 1 / year 2 | 5892 / 6133 | -0.110 / -0.130 | +0.00 / -0.05 |
| 4h, year 1 / year 2 | 4851 / 5563 | **-0.076 / -0.053** | -0.10 / -0.01 |

- The condition written beforehand holds: 4h loses less per unit of risk than 1h in both years. On 15m the fee alone is about
  0.26 R (59 coins, 2026-12-23).
- T01 was therefore moved from 15m to 4h on 2026-12-23 (`active_timeframe`; the operator asked to tune the agents).
- **This is losing less, not earning.** Before fees the vote is about zero or below on every timeframe. The earlier conclusion
  stands: the vote has no information; a new entry idea has to come from somewhere else.
