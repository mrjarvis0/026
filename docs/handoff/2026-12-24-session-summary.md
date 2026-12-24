# Session report - 2026-12-23 / 2026-12-24 (rule book, exam, fleet check)

Branch: `feat/app-v1`, pushed. Not merged into `main`. It also carries the work other sessions had left uncommitted in
`F:\026` on 2026-12-23 (Market terminal, stocks and forex, T01 coin scan, several studies).

## What the operator asked for, in order
1. FVG marks on Futures too. 2. All rules from the web, each to read in detail. 3. Liquidity and sweeps on the chart, tested.
4. Every rule in the system, the agents working by them, with care for security, in an own worktree. 5. Join it, find why no rule
passed, run all of 026, train on real data, fix what is broken. 6. Both paper wallets to 100 USDT; commit and push.

## What was built
- **Rule book** `docs/rules/`: 379 rules in 19 files (Hinglish). `STATUS.md` = verdict of each, `CATALOG.md` = all 801 library concepts.
- **Rule engine** `agents/A009_*/rulebook/`: 252 rules as code. 127 have a reason instead (`config/rules/rules.json`).
- **Liquidity** `agents/A009_*/liquidity.py`: yesterday's and last week's high and low, equal highs and lows, sweeps.
- **App:** Market > Rules tab; Liquidity button; FVG and liquidity on spot and perpetual.
- **T01** `backend/safety/rule_book.py`: before every new entry. Can only refuse (R03, R06, R07, R12, R13, R16); the other
  rules are witnesses in each trade's diary.
- **Studies** `research/rules`, `research/liquidity`, `research/t01_study/timeframe.py`.

## What was learned
| Question | Answer |
|---|---|
| Do single rules earn? | 626 tries on 200 coins, 2 years: **0 passed** |
| Why not? | On 1h the rules are at -0.001 R before fees and the fee is 0.042 R. On 1d two years are too short to know |
| Does training help? | Learned on year one +0.2 to +1.6 R, on year two -0.07 to +0.21 R: 0 of 5 passed |
| Do sweeps earn? | No: -0.08 to -0.20 R after fees, no better than the same candle without a level |
| Best timeframe for T01's vote? | 4h loses least (-0.05 to -0.08 R; 1h -0.11 to -0.13; 15m pays about 0.26 R in fees alone). None earns |

## Fixed on the way
Bitget's changed announcement format (8 hours of listings missed), A001's flow job (900 s to 11 s; its data had stood still since
August, so Home's whale box was empty), A013 reading 137 GB an hour, coins with non-Latin names refused by five parts, old news
taken for coming events, a coin switch resetting T01 to 15m, `start-026.vbs` starting a deleted dashboard.

## State now
- Paper only. Real orders locked, that code untouched.
- T01: 4h, vote, spot paper wallet 100 USDT (90 added on 2026-12-24, trades and diary kept), futures paper wallet 100 USDT.
  An order is 10 % of the wallet: about 10 USDT. Spot scans the 29 coins with a 1 USDT smallest order and the busy ones
  with 5 USDT (over 5 million USDT a day; about 60 in all). Coins above 100 USDT are scanned but refused by his price rule.
- Futures desk opened its first trades on 2026-12-24.

## Open, most important first
1. No proven way to earn yet. After 100 closed paper trades compare the witnesses of winners and losers.
2. Forward test, rules frozen as of 2026-12-23: W05 (three shrinking pushes, daily) and the daily trend rules.
3. A001's jobs finish now (three full runs on 2026-12-24, no timeout; the failures from 05:51 UTC were the laptop's internet being down), but it takes about 20 s a block because its 1 GB database is on the hard disk F:. C: is an SSD with room (offered, not decided).
4. `api.bybit.com` is reset by this network. Not worked around.
5. Not coded for want of data: options (Deribit), on-chain values, breadth of all coins, news calendar (A006).

## Not verified
T01 on 4h and the futures desk over days; the sweep and rule numbers on perpetual candles (measured on spot).

## Watch out
- One session at a time in `F:\026`, or an own worktree (the operator's wish). `.claude/worktrees/rule-engine` is joined and can go.
- Never tune a rule on the two years already used: new data only.
- "Passed" is worked out from the exam's numbers each time; no file can grant it.

Detail: `BUILD_LOG.md` (2026-12-23 and 24), `docs/rules/README.md`, `research/rules/REPORT.md`.
