# 06 · Agents

[← Data sources](05-data-sources.md) · [Index](README.md) · *Next: Manual log (planned)*

> One place to see every agent, which **fleet layer** it belongs to, and why —
> so identifying "what is this thing and what can it do" is a glance, not a search.
>
> **Note on the word "layer":** this page's layers are *fleet-level* (which
> category of agent). They are unrelated to the **13-layer architecture**
> *inside* an agent like A001 (identity → interfaces) — see
> [`A001_Blockchain_Intelligence/README.md`](../../agents/A001_Blockchain_Intelligence/README.md).
> Same word, two different scopes — don't conflate them.

---

> **Superseded in part (2026-10-28):** the fleet is now organised into four teams
> (A / R / T / X) — see [`docs/teams/README.md`](../teams/README.md) and
> [ADR-0006](../adr/ADR-0006-fleet-teams.md). §1 below is the earlier three-layer view,
> kept for history; §2's T01 row and §4 are corrected.

## 1. The three fleet layers

| Layer | Series | Can it act on the world? | Trust (§6 of `AGENTS.md`) | Members today |
|---|---|---|---|---|
| **Intelligence** | `A0NN` | No — read-only, `NO_TRADE_EXECUTION`. Writes findings to the brain, never money, never orders. | 2 — scoped writes *(A005 is the exception: trust 1 in its manifest and the registry)* | A001, A002, A003, A005, A007, A013 A006 |
| **Execution** | `T0N` | Yes — but **gated** (ADR-0002): paper-trade proof required before real orders, real orders must pass the sentinel gate. | not yet assigned — see [§4](#4-open-item-t01-is-not-yet-onboarded) | T01; T02 *(simulation only — never places an order, so by the one-line test below it is really intelligence‑flavoured; numbering is an open call, see §2)* |
| **Platform** | actor | Runs the fleet itself — not a domain question-answerer. | 3 — human-adjacent | `orchestrator`, `sentinel`, `librarian`, `operator-io` |

**The one-line test:** *does it ever touch money or place an order?*
No → **Intelligence** (`A`-series). Yes → **Execution** (`T`-series). Neither, it
runs the other agents → **Platform**.

This is *why* the fleet uses two number-series instead of one continuous count
(see `AGENTS.md` §1–§3): giving an execution agent the same `A0NN` badge as a
read-only intelligence agent would make the name lie about
`NO_TRADE_EXECUTION`.

---

## 2. Current members, categorized

| ID | Name | Layer | Domain | Status | Registered in fleet contract? |
|---|---|---|---|---|---|
| `A001` | Blockchain Intelligence | Intelligence | On-chain: whales, flows, anomaly | substantial | ✅ `agent.yaml` + `config/agents/registry.yaml` |
| `A002` | News Intelligence | Intelligence | Fake-news / rumor / market impact | substantial | ✅ `agent.yaml` + `config/agents/registry.yaml` |
| `A003` | DeFi Flow Intelligence | Intelligence | Cross-protocol liquidity — TVL flow net of price, pool liquidity, stablecoin peg; hack reports (2026-12-25) | partial (live pipeline + 3 muted detectors (FLOW-01, DRAIN-02 measured on real data) + scheduler `watch` + bus relay `bootstrap/relays/a003.py` + tests + hourly supervisor job — 2026-11-28) | ✅ `agent.yaml` + `config/agents/registry.yaml` (sentinel PASS) + `bootstrap/adapters/a003.py` + relay |
| `A006` | Macro/Econ Intelligence | Intelligence | Economic releases that move crypto, stocks, currencies and gold: dates, three forecasts, official results, quiet times; policy rates, bond yields, currencies, India's figures (2026-12-26) | partial | ✅ `agent.yaml` + `config/agents/registry.yaml` |
| `A007` | Public-Record Intelligence | Intelligence | Government/insider records — Congress & insider trades live; 13F, lobbying, patents, clinical trials in scope, not built | partial (live HTTPS fetch of S119's CC0 dumps, CLI, kernel adapter, 78 tests — 2026-12-12; both detectors muted, no `evaluation/`) | ✅ `agent.yaml` + `config/agents/registry.yaml` + `bootstrap/wire.py` (sentinel PASS) |
| `A013` | Arbitrage Detection Intelligence | Intelligence | Cross-exchange spot gaps on 6 exchanges (gate, kucoin, bitget, htx, poloniex, xt): same-coin (contract address) and open-wallet proof, then signal and confirm order books per episode; binance/okx watched only | partial (recorder, verification, report, 60-day candle download; 86 tests; live-checked 6/6 exchanges; no day of recording yet; detector `DET-ARB-XEX-01` muted) | ✅ `agent.yaml` + `config/agents/registry.yaml` |
| `A009` | Technical Pattern Intelligence | Intelligence | **Flow view only** (2026-12-22): top-200 Binance taker flow over 1 h, 4 h, 24 h, 7 d from finished hourly candles, bought/sold totals and three market-cap tiers, plus the top traders' long share on the perpetuals (a proxy). **Structure marks** (`structure.py`, `cli structure`): fair value gaps, swing trend, breakouts, Fibonacci; **liquidity levels and sweeps** (`liquidity.py`, 2026-12-23, measured in `research/liquidity/`: no profit); **rule engine** (`rulebook/`, 252 of the 379 rules of `docs/rules` as code, `cli rules`, exam in `research/rules/`); measured in `research/fvg/`, no edge for gaps over fake zones and a loss after fees when traded; the CCZ study (`research/ccz/`, 2026-12-22, price back to the opposite candles inside a run): also a loss after fees; both run forward on HOMEUSDT on paper (`research/forward/`, 2026-12-23, not part of the agent); the operator's green-run pullback (8+ green candles, then buy the run's gaps or red candles) on 200 coins with its own paper bot (`research/green_run/`, 2026-12-23): loses after fees, not part of the agent; shown on the app's Market chart. Order-block zones and the board are specified, not built | partial (24 offline tests, one real run: 198 of 200 coins; supervisor lane `flow` every 30 min; read-only, no detectors) | ✅ `agent.yaml` + `config/agents/registry.yaml` |
| `A005` | Market Data Intelligence | Intelligence | Binance public data, two tiers: Top-50 USDT pairs light (price, direction); the selected coin + T01's coins + BTC in full (1 s klines, order book, flow, and USDT-perpetual mark/funding/OI/long-short/liquidations); overwrites `data/market/live.json` every second, dashboard page `/market`, records `a005.market.volume_burst` / `liquidity_thin` / `open_interest_jump` on state entry; crowding of every perpetual against its own past (2026-12-25) | partial (built 2026-11-04: feed, snapshot, 2 detectors at `implemented` / unmeasured, CLI `run`/`doctor`/`snapshot`, own test suite; live-smoke-tested ~20 s only) | ✅ `agent.yaml` + `config/agents/registry.yaml` (trust 1, `execution_enabled: false`, **kernel-wired**: `bootstrap/relays/a005.py` -> bus, librarian -> brain `markets`; `runtime_verified: false`) |
| `T01` | Smart Binance Intelligence | Execution | Binance spot trading — paper-trade now, real orders locked behind a 70%-accuracy gate | built (**2026-12-22 operator's paper rules:** 10 USDT wallets, 15 m minimum, coin priced below the capital, 10 % of capital per trade and 26 % after 100 profitable trades, 1 % max loss, exchange minimum order; paper data restarted from zero; **2026-12-23:** scans every 1-USDT-minimum coin once per closed candle, max 3 open, ask/bid fills; live FastAPI dashboard; paper trading with fee-aware PnL, ATR/trailing stops, VWAP confluence, loss reflection — see agent.md §8, updated 2026-09-18; **2026-11-04: prices from A005's live snapshot with REST fallback, per-second paper exits, `entry_context` on every trade; 2026-12-23: the rule book stands before every new entry, `safety/rule_book.py`: it can only refuse; 2026-12-24: spot and futures paper wallets 100 USDT each, and the spot scan also covers coins with a 5 USDT smallest order that trade over 5 million USDT a day, 60 coins in all**) | ✅ `agent.yaml` + `config/agents/registry.yaml` (sentinel PASS; corrected 2026-10-28 — see [§4](#4-open-item-t01-is-not-yet-onboarded)); **kernel-wired 2026-11-04**: `bootstrap/relays/t01.py` publishes `t01.decision.entry` / `t01.decision.exit` from a read-only view of `trades.db`, brain namespace `trading`; no typed tools yet; real order path unchanged (self-gated, no sentinel money-gate yet) |
| `T02` | Swarm Trading Intelligence | Execution* | Market consensus: a 1000-bot agent-based swarm simulating how a market reacts to a trade event | built (swarm sim + SQLite store + CLI; 4 tests pass) | ✅ `agent.yaml` + `config/agents/registry.yaml` (sentinel PASS) |
| `T03` | Strategy Intelligence Hub | Execution | Multi-strategy hub: scanner consensus, backtests, MTF + candle predictor, testnet futures scalper; **Idea Lab** (`core/lab/`, `scripts/lab.py`, 2026-11-07): tests 2520 long-only ideas on real Binance klines with a 4-stage funnel and a null calibration — both first real runs said `NO EDGE FOUND`; recommends and trades nothing | partial (T03 tests 209 pass; lab data under git-ignored `data/research/`) | ✅ `agent.yaml` + `config/agents/registry.yaml` (sentinel HOLD: no `evidence.detectors`, capped to trust 1) |
| `T04` | Survival Arena | Execution* (paper only) | Bot tournament on a replayed 1 m feed: bots die below a floor, a grandmaster kills and diaries cheaters; `execution_enabled: false` | scaffold (67 tests; slices 1-3: replay, grandmaster, evolution) | `agent.yaml` only - not in `config/agents/registry.yaml` |

**\*T02's numbering is an open call.** By §1's one-line test — *does it ever place
an order?* — T02 is **No** (`execution_enabled: false`, reports simulated reactions
only), which makes it intelligence‑flavoured despite the `T` badge. It was merged
2026-09-18 from the Jules branch `feat/t02-swarm-intelligence` under the name the
branch gave it; renumbering it into the `A`-series (e.g. a Market/Consensus slot)
is a decision left to the operator. Unlike T01, T02 **is** registered in the fleet
contract and passes the sentinel scan.

*(`A003` DeFi Flow is built (2026-11-08; see `agents/A003_DeFi_Flow_Intelligence/README.md`). `A005` Market Data was built 2026-11-04
— `AGENTS.md` §3.)*

| `A006` file | Role |
| --- | --- |
| `groups.py`, `config/schedule.yaml` | the releases, their hours, what they were shown to move, quiet times; the typed dates of 2027, only the last resort |
| `sources.py`, `world.py`, `forecasts.py` | one reader per publisher: the US and the weekly list; other central banks and India; Kalshi and the Cleveland Fed |
| `agenda.py`, `context.py`, `cli.py` | the calendar (`data/macro/calendar.json`, `log.jsonl`), and the wait for a release; rates, yields, currencies, India (`context.json`); doctor, poll, rates, calendar |
| `bootstrap/relays/a006.py` | every 10 min by the supervisor in a lane of its own; close to a release it stays and publishes the result as `a006.macro.release` the moment it is read |
| `live/install-macro-task.ps1`, `bootstrap/wake.py` | makes the Windows task that starts the same run nine minutes before each such release, also from sleep (once; `-Show`, `-Remove`); gives it new times every seven days, or at once when a date moved |
| `research/macro/` | the two studies behind it (2026-12-26): coins and the euro; stocks, currencies, gold, India; how good the forecasts are |

---

## 3. Platform actors (not domain agents — they run the fleet)

| Actor | Home | Trust | Job |
|---|---|:---:|---|
| `orchestrator` | `orchestrator/` | 3 | Plans work, routes tasks, fuses agent results |
| `sentinel` | `security/` | 3 | Enforces trust, invariants, secrets, the execution gate |
| `librarian` | `brain/` | 2 | Curates the shared brain, dedups entities |
| `operator-io` | `dashboard/` | 3 | The human interface: chat, approvals, traces |

---

## 4. Open item: T01 is not yet onboarded

> **Update 2026-10-28:** the first three bullets below are resolved — T01 has had an
> `agent.yaml`, a registry row and an `AGENTS.md` §3 row since 2026-09-18. Still open:
> the T-series trust tier and wiring T01's unlock into `sentinel.gate`, now tracked in
> [`docs/teams/03-trading-desk.md`](../teams/03-trading-desk.md) §3 (proposal: an
> orthogonal `execution_tier` field). The text below is the original 2026-09 note.

Flagging this rather than fixing it silently — it's a real gap, not a documentation
nitpick:

- T01 has **no `agent.yaml`** (A001 and A002 both do — `AGENTS.md` §2 calls this
  "the full contract").
- T01 has **no row** in `config/agents/registry.yaml` or in the fleet table in
  `AGENTS.md` §3.
- T01 doesn't cleanly fit an existing trust level (§6): trust 2 is defined as
  "scoped writes" (A001/A002's brain writes) — placing a real order is a bigger
  claim than that. Trust 3 is "platform, human-adjacent" — T01 is domain-specific,
  not a platform actor. **T-series likely needs its own trust tier**, not a
  reuse of 2 or 3.
- T01 currently gates itself (its own 70%-accuracy unlock + circuit breaker) —
  it does **not** yet go through the shared `security/sentinel` gate that
  ADR-0002 describes as the one path real orders must clear.

None of this blocks using T01 as a paper-trader today. It matters once real-money
execution is considered, per ADR-0002's own boundary: *"turning the gate on is
always the operator's decision, per stage, after paper-trade evidence."*
When that decision is ready, this section is the checklist: add `agent.yaml`,
add the registry row, add the `AGENTS.md` §3 row, assign a T-series trust tier,
wire T01's unlock into `sentinel.gate`.

---

## 5. Adding a new agent — quick reference

| Building… | Series | Trust | Must ship |
|---|---|---|---|
| A read-only analysis/intelligence agent | next `A00N_Domain_Intelligence` | 2 | `agent.yaml`, tests, a `config/agents/registry.yaml` row, a §3 row in `AGENTS.md` |
| An agent that acts on the world (trades, sends, executes) | next `T0N_Domain_Role` | *(see §4 — decide the tier first)* | same as above, **plus** ADR-0002's paper-trade-before-real-execution path and a sentinel-gate wire-up |

---

## 6. Queued upgrades from LuxAlgo research (2026-09-15)

The operator researched LuxAlgo's MCP server (`mcp.luxalgo.com/mcp`, 42 hosted
tools, free/keyless for public data) and asked which fleet agents its 6 data
categories should feed. Recorded here so the next build session starts
oriented, not re-researching. **Nothing below is built, wired, or tested** —
this is a queued-upgrade ledger, per `AGENTS.md` §9 (record open questions /
where the next session starts).

Full source record: [`sources/mcp.md`](../../sources/mcp.md) `S119` (hosted
server) and `S120` (Whale Options, a separate local MCP); the Broker SDK is
[`sources/infra.md`](../../sources/infra.md) `S121` (an SDK, not a feed).

| LuxAlgo tool family | Target | Change | Why |
|---|---|---|---|
| `trackers_*` — 10 of 18 datasets (Congress trades, insider Forms 3/4/5, 13F, lobbying, campaign finance, PAC, patents, clinical trials, FDA, hearings) | **`A007`** *(new, scaffolded)* | New agent | Doesn't fit `A006` without blurring it — see [`agents/A007_Public_Record_Intelligence/README.md`](../../agents/A007_Public_Record_Intelligence/README.md) |
| `trackers_*` — COT, Fed communications, legislation | `A006` Macro/Econ *(reserved)* | Upgrade — first real source | Matches `A006`'s existing domain (rates, indicators, filings) |
| `trackers_*` — Wikipedia pageviews | *(no owner yet)* | Not assigned | Attention/interest proxy, not a filing |
| `edge_*` (Edge Stats — historical win-rate, N + 95% CI) | `A005` Market Data *(built 2026-11-04 on Binance public data; this source still unbuilt)* | Upgrade — first real source | Matches `A005`'s domain (OHLCV/quotes/orderbook) |
| Whale Options (16 local tools — options prints, net GEX) | `A005` Market Data *(built 2026-11-04; this source still unbuilt)* | Upgrade | Same domain as Edge Stats — market microstructure |
| `library_*` (850+ trading concepts + Pine source) | `librarian` → `brain/global/` (Platform) | Upgrade | Shared reference, not agent-specific — any agent can cite it |
| `propfirms_*` (Monte Carlo pass-probability simulator) | `T01` (existing, built) | Upgrade — new tool/skill | Stateless calculator, not an evidence-gathering agent; T01 already does paper-trade-before-real gating — same job |
| `journal_*` (OAuth) + Broker SDK (local, operator's own keys) | **Open question** | Not assigned | Operator's own trading data, doesn't fit A001–A006's "external world" domains. See `PROJECT_STATE.md` → *Open questions for the operator* |

**Bottom line:** 0–1 new agent numbers needed (just `A007`); everything else is
an upgrade to a slot or agent that already exists. None of this is scheduled —
per `ROADMAP.md`, connector/kernel code (including `A007`) waits for the
operator's Phase 1 → Phase 4 green light.

---

[← Data sources](05-data-sources.md) · [Index](README.md) · *Next: Manual log (planned)*
