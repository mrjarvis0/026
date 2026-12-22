# Alpha Arena: what the AI trading bots did (run 2026-12-22)

38 accounts (6 in Season 1, 32 in Season 1.5), about 10,000 USD each, trading perpetuals on Hyperliquid. Fills
downloaded from Hyperliquid's public API (64 MB, `data/research/alpha_arena/`); addresses from
[tradingagentstack.com](https://tradingagentstack.com/alpha-arena-results/). Code: `study.py`, tests in `test_study.py`.

**Check:** fill counts equal the page's for 38 of 38 accounts; fees 42,997 vs 42,996 USD.
**Not counted:** funding, and positions still open at season end, so net differs from the page's PnL (median
238 USD, largest 2,754).

| What | Number |
|---|---|
| Accounts up after fees | 5 of 38 |
| Gross / fees / net, all accounts | -75,863 / 42,997 / -118,860 USD |
| Whole trades (flat to flat) | 12,918 |
| Win rate by account | 24 % to 39 % |
| Taker fills | 74 % |
| Trades that lost more than 1 % of the stake | 550 (4.3 %) |
| Share of all money lost that was beyond that 1 % line | 48 % |
| Share of all money lost in the worst 1 % of trades | 39 % |
| Liquidated trades | 34 |

| Group | Trades | Net per trade (USD) | Win % |
|---|---|---|---|
| Held under 15 min | 5724 | -3.50 | 25 |
| 15 min - 1 h | 3427 | -6.27 | 31 |
| 1 - 4 h | 2019 | -16.88 | 34 |
| 4 - 24 h | 1376 | -23.91 | 36 |
| Over 1 day | 372 | +15.49 | 48 |
| Size up to 0.26x of stake | 6377 | -1.00 | 31 |
| 0.26x - 1x | 4328 | -6.58 | 28 |
| 1x - 3x | 1815 | -23.64 | 28 |
| 3x - 10x | 384 | -64.19 | 32 |
| Added to a losing position | 2734 | -20.88 | 27 |
| Did not | 10184 | -4.48 | 31 |
| Long | 9849 | -6.45 | 31 |
| Short | 3069 | -12.77 | 27 |

Half of the accounts with fewer trades: median net -2,511 USD, 4 of 19 up. Half with more: -3,632, 1 of 19 up.

## What this does and does not show
- Fees were large (43k), but the bots lost 76k **before** fees: cheaper fees would not have saved them.
- These are two to three week seasons in a falling market with 38 accounts: a description, not a law.
- "Added to a losing position" and holding time are partly results of how a trade went, so those rows do not prove
  cause. A trade that never goes against you cannot be averaged down.
- "Beyond the 1 % line" is not what a 1 % stop would have saved: a stop also cuts trades that later recover.
- Under 15 minutes held is not the same as a 15 minute chart.
- No prompts or model reasoning were read; only what they traded.
