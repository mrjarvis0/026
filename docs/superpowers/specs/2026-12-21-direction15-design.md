# 15-minute direction tool (HOME first, any coin later) - short design

Date: 2026-12-21. Status: waiting for operator approval. Nothing below is built yet except the recorder.

## Intent
Operator trades by hand. He wants a tool that, every 15 minutes, says where a coin is likely to move
(UP / DOWN / NO CALL) from the order book and trade flow, and a rule that works on other coins too.
Target set by the operator: right at least 6 times in 10.

## Goals
- Every quarter hour (:00 :15 :30 :45 UTC) print one line per coin: UP, DOWN or NO CALL, with the numbers behind it.
- Log every call, then score it 15 minutes later against the real price. Running scoreboard.
- One frozen rule, no per-coin fitting, so it can be tried on any coin the operator names.

## Non-goals / anti-goals
- Not a trade signal, no orders, no sentinel path touched.
- No claim of "works" from the first days of HOME data. A rule that fits one coin's one pump is a story, not a result.
- Whale wallets (on-chain top 10) are a separate piece, waiting for an Etherscan key from the operator.

## Approaches considered
1. **Frozen vote rule on recorded order-book/flow features (chosen).** Few signs (book imbalance, taker buy share,
   net big buys, OI change, liquidations, last-15-min price move) vote; strong agreement = call, else NO CALL. No fitting,
   so nothing to overfit, and the same rule runs on every coin. Trade-off: simple rules may simply not beat chance.
2. Fitted model (logistic / trees) on the recorded data. More flexible, but earlier research (boom/BTC work) showed these
   passed on training years and failed on unseen coins. Needs weeks of data first. Not now.
3. History-only test on candles (taker-buy volume is in the archive). Can run today on 5 years, many coins, but has no order book.
   Used as a **side check** of the candle part of approach 1, not as the tool.

## Design (approach 1)
- File: `research/improve/direction15.py` (single file, plus one small test). Reads the per-minute CSVs that
  `record.py` writes in `research/improve/data/flow/`. No extra data feed, so no extra RAM.
- Features over the last 15 minutes, all ratios so they are comparable across coins: mean book imbalance, mean taker-buy
  share, (big buys - big sells) / (big buys + big sells), OI change %, (short liq - long liq) / total liq, price change %.
- Vote: each feature gives +1 / -1 / 0 using fixed dead-bands written in the file before looking at HOME outcomes.
  UP if votes >= +4, DOWN if <= -4, else NO CALL. A window with under 12 good recorded minutes is NO CALL ("not observed").
- Scoring: call at time t is a hit if the close 15 min later moved the called way by more than 0.05 %; flat counts as a miss.
- Scoreboard: calls, hits, hit rate with 95 % interval, coverage (calls / windows), and two baselines on the same windows:
  "always the direction of the last 15 min" and "always UP". A trending coin makes a dumb rule look good; the baselines show it.
- Output: a line each quarter hour, rows appended to `research/improve/data/direction/calls.csv`.

## Pass rule (fixed now)
"Works" only if, on coins never used while writing the rule, there are at least 100 calls, hit rate >= 60 % and the
lower 95 % bound > 50 %, and it beats both baselines. Otherwise the report says it did not. HOME's own days are for
debugging only. Roughly 100 calls needs 1-2 days of recording per coin.

## Constraints
Laptop has ~4 GB RAM (about 0.5 GB free): one recorder, one light script. Recording stops if the laptop sleeps.

## Left to the builder
Exact dead-band values, CSV column names, test shape. Settled by me, marked in code comments.

## Open for the operator
- Etherscan key for the on-chain top-10 piece (his to create, goes in `.env`).
- Which other coins to try once HOME has enough calls.
