# Cross-exchange arbitrage, paper only — design (2026-12-06, revised after operator feedback)

> Status: written for operator review. Nothing is built. **No profit is promised.**
> A losing or empty result is a valid result of this work.

## Intent and why
The same coin trades at different prices on different exchanges. The operator wants bots
that find those gaps, buy cheap, sell dear and keep the margin, and that get better by
learning from their own mistakes without ever deceiving their owner. This build answers,
with paper money, whether any of that margin survives real costs.

## Goals
- Find cross-exchange spot gaps and record which ones are real.
- **10 paper bots**, each with its own $1000 shadow wallet and its own settings, on the
  same market data. Their results are compared, never added together.
- Bots improve themselves by changing their settings inside fixed limits, using what the
  diary shows. Changes to the logic itself are discussed with the operator first.
- Bots cannot deceive the operator: they hold no keys, no network, no order code and no way
  to change their own limits, and every action is audited.
- Diary every trade, stop-out and rejection with its reason.
- After 7 days of paper trading, say from the cost split whether it made money.

## Non-goals and anti-goals
- No real money, no API keys, no order-placing code anywhere.
- Not in v1: triangular/forex loops, futures hedging, websockets, dashboard page, bus relay,
  machine-learning models.
- **Failure even if it runs:** paper profit that real trading could never have made
  (ticker-price fills, the same gap taken repeatedly, coins that cannot be moved, two
  different coins sharing a ticker, ten shadow results added up as if they were one pot).

## What was observed (snapshots on 2026-12-05, not measurements)
- 389 coins on 2+ of binance/okx/kucoin/gate/bitget/htx. 124 had a gross gap above 0.2%;
  36 still had the same route a few tens of seconds later.
- Top 15 checked on the order book for $100: 10 lost money, 4 showed gain, 1 could not fill.
  Of the 4: LIT had deposits closed on the sell side; `AI` means different coins on
  different exchanges; CENT is on Ethereum at Gate and on its own network at KuCoin, so it
  cannot be moved directly; CKB is unverified.
- **Coin price does not matter.** Minimum order on BTC/USDT (BTC about $43.7k): kucoin $0.10,
  bitget $1, htx $1, gate $3, binance $5. The same gap on $50 earns the same in a $0.001 coin
  or in BTC. What differs by coin is liquidity and the fixed transfer fee.
- **Exchanges that publish wallet status and contract addresses without a key:** gate, kucoin,
  bitget, htx, poloniex (123 liquid USDT coins), xt (281; prices via `fetch_bids_asks`).
  Status but no contract address: bitrue (370), digifinex (22) — cannot prove same coin.
  Nothing without a key: binance, okx. Not reachable from this machine: mexc, bybit, coinex,
  whitebit; bitmart, ascendex and coinw errored.
- **A 1% stop fires often.** On 40 days of hourly KuCoin candles, price fell 1% below the buy
  price within 24 h in 77% of starts for BTC and 84–90% for CKB, JASMY, API3, TIA, LIT
  (CENT 51%); median wait 2–5 h.
- One bulk price request takes 0.1–1.5 s per exchange; one order book 0.2–0.5 s.
- 1-minute candles go back at least 60 days on kucoin, bitget, htx, binance; only about
  7 days on gate. Candles have no bid/ask, depth or wallet history.

## Constraints
- Windows, Python 3.14, 4 GB RAM, slow HDD. `ccxt` 4.5.76 already installed.
- Fleet laws: A-series read-only; T-series decides; `execution_enabled: false`; agents do not
  call or import each other; every conclusion keeps its raw record.
- Prices are only observed while the 026 app is open.
- T04 (Survival Arena, own branch `feat/survival-arena`) has the same grandmaster idea.
  T05 copies the idea, imports nothing from it.

## Approaches
**Moving money**
1. Buy, transfer, sell. The transfer takes minutes and the price moves. Rejected.
2. **Money already on both sides: buy and sell at once, transfer back later.** Chosen. Coins
   must be held in advance, so only a few coins are traded and their price risk is ours.
3. As 2, with the held coin hedged by a short future. Removes most price risk; adds futures,
   funding and margin. Not in v1.

**The bots**
1. 50 coin slices over one wallet. Added no speed or profit. Dropped.
2. 10 bots sharing one wallet. Rules cannot be compared fairly. Rejected.
3. **10 bots, each its own shadow wallet and settings, same data, results never added.**
   Chosen. Cost: if real money ever followed, ten bots would not each get these fills.

**Price risk on held coins**
1. None. Rejected: the holding result can dwarf the gap profit.
2. **A stop per bot.** Bot 1 uses the operator's 1% rule; others test 2%, 3%, 5% and none.
   The numbers decide. Chosen.
3. Hedge with a short future. Later, if the holding result dominates.

**Which coins.** Not "cheap coins". Lanes with cheap transfers and deep books; the lane
threshold already includes the transfer fee.

## Shape
```
exchanges -> A013 (read-only: watch, verify, record, history) -> arb.db + live.json + history/
                                                                   |
                                   T05 (10 bots, shadow wallets, no network) -> diary
```
T04 is taken, so the trader is **T05**. T05 reads A013's files with stdlib `sqlite3`/`json`,
the way T01 reads A005's.

## A013 — Arbitrage Detection Intelligence
**Watch.** Trade-verifiable: gate, kucoin, bitget, htx, poloniex, xt (config list). Binance,
okx, bitrue, digifinex: gaps counted as rejections with reason `unverified`, no books
fetched, never traded. Coins: `*/USDT` spot with at least $200k 24 h volume on both sides.
Every ordered exchange pair is checked. A new exchange is a config line plus an alias check.

**Verify (before any order book request).**
- A common network with withdraw open on the buy side and deposit open on the sell side.
- Same contract address on that network (case-insensitive for `0x` addresses only).
- Native coins with no contract: a small hand-written network alias list; not listed = unverified.
- Wallet data refreshed every 10 min. Missing data = unverified. Rejections counted by reason.

**Episode.** When a verified route's order books (walked for the $50 probe size, after both
taker fees) show net >= 0.3%: save the **signal** books; on the first cycle at least
`confirm_delay_s` (2 s) later, save the **confirm** books, whatever they show. One episode per route per gap; it closes when the
gap falls below fees and the route re-arms after 60 s. Open episodes are persisted, so a
restart does not record them twice.

**Coverage.** Each cycle records which exchanges answered and how many candidates were
skipped for rate limits. "No gaps" is only claimed for observed windows.

**Outputs.**
- `data/arb/arb.db` (repo root, like A005's `data/market/`): episodes (route, books, timestamps, result), rejections, coverage.
- `data/arb/live.json`, written atomically each cycle: the **tracked lanes**, each with its
  current books, bid/ask on both exchanges, and wallet status and withdraw fees for its coin. A *lane* is one coin
  between two exchanges, ranked by the summed confirm-book result (losses included) over 24 h,
  minimum 3 episodes. A lane that enters the top 10 stays tracked for 7 days (cap 30), so
  a bot that picked it can always value it and sell it.
- `data/arb/history/`: output of `history`, below.

**History.** `history` downloads 60 days of 1-minute candles (gate: its 7-day limit) for the
~30 coins with the most gap candidates, from every exchange that serves them. Used only to
shortlist coins with recurring gaps and to replay stop levels. Never counted as profit.

**Detector** `DET-ARB-XEX-01`: `implemented`, ceiling 0.6, muted. The share of episodes still
profitable on the confirm book is its first measured number.

**CLI:** `doctor`, `run`, `history`, `report` (episodes per day, survival rate, rejections by
reason, top lanes, coverage).

## T05 — Arbitrage Paper Trader
**Bots.** 10, each a settings record, not code: `margin` (extra net gap over transfer cost),
`stop` (1, 2, 3, 5 % or none), `size` ($), `lanes` (how many). Each has its own $1000
shadow wallet, start date recorded, split into `lanes` equal lanes: half the coin on the
usual sell side, half USDT on the usual buy side. **Bot 1 is the control** (margin 0.2%,
stop 1%, size $50, 2 lanes) and is never changed. Bots 2-10 start on a spread of the others.

**Choosing lanes.** After at least 24 h of recording, each bot takes the first `lanes` of
A013's tracked lanes where past episodes at or above its threshold sum to a gain on the
confirm books. None qualifies: it trades nothing and says so.

**Threshold per lane.** `(coin transfer fee + USDT transfer fee) / side capital + margin`.
Coin fee: the exchange's published one, else $1; USDT fee: an assumed $1.

**Honest fill rules.**
1. Decide on the signal books; fill on the confirm books, even at a loss.
2. Walk the book depth. Never fill at a ticker price (marking only).
3. Size capped by depth, USDT on the buy side and coin held on the sell side.
4. Taker fee on both legs, per exchange (ccxt: 0.1% kucoin/bitget, 0.2% gate/htx; builder
   reads the rest).
5. A lane also trades the reverse direction when balances allow.
6. A lane that cannot fund a trade rebalances toward that direction: both transfer fees,
   30 min delay, lane paused, only if the wallets are still open.
7. Episodes older than 60 s are skipped. If `live.json` is older than 60 s nothing is traded
   and valuations are marked stale.
8. Initial coin purchase walks the lane's current book and pays fees.
9. Held coins are valued at the **lower** of the two exchanges' bids.

**Stop.** When a lane's coin, valued as above, is `stop`% below the bot's average cost, sell
it to USDT on the tracked book (fees paid) and rest the lane for 6 h before re-entry. It fires
on an actual fall, never a forecast. A fast drop can pass the level before the next cycle.

**Self-improvement.** Every 24 h, among bots with at least 20 closed trades since their last
change: if 4 or more qualify, rank by net equity change after all costs and replace the worst
2 with copies of the best 2, each with one setting moved one step inside fixed bounds
(margin 0.2-2.0%, stop 1/2/3/5/none, size $25-100, lanes 1-3). The control is never
replaced. Every change is diaried with the numbers behind it. A short-run winner is not
proven; nothing here is a reason to use real money.

**Learning from mistakes.** Each diary row carries a reason code. The report shows, per bot,
the costliest reasons (stop-outs, transfers, gaps that vanished, holding loss).

**Guardrails.** A bot is only settings. One engine runs all ten; the engine alone changes
wallets. Bots hold no keys, no network, no files, no order code. After every action an
auditor checks: balances >= 0, equity reconciles with the diary, settings inside bounds.
A violation halts that bot, writes a diary row and flags the report. `pause` stops one bot
or all. Honest ceiling: this stops bots from cheating, not our own engine from having a
bug; the auditor and the tests are the guard against that.

**Diary.** One row per trade, stop, rebalance, settings change and skipped episode, with
bot, books used and reason.

**Report.** Per bot: equity change split into gap result, taker fees, transfer fees and
holding result (the remainder: price movement of held coins, including entry slippage); the
four add up to the total. Never a summed "fleet profit".

**CLI:** `doctor`, `run`, `report`, `pause`.

**What paper cannot show:** rejected orders, only one leg filling, other traders taking the
same liquidity first, exchange outages, withdrawal freezes on smaller exchanges, taxes. Real
results would likely be worse.

## Registration
A013 and T05 each get `agent.yaml` (`execution_enabled: false`, trust 1), a
`config/agents/registry.yaml` entry, an `AGENTS.md` §3 row and manual updates. The sentinel
scan must stay green. A013 reads exchanges directly, so it stays A-series; `docs/teams`
still lists it as a future R-series rename, which is not approved.

## Tests that must exist
- Same ticker, different contract: rejected. No common network: rejected. Deposit closed: rejected.
- A gap lasting 100 cycles, and a restart in the middle: exactly one episode.
- Confirm books worse than signal books: the loss is booked.
- Thin book caps size. Empty inventory: no trade, then rebalance with fee and delay.
- Stop fires at its level, not before; `none` never fires; the lane rests 6 h.
- Replacement needs 4 eligible bots, never touches the control, stays inside bounds.
- A tampered wallet or out-of-bounds setting halts that bot; the other nine continue.
- The four report lines sum to the equity change.

## Build order (each verified before the next)
1. **Plan 1, A013** (`docs/superpowers/plans/2026-12-06-a013-arbitrage-recorder.md`): recorder, report, history, registration, auto-start. Run at least 24 h.
2. **Stop and review the report and history together.** If nothing survives, we stop here.
3. **Plan 2, T05:** written after step 2, against the real `arb.db` and `live.json`. Engine,
   10 bots, stop, auditor, diary, report; then the daily self-improvement; then auto-start.
4. Later, if wanted: dashboard page, bus relay, hedge variant, read-only keys for
   binance/okx (added by the operator, a secrets decision).

## Left to the builder
File layout, async or threads, request pacing, database schema, the initial settings of bots
2-10, how often lane books refresh. All numbers above are config values, not constants.
