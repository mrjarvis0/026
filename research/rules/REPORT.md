# The exam of the rule book: report, 2026-12-23

Rules were fixed before the run (`PREREGISTRATION.md`). Every table: `results.md`. The verdict of each rule, in plain
words: `docs/rules/STATUS.md`. 200 Binance spot coins, 1h candles 2024-12-23 to 2026-12-23, 4h and 1d built from them.

## Answer

**No rule passed.** 232 rules that name a side, three timeframes, 626 pairs with enough trades to be tried.

| | loses after fees | no proven gain | too few cases | passed |
|---|---|---|---|---|
| 1h | 121 | 108 | 0 | 0 |
| 4h | 10 | 208 | 4 | 0 |
| 1d | 9 | 177 | 31 | 0 |

So no rule has the right to suggest a trade. T01 writes down what the rules say; it does not act on them. The safety rules
(fees, reward, losing streak, open risk, drawdown) need no exam: they are arithmetic, and they are enforced.

## What this says
1. **On 1h more than half of all rules lose money after fees**, and before fees they do no better than the same trade
   after a similar move. Knowing 200 patterns does not beat the fee.
2. **Fewer edges stood out than chance alone would give** (0.9 to 1.4 % above their interval, 2.5 % expected). There is
   no hidden group of good rules here.
3. **Daily trend rules came closest**: Supertrend +0.19 R, SMA50 +0.09 R, chandelier exit +0.11 R after fees, intervals
   above 0 over the two years together. But the same trade after a similar move did nearly as well (coins mostly fell and
   the short side earned), so the rule itself is not proven. It agrees with the earlier daily SMA50 result on BTC and ETH.
4. **One to watch, not to use:** three shrinking pushes on the daily chart (W05): +0.38 R, both years positive, but only
   142 trades. The best of 668 cells always looks good. It needs new data.
5. Named favourites: liquidity sweep -0.07 R (1h), order block -0.05 R (1h), engulfing -0.05 R (1h), the ICT 2022 setup
   -0.11 R (1h). On 4h all four are about zero.

## Why no rule passed (added 2026-12-23)
| | average of all rules before fees | fee | error bar of a rule (half) | a rule needed about |
|---|---|---|---|---|
| 1h | -0.001 R | 0.042 R | 0.04 R | 0.12 R |
| 4h | +0.010 R | 0.019 R | 0.08 R | 0.22 R |
| 1d | +0.024 R | 0.007 R | 0.16 R | 0.42 R |

- **1h: there is nothing there.** Before any fee the rules are a coin toss, and for 65 % of them the data rule out even
  0.05 R. The fee then takes 0.04 R from every trade.
- **4h: the fee is small, the rules are still about zero** (middle 80 % of the edges: -0.04 to +0.05 R).
- **1d: two years are too short to know.** Only a rule earning 0.4 R a trade could have passed.
- So it is not one bug or one bad setting. Price patterns that everyone can see carry almost no direction on liquid coins.

## Training on real data (rules: TRAINING.md, numbers: training.json)
Learned on year one, looked at once on year two. **None of the five passed.**

| | year one (learned) | year two (new) | 95 % |
|---|---|---|---|
| 4h, ten best tuned rules | +0.22 R | -0.02 R | -0.08 to +0.04 |
| 4h, all rules, ridge | +0.73 R | -0.07 R | -0.26 to +0.12 |
| 4h, all rules, boosted trees | +1.63 R | +0.21 R | -0.34 to +0.77 |
| 1d, ten best tuned rules | +0.29 R | +0.03 R | -0.04 to +0.10 |
| 1d, all rules, ridge | +1.50 R | +0.05 R | -0.27 to +0.38 |

The left column is what a backtest video shows. On random prices the same training "earned" +0.17, +0.60 and +1.70 R in
year one and nothing in year two: a good past result is what training makes, not what the market gives.

## Checks
- Random prices, ten batches of 12 series: no pass, 5.7 % of the edges outside their interval (5 is right). A first check
  in one batch showed 13.6 %; why, and what was changed before the real run, is in the pre-registration.
- No rule looks ahead: each is computed again on charts cut at four places, on three timeframes, and must say the same.

## Weak points
- One trade shape for all (stop 2 ATR, target 4 ATR). A rule that needs its own stop and target can fail here unfairly;
  sweeps, gaps, CCZ and the green run were also tested in their own shape, and failed there too.
- Today's 200 coins: coins that died are missing. Spot candles, no slippage, no funding cost.
- Two years, mostly falling for small coins. Daily rules have few independent moments (13 blocks a year).
- One set of settings per rule. Searching for better ones on this data would only find luck.
- 20 rules without a side and 127 without code were not examined; `docs/rules/STATUS.md` says why for each.

## Next
Do not tune these rules on this data. Useful from here: let T01 collect paper trades with the witnesses in the diary, and
look after 100 or more closed trades whether any witness separated winners from losers. W05 and the daily trend rules can
get a forward test with rules frozen today.
