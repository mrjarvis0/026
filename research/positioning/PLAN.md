# Crowding study: rules, written before any result was looked at (2026-12-25)

Operator: put the plan of A017 (derivatives) into A005: "how much is that for this coin?", with proper research.

## The question
A005 already shows funding, open interest and long/short live. A number alone says little (is 0.01 % funding much?).
1. Can A005 say how unusual a value is **for this coin**?
2. When it is unusual, does anything different follow: a bigger move, or a move to one side?

## The measure (the same code live and here: `agents/A005_Market_Data_Intelligence/core/crowding.py`)
| Metric | Value | Compared with the coin's own |
|---|---|---|
| `funding` | funding rate paid, brought to 8 hours | last 90 days |
| `oi_change` | open interest in coins now, against 24 h before | last 30 days, every 2 h |
| `long_short` | long / short ratio of all accounts | last 30 days, every 2 h |

30 days, because Binance's live list ends there. `above_pct` = share of the coin's own past values below the present one
(equal values count half: funding sits at exactly 0.01 % for weeks). **Extreme:** at least 95 % of the past strictly below
(`high`) or strictly above (`low`). An event is the entry into an extreme; the same state of the same
coin counts again only after 24 h.

## Data
- Funding: 1h candles and funding of the rule exam, about 185 coins, 2024-12-23 to 2026-12-23.
- Open interest and long/short: Binance's public archive, same two years, 12 coins: BTC, ETH and ten that no earlier
  study here has touched (DOGE, SUI, UNI, AAVE, NEAR, HBAR, TRX, BCH, XLM, APT).
- A value stamped 02:00 is used from 03:00 on (it is published some minutes late). Price: open of the 03:00 candle.

## Outcomes, 24 h after the event
- **Size:** absolute 24 h return, divided by the coin's own average absolute 24 h return of the 30 days before. 1 = a usual day.
  Compared with hours of the same coin at the same turbulence (fifth of its own 24 h range), so that "it was already
  wild" does not count as news.
- **Side:** 24 h return less the average of all coins in the same hours.

## When something counts as proven
6 states x 2 outcomes = 12 tries. All three must hold:
1. the 99.6 % interval (0.05 / 12, resampling whole weeks) leaves out "no difference";
2. both years, each alone, point the same way;
3. for side: the average is beyond 0.10 % (fees in and out).
Anything else is "not proven" and the screen says so. No setting is changed after the run. Tries added later are marked.

## What gets built whatever comes out
The percentile (it is arithmetic, not a forecast) with the result of this study beside it. No probability, no advice.

---
# Added after the first run, before the second (2026-12-25)
One of the 12 passed: `oi_change` high -> bigger moves (0.18 of a usual day more than hours of the same turbulence, 99.6 %
interval 0.02 to 0.36). The placebo runs were called proven in 6 of 480 cases (1.3 %, not the 0.4 % meant), so with 12
tries there is about one chance in seven that this pass is luck. It is therefore tried **once** on 12 coins it has not seen:
SOL, XRP, BNB, ADA, LINK, AVAX, LTC, DOT, FIL, ETC, ARB, OP. Only this one question. **Confirmed** = the 95 % interval is above
zero and both years are positive. The weeks are the same as in the first run, so this is new coins, not new time.
