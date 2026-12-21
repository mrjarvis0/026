# 026 poora inventory — jo banaya hai, category-wise (2026-12-19)

> Read-only audit. Kuch bhi code/manifest/registry badla nahi gaya. Har number neeche diye tareeke se
> disk, git, manifests aur agents ke apne CLI se nikala gaya hai (section 12). Tests **gine** gaye hain, **chalaye nahi**.
> Kal ka `docs/data-inventory-2026-12-18.md` (app-bw worktree me, uncommitted) alag cheez hai: woh *data/counts* hai, yeh *kya-kya bana hai*.

---

## 0. Ek nazar me

| Cheez | Ginti |
|---|---|
| Registry me agents (config/agents/registry.yaml = agent.yaml = AGENTS.md §3, teeno match) | **11** — A001 A002 A003 A005 A006 A007 A015 T01 T02 T03 T04 |
| In me asli kaam karne wale | 10 (A006 sirf manifest + README) |
| Khali scaffold folders (README only, manifest nahi) | **11** — A004 A008 A009 A010 A011 A012 A013 A014 A016 A017 A018 |
| Bana hai par `main` me **nahi** | A013 (branch), NQ backtester (branch), naya app (uncommitted worktree) |
| Detectors manifests me declared | **34** (A001 4, A002 3, A003 3, A005 2, A007 2, A015 14, T01 5, T02 1) |
| Detector jo alert de sakta hai (validated) | manifests ke hisaab se **1** (A015 `DELISTING_ANNOUNCED`, sirf Binance); A001 ka apna code kehta hai 4 — dekho P1 |
| Event contracts | **30** (26 agents ke + 4 system) |
| A001 skills | **19** (sab `limited`) |
| Manifest tool slots | 33 (sirf 6 alag naam: rpc.call, http.get, mcp.call, brain.query, brain.write, store.read) |
| Test functions (`def test_` gine) | ~3,060: agents 2,583 · platform 392 · research 84 |
| Source registry | S001–S134 (`sources/`) |

---

## 1. Problems pehle (cross-check me jo mile)

| # | Problem | Saboot | Faisla kiska |
|---|---|---|---|
| **P1** | **A001 ke detectors par do sach.** `agent.yaml`: "NONE is VALIDATED, ceiling 0.60, cannot alert". A001 ka apna code `decision/maturity.py` + `python -m cli detectors`: **4 validated, ceiling 1.00, ALERTS=yes** (535 labelled cases, 2026-08-19). AGENTS.md §0 kehta hai chup-chaap mat chhodo. Abhi koi nuksaan nahi kyunki A001 ka koi alert kisi channel tak jaata hi nahi (P6), par dono me se ek galat hai. | A001 `agent.yaml` (evidence block) vs `decision/maturity.py` (`REGISTRY`); `python -m cli detectors` chalaya | Operator |
| **P2** | **Desktop app ab kharab launcher se chalta hai.** `desktop/main.js` (`FRONT`) aur `start-026.vbs` abhi bhi `dashboard/frontend` ko chalate hain, par woh folder `main` me **hai hi nahi** (76 tracked files deleted, zip `archive/dashboard-v1-2026-12-16.zip` me). Result: window "Dashboard not built". Fix `app-bw` worktree me uncommitted pada hai (`desktop/main.js`, `start-026.vbs`, naya `app/`) — dusre session ka kaam, maine chhua nahi. | `ls dashboard` → nahi; `git status` 76 D | Operator (app-bw merge) |
| **P3** | **Bana hua kaam `main` me nahi:** (a) **A013 Arbitrage** — branch `feat/a013-arbitrage` (38 files, 11 test files, manifest, `DET-ARB-XEX-01` muted, 6 exchanges), origin par bhi, par `main` ke AGENTS.md/registry me nahi; (b) **NQ futures backtester** — `claude/nasdaq-futures-backtester-187947` (`research/nq/`, Databento; `DATABENTO_API_KEY` `.env` me pehle se hai); (c) naya **app** (Vite+React, 8 screens, `scripts/dashboard_data.py`, `radar_data.py`) — sirf worktree `app-bw` me, branch tip = main. Baaki 9 branches `main` se 0 commit aage = merged. | `git rev-list --count main..<branch>` | Operator |
| **P4** | **T03 registry flag purana.** `registry.yaml`: T03 `kernel_wired: false`. Par T03 bus par registered hai (`bootstrap/wire.py:68`), uska `t03_trend` relay chalta hai (`relay.py:18,80`), supervisor "trend paper" chalata hai. Sentinel ab bhi T03 par **HOLD** (trust 2 bina `evidence.detectors`). Baaki 10 PASS. | `wire.py`, `python -m security.sentinel scan` chalaya | Operator |
| **P5** | **A007 aur T02/T04 bus par kuch publish nahi karte.** A007 ke 2 contracts (`a007.record.cluster/correlation`) hain par `bootstrap/relays/` me a007 relay hai hi nahi (relays: a001 a002 a003 a005 a015 t01 t03_trend) aur supervisor job nahi (`scheduled: false`). A007 sirf poochne par jawab deta hai. | relays folder, registry | — |
| **P6** | **Notification sirf ek raasta hai** (dekho §5). Telegram: A001 bot code hai par token `.env` me nahi (`.env` me sirf `DATABENTO_API_KEY`) aur kuch use start nahi karta; T01 ka Telegram config sirf **unregistered** `T01_Smart_Binance_v2/` me hai. A001 ke `alerts/` me bas in-memory plumbing hai. | grep poore repo me | — |
| **P7** | **A005 feed abhi band hai.** `data/market/live.json` aakhri baar 2026-12-18 21:53 UTC; ab 2026-12-19 ~14:37 UTC (~17 ghante purana). A005 supervisor ka job nahi: sirf desktop app / `start-live.vbs` se chalta hai. | file time | — |
| **P8** | **Supervisor ka aakhri log (12-18 16:23Z):** A001 ingest aur A015 poll dono exit `1073807364` (= `0x40010004`, process maara gaya). Wajah (app band hona?) **verify nahi** kiya. | `live/supervisor.log` | — |
| **P9** | **Docs/code me ghisaav.** (a) AGENTS.md ke neeche CIE-OS wala hissa purana: "skills empty, 9 chains, 30%" — ab 19 skills implemented, 15 chains registered (13 observable). (b) A001 `detection-catalog.md` me ANOMALY-01 aur EXCHANGE-01 ke sections nahi, code/manifest me hain. (c) Kal ke inventory me skills "20" — usme `tests/` folder gina gaya; asli 19. | `cli skills`, `cli chains`, catalog grep | — |
| **P10** | **A002 me 3 source sirf config me:** `alpaca_news`, `finnhub`, `financialjuice` — `core/fetch.py` me inka fetcher nahi (sirf `config/sources.py` + `settings.py`). Alpha Vantage wired hai (`core/market.py`). | grep | — |
| **P11** | **`config/models/models.yaml` 0 bytes** — AGENTS.md §8 ka model-tier routing kahin implement nahi; agents `model.tier` sirf manifest me likhte hain. | `wc -c` | — |
| **P12** | **Stray top-level `T01_Smart_Binance_v2/`** (32 tracked files, commit `59878e3` "complete rebuild"): registry/AGENTS/wire me kahin nahi, sirf apna README. T01 ka asli kaam `agents/T01_Smart_Binance_Intelligence/`. Lagta hai dead duplicate — par maine maara nahi. | grep `T01_Smart_Binance_v2` | Operator |
| **P13** | Khali skeleton folders (naam hai, andar kuch nahi): `tools/`, `plugins/`, `sandbox/`, `observability/`, `src/`, `infra/k8s`, `infra/terraform`, `orchestrator/{memory,router,scheduler,workflows}`, `brain/{embeddings,knowledge_graph,llm,rag,reasoning}`, `docs/{agents,api,runbooks}`, `logs/`, `scripts/{deploy,dev,maintenance,setup}`. Matlab typed tool registry (`tools/registry`) **nahi bani**. | `find … -type f` = 0 | — |

---

## 2. Agents (registry wale 11)

Ginti: files = disk par (cache chhod kar), tests = `def test_` gine hue.

| ID | Naam | Status · trust | Exec | Bus par | Verified | Files / py | Tests | Kya karta hai |
|---|---|---|:-:|:-:|:-:|---|---:|---|
| **A001** | Blockchain Intelligence | substantial · 2 | nahi | haan | haan | 1503 / 805 | 1685 | 13 EVM chains se blocks lekar whales/flows/anomaly (deviation only). Data August ke baad ka nahi (kal ke inventory ke hisaab se). |
| **A002** | News Intelligence | substantial · 2 | nahi | haan | haan | 68 / 50 | 68 | Fake-news/rumor narratives, 7-level verdict, impact prediction, learning loop |
| **A003** | DeFi Flow | partial · 1 | nahi | haan | haan | 706 / 42 | 55 | TVL flow, pool liquidity, stablecoin peg; DefiLlama/DexScreener/Binance; hourly job |
| **A005** | Market Data | partial · 1 | nahi | haan | **nahi** | 101 / 34 | 149 | Binance spot+perp: Top-50 light feed, chuni coins full (1 s, book, funding, OI, liquidations) → `data/market/live.json` |
| **A006** | Macro/Econ | **scaffold** · 1 | nahi | nahi | nahi | 2 / 0 | 0 | Sirf manifest + README. `enabled: false` |
| **A007** | Public-Record | partial · 1 | nahi | haan (adapter) | haan | 18 / 16 | 70 | Congress trades + SEC Forms 3/4/5 (CC0 dumps) |
| **A015** | Exchange Listing/Delisting | partial · 1 | nahi | haan | haan | 385 / 65 | 185 | 17 exchanges: listing/delisting/status/wallet/maintenance, announcements, price outcomes |
| **T01** | Smart Binance | substantial · 2 | **haan** (triple-gated, locked) | haan | haan | 64 / 41 | 161 | Spot paper bot + futures paper desk (long+short), FastAPI :8000; real engine **locked** |
| **T02** | Swarm Trading | partial · 1 | nahi | haan (roll-call) | haan | 6 / 5 | 4 | 1000 bots ka *simulation* (6 strategy types); evidence nahi, `simulation` label |
| **T03** | Strategy Hub | partial · 2 | **haan** (testnet only) | haan (adapter + relay) | nahi | 216 / 88 | 138 | 8 trader-strategies + `$009-scalper`, scanner, backtest, Idea Lab, daily trend tracker |
| **T04** | Survival Arena | partial · 1 | nahi | **nahi** | haan | 28 / 26 | 68 | Paper bot tournament, grandmaster cheater-pakad, evolution |

Har agent ke CLI commands (agent ke apne parser se nikale):

| Agent | Commands |
|---|---|
| A001 (16) | `investigate` `detectors` `skills` `chains` `providers` `labels` `flows` `approvals` `verify` `visualize` `serve` `ingest` `backup` `restore` `metrics` `doctor` |
| A002 (9) | `doctor` `scan` `events` `narratives` `impact` `resolve` `metrics` `backtest` `output` |
| A003 (7) | `doctor` `demo` `backtest` `shadow` `seed` `poll` `watch` |
| A005 (4) | `run` `doctor` `snapshot` `replay` |
| A007 (5) | `doctor` `demo` `poll` `findings` `coverage` |
| A015 (13) | `doctor` `events` `evaluate` `listen` `follow` `board` `where` `demo` `poll` `watch` `fast` `outcomes` `pending` |
| T02 | ek hi run: `python -m agents.T02_Swarm_Trading_Intelligence.cli.main --price 50000 --change 0.03 [--db] [--reset]` → Buy/Sell/Hold ka summary |
| T04 (3) | `doctor` `replay` `evolve` |
| T01 | FastAPI: 22 REST (`/api/status` `health` `symbols` `select` `start` `stop` `futures` `metrics` `positions` `trades` `equity` `indicators` `activity` `orderbook` `balance` `candles` `emergency-stop` `resume` `reset-paper` `real/enable` `real/disable` `params/history`) + `/ws` + pages `/` `/futures` `/terminal` |

---

## 3. Jo agent nahi bane / `main` me nahi

| ID | Haal | Detail |
|---|---|---|
| A004 Social Sentiment | README only | X/Reddit/Telegram sentiment |
| A008 Earnings Calendar | README only | stocks |
| A009 Technical Pattern | README only | (team plan: R01) |
| A010 Volatility Regime | README only | (R02) |
| A011 Reserved | README only | domain tay nahi |
| A012 Risk Assessment | README only | (R03) |
| **A013 Arbitrage Detection** | **main me README only; branch `feat/a013-arbitrage` me BANA** | cross-exchange gap recorder, `DET-ARB-XEX-01` (muted), gate/kucoin/bitget/htx/poloniex/xt verified + 4 watch-only; `kernel_wired:false`, `runtime_verified:false`; "T05" ise padhega (T05 abhi hai nahi) |
| A014 Correlation | README only | (R05) |
| A016 Protocol/Infra Event | 144-line spec | |
| A017 Derivatives/Leverage | 160-line spec | |
| A018 Token Unlock/Vesting | 160-line spec | |
| Team plan | docs only | R (Analysis Bureau) aur X (Control Tower) — ADR-0006 *proposed*; sentinel `fleet.py:12` regex `[AT]` pehle chaudi karni padegi |

---

## 4. Detectors — poori list

Maturity: `validated` = alert de sakta hai; `implemented` = code + tests, par error rate napa nahi → **muted**.

### A001 (code me 5; manifest me 4; catalog me 9 spec)
| ID | Code | Manifest | A001 apna registry | Note |
|---|:-:|---|---|---|
| DET-WHALE-01 | ✅ | implemented 0.60 | **validated 1.00** | P1 |
| DET-DORMANT-01 | ✅ | implemented 0.60 | **validated 1.00** | P1 |
| DET-ANOMALY-01 | ✅ | implemented 0.60 | **validated 1.00** | catalog me section nahi |
| DET-EXCHANGE-01 | ✅ | implemented 0.60 | **validated 1.00** | bus event `a001.chain.exchange_flow` (16 baar) |
| DET-EXPLOIT-02 | ✅ | manifest me nahi | implemented 0.60, no alert | koi labelled drain corpus nahi |
| DET-STRUCT-01 · MEV-01 · ARB-01 · EXPLOIT-01 · RUG-01 · BRIDGE-01 | ❌ spec only (BRIDGE: 2 stub files) | — | — | A001 catalog §8 |

### A002 (3, "graded verdict", DET- id nahi)
`verification` · `manipulation` · `impact` — implemented. (Bus: `a002.news.narrative`, 33 events.) Aur alag modules: `events` (upcoming scheduled events → supervisor ke double-rescan), `learning` (resolve/metrics/backtest).

### A003 (3 + 2 planned) — sab muted
`DET-DEFI-FLOW-01` (backtested, recall 0.51, false-alert 0.35 %/protocol-day) · `DET-DEFI-DRAIN-02` (false-alert measured, recall ~16 %) · `DET-DEFI-STABLE-05` (sirf base rate). **Planned, config me:** `DET-DEFI-MIGRATE-03`, `DET-DEFI-UTIL-04` (paid data chahiye).

### A005 (2 detector → 3 event)
`DET-MKT-BURST-01` → `volume_burst`, `volatility_burst` (replay: z≥5 par 15 % hits vs base 6 % → implemented) · `DET-MKT-THIN-01` → `liquidity_thin` (thresholds unmeasured). Plus **turbulence meter** (`core/meter.py`) — sirf size, koi event nahi.

### A007 (2) — muted
`DET-PUBREC-CLUSTER-01` (≥2 alag Congress members, ek symbol, ek side) · `DET-PUBREC-CORRELATION-01` (Congress ↔ insider P/S, ceiling 0.65). Dono ke contracts hain, par bus par publish nahi hote (P5).

### A015 (14) — 1 validated
| ID | Maturity | Kya |
|---|---|---|
| **DELISTING_ANNOUNCED** | **validated (sirf Binance; 583/583 claims, recall unmeasured)** | spot hatane ka elaan (Binance/OKX/KuCoin/Bitget/Gate) |
| NEW_LISTING · DELISTING · STATUS_CHANGE · PAIR_CHANGE · ANNOUNCED_LISTING · LISTING_ANNOUNCED · DELISTING_SCHEDULED · LISTING_SCHEDULED · RISK_TAG_CHANGED · WALLET_STATUS_CHANGED · DERIVATIVE_LISTING · DERIVATIVE_DELISTING · MAINTENANCE | implemented | alag-alag sources se |

(Aur `board` = kai alag sanket wali coins, `evaluate` = delisting error rate, `outcomes` = event ke baad price.)

### T01 (5 — alert-detector nahi, controllers hain)
`signal_engine` · `self_tune` · `reflection` (loss attribution) · `accuracy_gate` (real ≥70 % over ≥50 trades) · `circuit_breaker` (emergency stop + daily loss limit).

### T02 (1) · T03 (0 declared)
T02 `DET-SWARM-01` (simulation). T03 ke manifest me detectors **nahi** (isliye sentinel HOLD) — bus par `t03.trend.regime` har coin × rule (`trend-sma50`, `trend-mom28`, `trend-hold`; BTC/ETH/SOL) aate hain → kal ke inventory me "46" = 34 + T03 ke 12 dynamic ids.

### Branch me
A013 `DET-ARB-XEX-01` (implemented, muted).

**Kaun-kaun bus par kabhi fire hua (kal ke inventory se, mera nahi):** A015 13, A005 2, A002 1, A003 1 (DRAIN-02), T03 12. Kabhi nahi: A001 ke 4, A003 FLOW/STABLE, A007 ke 2, T02, T01 ke 5, A015 ANNOUNCED_LISTING — "unobserved", broken nahi.

---

## 5. Notification — kaun kisko batata hai

| Raasta | Kaun | Kya bhejta hai | Haal |
|---|---|---|---|
| **Windows balloon + `data/alerts/alerts.jsonl`** | `bootstrap/consumers/alerter.py` (har ~5 min, supervisor ke `bus` job me `bootstrap.consume`) | sirf `a015.*` events jinka detector **validated** ho, aur ek ghante se taaza ho | **Chalu.** Abhi sirf Binance `DELISTING_ANNOUNCED`. 7 alerts ab tak (12-08: GLMR GNS HEI MOVR; 12-16: CELO/TRY OPEN/BNB PNUT), aakhri 2026-12-16 07:15Z |
| **Pause flags** (alert nahi, action) | `bootstrap/consumers/risk_flagger.py` | A015 Binance facts → `data/risk/pause_flags.json` → T01 naye BUY nahi kholta | Chalu. Events `system.risk.flag_set/cleared` |
| **Source-stale health event** | health monitor (`relay.py`) | `system.source.stale` jab koi agent ka data purana | Chalu (kal tak 406 events) |
| **Orchestrator verdict** | `bootstrap/orchestrate.py` | `system.fusion.assessment` jab decision badle; sirf rok sakta hai, order nahi | Chalu (51 events) |
| **A001 Telegram bot** | `agents/A001…/interfaces/telegram_bot.py` | *Jawab* deta hai (commands: detectors skills chains providers doctor metrics investigate) — push nahi | Token nahi, koi launcher nahi → **band** |
| **A001 `intelligence/alerts/`** | `Notifier`/`TriggerEvaluator`/`Alert` | sirf in-memory plumbing, koi channel jura nahi | Band |
| **T01 Telegram** | `T01_Smart_Binance_v2/backend/{config,bot}.py` | token/chat-id config | Unregistered folder → band |
| Desktop tray | `desktop/main.js` | sirf tray menu, koi notification nahi | — |

Seedha jawab: **detector se notification dene wala fleet me ek hi hai — A015 (Binance delisting)**. Baaki sab chup-chaap bus/brain me record karte hain (design: maturity gate).

---

## 6. Event contracts (30) aur publisher

| Producer | Events | Relay |
|---|---|---|
| A001 | `a001.chain.exchange_flow` | `relays/a001.py` |
| A002 | `a002.news.narrative` | `relays/a002.py` |
| A003 | `a003.flow.deviation` `a003.pool.drain` `a003.stable.peg_deviation` | `relays/a003.py` |
| A005 | `a005.market.volume_burst` `volatility_burst` `liquidity_thin` | `relays/a005.py` |
| A007 | `a007.record.cluster` `a007.record.correlation` | **relay nahi** (P5) |
| A015 (13) | `a015.listing.{new,delisted,announced,scheduled}` `a015.delisting.{announced,scheduled}` `a015.market.{status_changed,pair_changed,risk_tag_changed}` `a015.wallet.status_changed` `a015.derivative.{listed,delisted}` `a015.exchange.maintenance` | `relays/a015.py` |
| T01 | `t01.decision.entry` `t01.decision.exit` | `relays/t01.py` |
| T03 | `t03.trend.regime` | `relays/t03_trend.py` |
| System (4) | `system.fusion.assessment` `system.risk.flag_set` `flag_cleared` `system.source.stale` | orchestrator / risk_flagger / monitor |

Cross-check: har manifest `produces` ka contract file maujood (0 missing); 4 contracts ka koi manifest nahi = wahi 4 `system.*`.

---

## 7. Skills

| Jagah | Skills | Haal |
|---|---|---|
| **A001** (19, `cli skills` se) | wallet_profile · whale_transfers · token_flow · exchange_flow · smart_money · stablecoin · bridge · mining · security · smart_contract · nft · network_health · cross_chain · token_unlock · staking · validator · governance · defi · developer_activity | **sab `limited`** — implemented, par data ki seema likhi hai (jaise "no bytecode analysis", "no consensus-layer data"). Sabse bade: smart_money 469 lines, token_flow 314, exchange_flow 287 |
| T02 | `skills/simulate.py` | 1 file |
| A007 | `skills/__init__.py` | khali |
| Claude Code project skills/plugins | **koi nahi** (`.claude/` me sirf launch.json, settings.local.json, worktrees) | — |

Note: T03 ke `$001…$009` "strategy agents" hain (§8), skills nahi. Skill/tool calls ka koi log nahi (`logs/` khali) → usage count nahi nikalta.

---

## 8. Tools

### 8a. Platform commands (`python -m …`, F:\026 se)
| Command | Kaam |
|---|---|
| `live/supervisor.py` | background loop. Jobs: `a001` (30 min) `a002` (2 h) `a003` (1 h) `a015` (15 min) `a015watch` `a015fast` (2 min) `a015listen` `a015outcomes` (1 h) `bus` (5 min: relay → consume → orchestrate → study + trend paper) `prune` (weekly). 3 lanes: slow/fast/quick |
| `bootstrap.relay` · `consume` · `orchestrate [status]` · `study` · `flags list/set/clear` · `crosscheck` · `bus_stats` · `prune` | bus, librarian, orchestrator, scoreboard, pause flags |
| `security.sentinel scan` | 7 checks (registry, manifest, trust, execution, secrets, deviation, contracts). Aaj: **fleet HOLD** (sirf T03) |
| `bootstrap.consumers.alerter` | aakhri alerts dikhata hai |

### 8b. Strategy/research tools (T03)
`scripts/`: `backtest` `train` (walk-forward) `review` `reflect` `research` `scan` (live multi-strategy) `papertrade` `run_live` `run_scalper` `lab` (Idea Lab: doctor/fetch/run/null/report) `trend_paper` `new_agent`.
Strategies: `$001-dennis` (Turtle) · `$002-donchian` · `$003-darvas` · `$004-williams` · `$005-seykota` · `$006-raschke` · `$007-oneil` · `$008-tudorjones` · `$009-scalper` (futures: MTF + predictor + sentiment + testnet broker).
Idea Lab (`core/lab/`): `ideas.py` me 13 apne templates dikhe (sma_cross, ema_cross, donchian_breakout, rsi_reversion, bollinger_reversion, momentum, adx_trend, trend_vol_filter, t01_style, trend_pullback, breakout_vol_confirm, squeeze_breakout, rsi_trend_filter) + T03 strategy agents ke apne rules; PROJECT_STATE 19 templates / 2520 ideas likhta hai (maine 19 alag se nahi gine). Dono real runs: **NO EDGE FOUND**.
Paper brokers: Binance spot/futures testnet, Alpaca paper, OANDA practice. Data: Binance, OANDA, yfinance.

### 8c. A001 `tools/` package (155 files, 15 areas)
adapters · ai · blockchain · core · discovery · governance · lifecycle · marketplace · monitoring · plugins · routing · schemas · security · utils · web (REST/RPC/WS/MCP/gRPC/CLI/Docker adapters; AGENTS.md ke hisaab se tested). Plus `blockchain/` (rpc, ingestion, reorg, flows, security: anomaly/approval_risk/contract/exploit/rpc/rug), `sensors/` (evm rpc, price), `evaluation/` (backtest, labelled, promotion).

### 8d. Manifest ke typed tool names (33 slots, 6 naam)
`http.get` (A002 A003 A005 A007 A015 A013) · `brain.query` · `brain.write` · `store.read` · `rpc.call` (A001 A006) · `mcp.call` (A006 T02). Inka koi implementation registry nahi (`tools/registry` khali, P13).

### 8e. Research (offline, `research/`)
`boom` (early-warning) · `btc` (whales, booms) · `eth` · `eth_reversal` (forward test, ETH scanner live) · `improve` (A005 check-up, recorder) · `master` (MASTER_REPORT) · `t01_study` · `trend` (SMA50/MOM28 — akela jo pre-registered test me tika). Natija: **koi kamai wala model nahi mila**; boom ko predictor mat bolna.

### 8f. Launchers
`desktop/` (Electron: supervisor + T01 + [dashboard] + A005, tray) · `start-026.vbs` · `start-live.vbs` (supervisor + A005) · `stop-026.bat` · `scripts/sentinel.bat` · `.claude/launch.json` (dashboard, t01). `.mcp.json`: LuxAlgo MCP.

---

## 9. Platform (kernel)

| Hissa | Kahan | Haal |
|---|---|---|
| Event bus (SQLite WAL, immutable events, cursors, trace, approvals queue) | `orchestrator/event_bus/` + `data/bus/bus.db` | chalu |
| Conductor / fusion (kamzor input ka confidence, conflicts record) | `orchestrator/core/` | chalu |
| Brain (versioned, namespaced) + librarian | `brain/`, `data/brain/brain.db` | chalu; vector/RAG/KG khali |
| Sentinel + execution gate (`gate.check_action`) | `security/sentinel/` + `security/policies/sentinel.yaml` | chalu; bus har execution-kind action deny karta hai |
| Adapters (bus ke jawab) | `bootstrap/adapters/` a001 a002 a003 a007 a015 + `readers` (A005 T01 T02 T03) | chalu |
| Config | `config/{agents,events,environments,sources,bus.json}` | chalu; `models.yaml` khali |
| CI | `.github/workflows/ci.yml`, `deploy.yml` | maujood (chalne ka haal verify nahi) |
| Docs | `docs/{manual,adr(6),teams,architecture,superpowers(plans 7, specs 9),handoff}` | `docs/{agents,api,runbooks}` khali |

---

## 10. Data sources (kya-kya padhte hain)

- **Registry:** `sources/` S001–S134 (apis 82 rows, infra 22, datasets 8, links 6, mcp 6, models 1). A003 ka apna `docs/source-registry-D001-D145.md`.
- **A002:** RSS (CNBC, MarketWatch, CoinDesk, Cointelegraph, Yahoo Finance), Tiingo, NewsAPI, Telegram, X, Reddit, Binance klines, Alpha Vantage (price), Deribit options-IV, Google Fact Check, transformer/sklearn models. *Sirf config me:* alpaca_news, finnhub, financialjuice (P10).
- **A003:** DefiLlama (protocols, yields, stablecoins, hacks), DexScreener, Binance klines.
- **A005:** Binance public WebSocket + REST (spot, USDT perp).
- **A007:** CC0 JSON dumps (Congress, SEC EDGAR Forms 3/4/5). Upstream aakhri publish 2026-09-07.
- **A015 (17 exchanges):** binance bybit coinbase okx kraken gate bitget mexc kucoin binanceus hashkey bitstamp gemini lbank bitvavo bitso cryptocom; watch sources: announcements (binance okx kucoin bitget), schedules (okx bitget gate), risk tags, wallets, maintenance pages. Bybit is network se unreachable.
- **A001:** RPC providers (15 chains registered, 13 observable; Solana/Bitcoin unobservable — EVM sensor only).

---

## 11. Data jo disk par hai (sirf kal ke inventory ka hawala, maine dobara nahi gina)
bus.db (3,181 events), brain.db (2,728 records), a002.db, a003.db (54k rows), a007.db (17.6k rows), a001.db (840 MB), T01 trades.db (46 trades). T01: spot paper 23 closed, 4 won, −31.97 (12-14 ke handoff ke hisaab se); real engine locked.

---

## 12. Cross-check ka tareeka (taaki kuch chhoot na gaya ho)

1. **Folders ↔ registry ↔ manifests ↔ AGENTS.md §3 ↔ wire.py ↔ sentinel:** `agents/` ke 22 folders, 11 `agent.yaml`, 11 registry entries — set barabar. wire.py me A001 A002 A003 A005 A007 A015 T01 T02 T03 registered; T04, A006 nahi. → P4, P5.
2. **Detectors:** (i) 11 manifests parse kiye (34), (ii) poore repo me `DET-` regex (code + docs), (iii) A001 ka live `cli detectors`, (iv) kal ke inventory ka 46 = 34 + 12 T03 → sab barabar; sirf A001 maturity me mismatch → P1.
3. **Events:** 30 contract files ↔ 26 manifest `produces` + 4 system → 0 missing; relays folder se publisher mila → P5.
4. **Skills:** folder gina (20) ↔ A001 `cli skills` (19) → farq `tests/` folder.
5. **Notifications:** poore repo me telegram/notify/webhook/slack/discord/toast grep, alerter ka code aur `alerts.jsonl` padha, `.env` ke sirf **key naam** dekhe (values nahi).
6. **Branches/worktrees:** 12 worktrees, 12 local branches; har ek ka `main..branch` count → 3 jagah unmerged kaam mila (P3).
7. **Khali folders:** `find -type f` = 0 se.
8. **Sentinel:** `python -m security.sentinel scan` chalaya (read-only) → 10 PASS, T03 HOLD.

**Jo maine verify NAHI kiya:** tests chalaye nahi (sirf gine); A001 `tools/` ke andar har file; kaun-sa process abhi chal raha hai (sirf file-timestamps se andaza); CI workflows chalte hain ya nahi; research ke natije (PROJECT_STATE/BUILD_LOG ke hisaab se likhe); A013/NQ branch ka code chalaya nahi.
