## Session — T03 Strategy Intelligence Hub merge (2026-10-27)

Goal: merge `F:\my-agents\$trategy-master` into 026 as T03, review + fix bugs,
build all SCALPER.md components, add T01 bridge, fleet conventions.

### Source
`F:\my-agents\$trategy-master` (robocopy → `agents/T03_Strategy_Intelligence_Hub/`;
source preserved, no data erased).

### Bugs fixed
- **REG-01 sys.path** (`core/registry.py`): `load_strategy()` now inserts `HUB_ROOT`
  into `sys.path` before importlib execution, so strategy files' `from core.strategy_base
  import StrategySpec` works from any caller (T01 bridge, test runner). `MINOR-FIX`
- **REG-02 bar-dropping** (`core/live/engine.py`): replaced
  `data[data.index < now.normalize()]` with `data.iloc[:-1]` — the old form dropped
  ALL intraday bars on today's date for sub-daily timeframes. `MINOR-FIX`
- **REG-03 market order price** (`core/paper/binance_testnet.py`,
  `core/paper/binance_futures_testnet.py`): `submit_order()` now skips the `price=`
  kwarg for market orders (Binance rejects market orders with a price argument). `MINOR-FIX`

### New files (BUILD-NEW)
- `core/paper/binance_futures_testnet.py` — Binance USD-M Futures Testnet broker;
  `set_sandbox_mode(True)` hard-coded; same market-order price fix applied.
- `core/futures/__init__.py`, `core/futures/mtf.py` — multi-timeframe EMA/ADX/RSI/ATR
  analyzer; chop = alignment=0 OR adx_mean < 20.
- `core/futures/predict.py` — calibrated LogReg candle predictor (sklearn +
  CalibratedClassifierCV); heuristic fallback; only active if OOS accuracy ≥ 52%.
- `core/futures/fuse.py` — signal fuser; Constitution §4: min-confidence floor (never
  average); conflicts recorded not resolved; Gate1=chop, Gate2=scanner, Gate3=predict edge.
- `core/futures/scalper.py` — 24/7 futures execution loop; dry-run by default;
  `armed=False`; `HUMAN_CONFIRM_TOKEN` required to transmit.
- `core/research/sentiment.py` — F&G + CoinGecko sentiment adapters; 1-hour cache;
  graceful degradation.
- `agents/$009-scalper/$009-scalper.agent.md`, `config.yaml`, `README.md` — the
  synthetic futures scalper agent spec and config.
- `AGENTS_INDEX.md` — updated: $009 row added, next-serial=10.
- `scripts/run_scalper.py` — CLI entry point for the futures scalper; `--arm`,
  `--confirm`, `--loop`, `--interval`; dry-run by default; logs to `logs/scalper_*.log`.
- `bridge/__init__.py`, `bridge/t01_bridge.py` — T01 bridge: `scan_consensus()`,
  `backtest_all()`, `best_strategies()`. T01 can use these to check T03 strategy
  win rates without knowing T03 internals.
- `tests/test_t03_foundation.py` — 18-case AGENTS.md §10 suite: 8 behavior tests,
  5 regression tests (REG-01–04), 5 architecture tests (ARCH-01–05). Not yet run
  end-to-end (depends on installed packages).
- `agent.yaml` — T03 manifest (AGENTS.md §2 format): id=T03, trust=2,
  execution_enabled=true (testnet-only), paper_by_default=true.
- `.env.example` — added `BINANCE_FUTURES_TESTNET_API_KEY/SECRET` block.

### Registry / fleet records updated
- `config/agents/registry.yaml` — T03 registered (partial, trust=2,
  execution_agent=true, kernel_wired=false, runtime_verified=false).
- `PROJECT_STATE.md` — T03 bullet added, last-updated bumped to 2026-10-27.

### Self-critique
- **Fragile:** `tests/test_t03_foundation.py` not run end-to-end; sklearn, ccxt,
  pandas must be installed. Tests are well-structured but unverified green.
- **Assumed:** `core/backtest/runner.py::run_backtest` signature inferred from source
  inspection — if its params differ from what the bridge assumes the backtest call will
  fail at runtime.
- **Untested:** `$009-scalper` full pipeline (MTF → predictor → fuser → risk → broker)
  not dry-run yet; predictor training on real Binance data untested.
- **T01 bridge not wired:** bridge exists in T03; T01 has not been modified to call it.
  Operator must add the T03 path to T01's sys.path and call `bridge.scan_consensus()`
  from T01's decision loop.

### Open questions for operator
1. **T01 bridge wiring** — Where in T01's `decide()` loop should the T03 consensus
   signal be consumed? As an additional factor in the existing multi-signal score, or as
   a pre-filter gate?
2. **Kernel wiring** — T03 is standalone like T01. Bus/brain wiring is SP-4; should it
   be the next step or after T01's wiring?
3. **$009-scalper first run** — Ready for a dry-run (`python scripts/run_scalper.py`)?
   Needs ccxt + pandas + sklearn. Predictor will train on first run.

### Next session start
Run `python tests/test_t03_foundation.py` from T03 root to verify the suite. Then wire
T01 bridge into T01's `decide()` in `backend/strategy/engine.py`.

---

## Session — T01 F-track (foundation fixes F1–F4)

Goal: the four small, safe foundation chunks the operator picked — env sync, fee
parity, param audit trail, health + stale-data guard. Verified by execution
(T01 suite 30 → 43, all green).

### Touched files
- `.env.example` (MINOR-FIX) — 15 missing knobs added: PAPER_FEE_PCT,
  REAL_FEE_PCT (new), ATR block, TRAIL block, ADX/REFLECT block, TRUSTED_HOSTS.
- `backend/config.py` (MINOR-FIX) — new `REAL_FEE_PCT` knob (default 0.001);
  PAPER_FEE_PCT comment corrected (no longer "paper-only").
- `backend/trading/fees.py` (BUILD-NEW) — `entry_cost / exit_proceeds /
  round_trip_pnl`: the one shared round-trip formula.
- `backend/trading/paper_engine.py` (MINOR-FIX) — open/close use `fees.*`;
  math identical to before, single source now.
- `backend/trading/real_engine.py` (MINOR-FIX) — `close_trade` records
  **net-of-fee** PnL via `fees.round_trip_pnl(..., REAL_FEE_PCT)` instead of the
  old gross `(fill-entry)*qty`. **Behaviour change (recorded PnL only):** real
  trades now show ~2×fee lower PnL — honest, and comparable with paper metrics
  that feed the 70%-accuracy gate.
- `backend/data/database.py` (MINOR-FIX) — new `param_history` table +
  `insert_param_history / get_param_history`.
- `backend/strategy/engine.py` (MINOR-FIX) — `save_params(params, source,
  reason)` journals only on real change; `_describe_change` fallback;
  `self_tune` passes its accuracy reason.
- `backend/strategy/reflection.py` (MINOR-FIX) — correction passes its
  loss-rate reason.
- `backend/bot.py` (MINOR-FIX) — `last_cycle_ts`, `consecutive_errors`,
  `feed_fresh()`, `_note_cycle_ok/_note_cycle_error`; loop tracks both; N=5
  consecutive failures → `stop()` (auto-pause) + error log + broadcast carries
  the count.
- `backend/main.py` (MINOR-FIX) — `GET /api/health` (liveness + freshness +
  gate) and `GET /api/params/history` (audit trail).
- `tests/test_t01_foundation.py` (BUILD-NEW) — 13 tests: env-sync (incl. a
  regex that fails if a future knob is added to config.py without documenting
  it), fee-helper math, paper-net-PnL, real-net-PnL (fake exchange + unguarded),
  self_tune/reflection journal rows, no-row-on-noop, feed fresh/stale/age,
  auto-pause on Nth error, /api/health + /api/params/history shape.

### Verified by execution
- `python -m pytest tests/ -q` in `agents/T01_Smart_Binance_Intelligence`:
  **43 passed** (30 pre-existing untouched + 13 new). One fix during the run:
  the health test hit the host-allowlist (403) — TestClient now uses
  `base_url=http://127.0.0.1:8000`, no app code changed for it.

### Self-critique
- `REAL_FEE_PCT` defaults to the taker 0.001; the operator must set their real
  VIP/BNB tier (that is the B6 checklist item) or real recorded PnL stays
  slightly pessimistic/optimistic vs the account.
- `param_history` grows unbounded (one row per tuning event — small, but no
  retention policy yet; a trim belongs in the #15 housekeeping chunk).
- Auto-pause `stop()`s the bot but does not raise an alert anywhere (no
  Telegram/email yet — that is #15/N1); the operator only sees it in the
  activity feed + health endpoint.
- `feed_fresh()` when `running=True` but idle-before-first-cycle reads stale —
  honest (no data yet), but the desk should render "warming up", not "stale".

### Open questions for the operator
1. `REAL_FEE_PCT` — your actual Binance fee tier (VIP? BNB discount on/off)?
2. Next track after F: D (data pipe), E1 (backtester), S (scalping)? My vote: E1,
   so self-tune stops learning only from live paper trades.
3. Futures (#14) stays scope-out until spot edge proves — agreed?

### Next session should start at
E1 backtester (`backend/backtest/` + vision-zip importer), or commit this F-track
work — operator's call.

---


# BUILD_LOG.md â€” 026 Intelligence Engine OS

> Append-only history. **Never overwritten.** Current snapshot lives in
> `PROJECT_STATE.md`. Every session records: goal, audit findings, files touched
> (tagged), tests run, decisions with reasons, self-critique, open questions, and
> where the next session starts.

---

## Session 2026-09-04 â€” genesis (documentation system)

### Goal for this session

1. Establish 026's design and documentation system from a clean scaffold.
2. Put the continuity system in place â€” `AGENTS.md`, `PROJECT_STATE.md`,
   `BUILD_LOG.md` â€” plus a living handbook, `docs/MANUAL.md`.
3. Confirm the project's data-exposure surface (git / mail / other devices).

### Audit findings (delta from last session)

No previous session recorded â€” this is session zero for 026. Established by
reading the tree, not assuming:

- `F:\026` is a scaffold: 19 top-level directories, all empty; top-level doc
  files present at 0 bytes.
- **Not a git repository.** No `.git` directory, no remotes. `.github/workflows/`
  holds `ci.yml` and `deploy.yml`, both **0 bytes** â€” inert and unrunnable.
- The path is a plain drive location, not a cloud-sync folder. The only non-empty
  files in the project are the documents produced this session.

Conclusion for the operator's privacy question: **project data does not leave the
machine.** It is not on git, not emailed, not synced to another device. That
changes only if a git remote, deploy target, or connector is added later â€” none
exists today. Recorded in `PROJECT_STATE.md` â†’ *Data-exposure status*.

### The design decision â€” 026 as an OS for a fleet

026 is an operating system that hosts, schedules, and correlates a fleet of
intelligence agents, rather than a single pipeline. The value that justifies the
"OS" framing is **combination**: one agent's sourced finding becomes fuel for
another's, under one governance layer (the sentinel) that never lets a claim
outrun its evidence.

This makes 026's core capability concrete and testable: fuse a news-side rumor
(A002) with an on-chain anomaly (A001) into one correlated finding â€” while keeping
each half's provenance split, never averaging confidence, and never resolving a
disagreement by overwriting it.

The laws the whole system inherits (evidence standard, maturity gates, coverage
before absence, provenance, `no_trade_execution`, downward-only imports) are
written into `AGENTS.md` Â§0 and enforced, per the roadmap, in code the kernel
sessions will build.

### Files touched

| File | Tag | Note |
|---|---|---|
| `README.md` | **BUILD-NEW** | 026 vision, kernel+fleet+services architecture, directory map, honest genesis status |
| `AGENTS.md` | **BUILD-NEW** | Fleet contract â€” manifest schema, cross-agent correlation rules, trust/governance, the 10-step build discipline |
| `PROJECT_STATE.md` | **BUILD-NEW** | Living snapshot; honest "nothing runs yet" state + data-exposure status |
| `BUILD_LOG.md` | **BUILD-NEW** | This file â€” append-only history, genesis entry |
| `docs/MANUAL.md` | **BUILD-NEW** | The living handbook: structure, per-file catalog, security roles, data sources, how it works |

**No source code was written or modified.** There is none to modify at genesis.

### Tests run / passed / failed

| Command | Result |
|---|---|
| any suite | **none** â€” `tests/` is empty, by design at genesis |

No tests were run because none exist and no code was written. Recording this
rather than implying coverage: a green suite would be a lie here, and an empty one
is the truth.

### Decisions made and why

- **026 framed as an OS, not a single agent.** The differentiator is coordination
  and correlation across agents under one governance layer â€” that is what a folder
  of scripts cannot do.
- **Docs describe the target in present tense but the status sections say plainly
  it does not run.** Kept the aspirational architecture readable while refusing to
  let it read as shipped â€” the `Status` / `Honest status` sections carry that.
- **A living manual (`docs/MANUAL.md`) is a first-class artifact.** The operator
  wants a handbook that teaches the whole project â€” structure, every file, security
  roles, data sources â€” and grows as the project grows. The build discipline in
  `AGENTS.md` Â§9.7 now requires updating it whenever a file is created or moved.
- **Confirmed the data-exposure surface before answering it.** Checked for `.git`,
  remotes, workflow contents, and the path â€” did not assert "nothing leaks" from
  memory.

### Proposed improvements (not acted on)

- `PROPOSED`: fill `ARCHITECTURE.md` with the layer ranking and the cross-agent
  correlation contract, so `tests/test_architecture.py` has a spec to enforce.
- `PROPOSED`: write a real `Makefile` whose `doctor` target fails honestly before
  the kernel exists, then passes as each check becomes real.
- `PROPOSED`: seed `.gitignore` and `.env.example` before any secret or venv is
  created, so nothing sensitive is ever tracked even once git is initialised.

### Self-critique â€” what is fragile, assumed, untested

- **Assumed:** that the target directory is `F:\026`. Cheap to correct if wrong â€”
  these five files move; nothing else was created or destroyed.
- **Assumed:** Python 3.11+/pydantic-v2/async-first is the right base. Reasonable
  for this shape of system, but not yet a confirmed operator decision.
- **Untested â€” everything.** These are design and documentation artifacts. Not one
  claim about 026's behavior has been executed, because there is nothing to
  execute. The value is a trustworthy plan and an honest starting line.
- **Fragile:** the docs' credibility depends on future sessions keeping
  `PROJECT_STATE.md` and `docs/MANUAL.md` honest and current. The moment either
  claims something that was never run or built, the whole system is worth nothing.

### Open questions for the operator

1. Kernel-first, or one agent end-to-end first? (Recommend thin kernel + `make doctor`.)
2. Confirm the runtime stack: Python 3.11+ / pydantic-v2 / async-first?
3. Which provider keys will 026 hold, and in what `.env`?

### Next session should start at

**The kernel skeleton â€” see `PROJECT_STATE.md` â†’ "Next session should start at".**
Provision `.venv`, write `config/` (the dependency-free lowest layer), then a
`Makefile` whose `make doctor` verifies interpreter, config load, no-secrets, and
the `no_trade_execution` constant â€” made to fail honestly first. Add
`tests/test_architecture.py` before there is much to import. Record every new file
in `docs/MANUAL.md` as it lands.

Do **not** build an agent before `make doctor` is green.

---

## Session 2026-09-05 â€” stack decision + execution charter evolved

### Goal for this session

1. Choose and record the project's language/technology stack.
2. Resolve the direction question. 026 is confirmed as an **intelligence-driven
   trading system**: world-wide data â†’ real-time analysis â†’ market prediction â†’
   backtest / paper-trade â†’ (eventually) gated real-money execution.
3. Evolve the `no_trade_execution` law into an honest, gated model, since
   real-money execution is now an explicit goal â€” not a silent rewrite.

### Decisions made and why

- **Stack confirmed â€” deliberately minimal.** Python is the whole backend brain
  and fleet (ingestion, MCP connectors, real-time feeds, ML/prediction, analysis,
  backtesting, paper-trading, strategy, risk engine, the gated execution client,
  the API) + TypeScript/React/Next.js for the dashboard + SQL. PostgreSQL +
  TimescaleDB + pgvector as **one** database engine; Redis for cache/queue/bus.
  Rust is reserved for a *measured* hot path only (via PyO3), not adopted now.
  Full breakdown: `docs/STACK.md`. *Why:* two languages doing ~95% of the work
  keeps the evidence-grade discipline holdable for a small team; a polyglot
  backend is surface area, not capability.
- **Rejected: a separate Node runtime for feeds / API.** Python `asyncio` handles
  WebSocket ingestion without a second backend language; Next.js already carries
  the only Node the UI needs.
- **Charter evolved: `no_trade_execution` (never) â†’ gated execution (OFF by
  default).** The old absolute prohibition was honest for an intelligence-only
  platform but false for the operator's actual goal. New law: real-money orders
  fire **only** through the sentinel's gate â€” paper-validated, hard risk limits
  (max position, daily loss cap, kill-switch), human-approvable, default OFF.
  Data connectors stay strictly read-only; execution is an isolated, separate
  path. Every order traces to the evidence that licensed it; nothing fires
  silently.

### Files touched

| File | Tag | Note |
|---|---|---|
| `docs/STACK.md` | **BUILD-NEW** | The chosen language/tech stack and what each language does |
| `README.md` | **DOC-EDIT** | "One rule" bullet, sentinel ASCII label, directory map â†’ gated execution |
| `AGENTS.md` | **DOC-EDIT** | Â§0 law, manifest invariant, sentinel job, correlation flow, trust boundary, escalation list, architecture test, fleet rule 6, roadmap â†’ gated execution |
| `PROJECT_STATE.md` | **DOC-EDIT** | Invariant row + doctor check â†’ gated execution; date + phase bumped |
| `ROADMAP.md` | **DOC-EDIT** | Exchange-connector rule, financial non-negotiable, sentinel roadmap â†’ gated execution |
| `docs/manual/02-structure.md`, `docs/manual/README.md` | **DOC-EDIT** | `no-trade` â†’ `execution-gate` wording |

**No source code was written or modified.** Execution code does not exist; only
the charter now tells the truth about the target.

### Tests run / passed / failed

| Command | Result |
|---|---|
| any suite | **none** â€” `tests/` still empty; no code written this session |

### Self-critique â€” what is fragile, assumed, untested

- **The charter now promises a gate that does not exist.** "Gated execution, OFF
  by default" is a design commitment, not a running control. Until `security/`
  implements the gate and a test proves an order cannot fire without passing it,
  this is a claim, not a safeguard. The first execution-related code **must** be
  the gate and its test â€” never an order path first.
- **The stack is chosen, not validated.** No `.venv`, no `pyproject.toml`, no
  build. The next session must make `make doctor` real before trusting any of it.
- **Real-money execution carries real financial risk.** No prediction or backtest
  result licenses turning the gate on. That decision stays the operator's, per
  stage, after paper-trade evidence.

### Open questions for the operator

1. Which broker/exchange will execution eventually target (read-only data first)?
2. What are the initial hard risk limits (max position, daily loss cap)?
3. Phase 1 (source inventory) remains the current roadmap focus â€” confirm we
   start there next, before any kernel code.

### Next session should start at

**Phase 1 â€” Source & API Inventory** (`ROADMAP.md`). Begin cataloguing the
world-wide data sources (APIs, exchanges read-only, MCP servers) into
`docs/SOURCES.md`, one governed row each, before any connector code. The kernel
skeleton + an honest `make doctor` remains the first code milestone after that.

---

## Session 2026-09-05 (cont.) â€” source inventory seeded

### Goal

Start `ROADMAP.md` Phase 1: create `docs/SOURCES.md`, the master source inventory,
per the operator's intent â€” **all markets worldwide, all source types, free-tier
first, paid later.**

### Decisions made and why

- **Structure covers the whole world; seed covers it via aggregators.** "All
  sources in the world" is unbounded, so the catalog is organised by domain
  (crypto market + on-chain, global equities, forex, commodities/indices/rates,
  macro, news, sentiment, reference, MCP) â€” nothing excluded â€” and seeded with the
  strongest **free** sources per domain. Preferred high-coverage aggregators/
  libraries (CCXT = 100+ crypto exchanges; yfinance / Twelve Data / Alpha Vantage
  = global equities+fx+commodities; FRED / World Bank / IMF = global macro; GDELT =
  global news) so one connector covers a large slice of "the world."
- **Seed rows are `â¬œ planned` and explicitly unverified.** Rate limits, costs, and
  auth are best-known values, not confirmed. A row is promoted â¬œ â†’ ðŸ”œ (docs
  verified) â†’ âœ… (connector lands a raw, cited record). This keeps the catalog
  honest: nothing claims to be "real" on an unchecked value.
- **Free-tier now, paid shortlisted.** Paid/limited sources (Dune, Whale Alert,
  Trading Economics, X/Twitter, Polygon paid) are catalogued as `PAID-LATER`.
- **Proposed new agents A05 (Market Data) and A06 (Macro/Econ).** "All markets"
  needs consumers beyond the four agents in `AGENTS.md` Â§3. Flagged as proposals,
  not silently added to the fleet contract.

### Files touched

| File | Tag | Note |
|---|---|---|
| `docs/SOURCES.md` | **BUILD-NEW** | Master source inventory â€” ~55 free-tier global sources across 10 domains, seeded â¬œ unverified |
| `ROADMAP.md` | **DOC-EDIT** | Phase 1 `SOURCES.md` deliverable ticked (created; rows unverified) |
| `PROJECT_STATE.md` | **DOC-EDIT** | Added `docs/STACK.md` + `docs/SOURCES.md` to "what exists"; next-session points at source verification |

### Tests run / passed / failed

| Command | Result |
|---|---|
| any suite | **none** â€” still docs only; no code written |

### Self-critique

- **The inventory's values are unverified.** Every rate limit / cost / auth is a
  seed to check against provider docs, not a fact. If a connector is built off an
  unverified row, that violates the catalog's own rule â€” verify first.
- **A05 / A06 are not real agents.** Until confirmed and written into `AGENTS.md`,
  "Consumed by A05/A06" is a plan, not a wiring.
- **`docs/MANUAL.md` not yet updated** for `STACK.md` / `SOURCES.md` â€” pending, so
  the file catalog is momentarily behind reality.

### Next session should start at

Verify the highest-value free rows first (advance â¬œ â†’ ðŸ”œ): the aggregators that
buy the most coverage â€” CCXT, yfinance/Twelve Data, FRED, GDELT â€” then pick the
first sources to make âœ… real in Phase 2 (thin, typed connectors landing raw,
cited records). Also: confirm A05/A06 with the operator, and fold `STACK.md` /
`SOURCES.md` into `docs/MANUAL.md`.

---

## Session 2026-09-05 (cont. 2) â€” operator master list researched & organized

### Goal

The operator supplied a real 40-source master list (Crypto 17 Â· Stock 15 Â·
Blockchain & Sentiment 8). Research each, then rewrite `docs/SOURCES.md` around the
real list â€” replacing the earlier illustrative seed.

### Research findings (web-verified 2026-09-05) â€” the value-add

Seven sources were **not** what the list assumed; catching these prevents building
against dead or paid endpoints:

- **IEX Cloud â†’ DEAD.** Shut down 2024-08-31; all endpoints off. Removed from buildable set; migrate path noted (Alpha Vantage / Polygon / FMP).
- **CoinCap â†’ paid now.** Keyless `api.coincap.io/v2` is gone (NXDOMAIN); v3 needs key + prepaid credits. Re-tagged `PAID-LATER`.
- **Massive.com â†’ not a data source.** It is a residential-proxy / web-scrape infra vendor. Re-tagged `INFRA` (useful for scraping API-less sites, not a feed).
- **Glassnode â†’ API paid.** Free is web-only, Tier-1, 24h. `PAID-LATER`.
- **CryptoQuant â†’ free plan has no API.** `PAID-LATER`.
- **Dune â†’ free API gutted** (~Sept 2026, view-only / minimal credits). `PAID-LATER`.
- **Kaiko â†’ free = research charts only**; raw feeds enterprise. `PAID-LATER`.

### Decisions made and why

- **Introduced an `Access` taxonomy.** The list is not all live APIs â€” it mixes
  `live-api`, `onchain`, `bulk-dataset` (Kaggle/HF/AWS/GCP/Stooq/Binance-vision),
  `query-platform` (Dune/Glassnode/Kaiko), one `model` (FinBERT â€” not data), and
  `infra` (Massive proxy, OpenBB SDK). Each now has a distinct landing target, so a
  dataset loader and a model wrapper are not mistaken for API connectors.
- **`docs/SOURCES.md` rewritten** around the operator's real list; earlier seed
  retired. High-coverage free multipliers not on the list (CCXT, Frankfurter,
  Reddit, Fear&Greed) parked in a "recommended additions" section, not silently
  mixed in.
- **Status honesty:** rows I web-checked today are ðŸ”œ; rows I know but did not
  verify limits for are â¬œ (limits to confirm before a connector).

### Files touched

| File | Tag | Note |
|---|---|---|
| `docs/SOURCES.md` | **BUILD-REWRITE** | Operator's 40 sources, researched, organized by access type; 7 gotchas surfaced |
| `PROJECT_STATE.md` | **DOC-EDIT** | `docs/SOURCES.md` row updated to "built / researched" |

**No source code written.** Docs only.

### Tests run / passed / failed

| Command | Result |
|---|---|
| any suite | **none** â€” docs only |

### Self-critique

- **â¬œ rows are still unverified.** Rate limits/costs for the well-known APIs
  (CoinGecko, Alpha Vantage, Finnhub, Polygon, Twelve Data, Etherscan, FRED, â€¦) are
  from prior knowledge, not today's docs â€” confirm before building each.
- **Free tiers move.** Today's ðŸ”œ truth can change (CoinCap and Dune both changed
  recently). Re-verify at connector-build time, not just here.
- **Buildable-now set is smaller than 40.** After removing DEAD (IEX) and
  PAID-LATER (CoinCap, Glassnode, CryptoQuant, Dune, Kaiko) and non-feeds (Massive
  infra, FinBERT model), the free live/bulk set is what Phase 2 should start on.

### Next session should start at

Pick the **first free, high-value sources to make âœ…** in Phase 2 â€” likely the free
live APIs (Binance public, CoinGecko, yfinance, Finnhub, FRED, GDELT) and a couple
of bulk datasets â€” write one thin, typed connector each landing a raw, cited record.
Confirm A05/A06 with the operator; fold `STACK.md` / `SOURCES.md` into `docs/MANUAL.md`.

---

## Session 2026-09-05 (cont. 3) â€” source catalog moved to `sources/` folder

### Goal

Operator's call: keep the source catalog in a **dedicated folder, split by type**
(one file for APIs, one for links, one for MCP, etc.) rather than a single
`SOURCES.md`.

### Decision â€” organize by *access type*, tag domain per row

New top-level `sources/` folder, one file per access method:
`apis.md` Â· `datasets.md` Â· `links.md` (inbox + portals) Â· `mcp.md` Â· `models.md`
(FinBERT â€” not data) Â· `infra.md` (Massive proxy, OpenBB SDK â€” not feeds) Â· `README.md`.

*Why type, not market:* it maps 1:1 to how you connect and to `integrations/`
folders; the set of types is small and bounded (won't sprawl as "all the world" is
added). The market/domain (crypto/stock/macroâ€¦) is a **column** inside each file, so
"all crypto" is still filterable.

**The rule that future-proofs it** (operator asked "will this cause future
problems?"): every source has a **global stable ID** (`S0xx`) that never changes;
**one row = one source + one access method**; a hybrid source (Binance = API S002 +
bulk S001) gets a row per method, cross-linked by ID; new URLs land in `links.md`
(inbox) then get triaged. So moving a row between files later is painless â€” the ID
is the anchor, not the filename.

### Files touched

| File | Tag | Note |
|---|---|---|
| `sources/README.md` + `apis.md` `datasets.md` `links.md` `mcp.md` `models.md` `infra.md` | **BUILD-NEW** | The source registry, split by type; 40 sources distributed with global IDs |
| `docs/SOURCES.md` | **BUILD-REWRITE** | Now a pointer stub â†’ `sources/README.md` (no duplicated content â†’ no drift) |
| `README.md` | **DOC-EDIT** | Directory map: added `sources/` (Governance layer) |
| `ROADMAP.md` | **DOC-EDIT** | Phase 1 deliverable now points at the `sources/` folder |
| `PROJECT_STATE.md` | **DOC-EDIT** | "What exists" reflects the `sources/` folder + the pointer stub |

**No source code written.** Docs/catalog only.

### Self-critique

- **A new top-level folder was added** (`sources/`). It overlaps conceptually with
  `integrations/` (code) and `config/` (config) â€” mitigated by stating the split
  explicitly in `sources/README.md` ("what lives elsewhere"). If it ever confuses,
  it can fold under `docs/` with no ID changes.
- **`docs/MANUAL.md` still not updated** for `STACK.md`, the `sources/` folder, or
  the gated-execution charter â€” the handbook is now several changes behind. Pending.
- Same-day churn: `SOURCES.md` was created, filled, researched, then moved in one
  day. The moves are cheap (docs only, IDs stable) but the operator should confirm
  the `sources/` layout is what they want before more sources are poured in.

### Next session should start at

Await the operator's remaining source URLs (they land in `sources/links.md` inbox,
then get triaged into the type files). Then confirm A05/A06 and update
`docs/MANUAL.md` to catalog the new `sources/` folder + `STACK.md`.

---

## Session 2026-09-05 (cont. 4) â€” manual update + full consistency audit

### Goal

Update the manual for everything built this session, and audit all docs for drift /
organization â€” the operator wants everything finely organized.

### Audit findings & reconciliations

- **Naming reconciliation (important).** The genesis entry above records a file
  `docs/MANUAL.md` tagged BUILD-NEW. In reality the manual was created as the
  **`docs/manual/` folder** (`README.md` index + `01-overview.md` + `02-structure.md`);
  no `docs/MANUAL.md` file ever existed. Per the "reconcile explicitly, never
  silently" rule, that genesis line is left as history and corrected here. All live
  references to `docs/MANUAL.md` in `README.md`, `AGENTS.md`, and `PROJECT_STATE.md`
  were repointed to `docs/manual/` this session.
- **Stale hard-rule in the manual.** `docs/manual/01-overview.md` still said 026
  would "sign a transaction, place a trade, or move any funds" â€” contradicting the
  gated-execution charter adopted earlier today. Rewritten to the gated model, and a
  "will act via the gated layer" line added to what 026 *will* do. The now-false
  "never give financial advice" bullet was replaced with "never present a prediction
  as a certainty" (consistent with both the ethos and the trading purpose).
- **`sources/` folder was absent from the manual.** Added to `02-structure.md`
  (top-level table + a per-file sub-section) and given a full new section 05.

### Files touched

| File | Tag | Note |
|---|---|---|
| `docs/manual/05-data-sources.md` | **BUILD-NEW** | New manual section â€” governs the `sources/` registry, the 4 layers, non-negotiables |
| `docs/manual/README.md` | **DOC-EDIT** | Section 05 now written + linked |
| `docs/manual/01-overview.md` | **DOC-EDIT** | One-liner + will/never rules â†’ gated-execution honest |
| `docs/manual/02-structure.md` | **DOC-EDIT** | Added `sources/` (top-level + files) and the `docs/` top-level files note |
| `README.md`, `AGENTS.md`, `PROJECT_STATE.md` | **DOC-EDIT** | `docs/MANUAL.md` â†’ `docs/manual/` (8 references) |

**No source code written.** Docs only.

### Tests run / passed / failed

| Command | Result |
|---|---|
| grep sweep: `docs/MANUAL.md`, stale trade rules | **clean** in live docs â€” only append-only BUILD_LOG history retains the old names (by design) |
| any suite | **none** â€” docs only |

### Self-critique â€” what's still not organized

- **`ARCHITECTURE.md` and `CHANGELOG.md` are 0 bytes.** Present but empty. Honest at
  genesis (history lives in `BUILD_LOG.md`), but untidy â€” decide whether to fill them
  with pointers or delete them.
- **Manual sections 03 (Architecture), 04 (Security), 06 (Agents), 07 (Glossary),
  08 (Manual log) are still planned.** `01-overview.md` and `02-structure.md` link
  forward to `04-security.md`, which does not exist yet â€” a dangling link until that
  section is written (expected per the "one at a time" plan, but worth knowing).
- **`docs/manual/` sub-folders** (`architecture/`, `adr/`, `api/`, `agents/`,
  `runbooks/`) described in `02-structure.md` do not exist as folders yet â€” they are
  the documented target.

### Next session should start at

Await the operator's remaining source URLs (â†’ `sources/links.md` inbox â†’ triaged).
When ready, write manual section 04 (Security) so the forward links resolve, and
confirm the A05/A06 agents. Decide the fate of the empty `ARCHITECTURE.md` /
`CHANGELOG.md`.

---

## Session 2026-09-05 (cont. 5) â€” pointer stubs + fix all broken links

### Goal

Operator: give `ARCHITECTURE.md` / `CHANGELOG.md` pointer stubs, and fix all errors.

### What was done

- **`ARCHITECTURE.md`** â€” pointer stub â†’ README architecture, `docs/manual/`,
  `AGENTS.md`, `04-security.md`, `STACK.md`, `BUILD_LOG.md`. (Full write-up will be
  manual section 03.)
- **`CHANGELOG.md`** â€” pointer stub â†’ `BUILD_LOG.md` (history), `PROJECT_STATE.md`
  (current), `ROADMAP.md` (planned). A versioned changelog starts at first release.
- **Broken link fixed.** A repo-wide link scan found the only broken internal link:
  `04-security.md`, referenced from `01-overview.md`, `02-structure.md`, and
  `05-data-sources.md`, but the file did not exist. **Wrote `docs/manual/04-security.md`**
  (sentinel, trust levels, the execution gate, secrets, evidence guarantees â€”
  plain-language guide to `AGENTS.md` Â§0/Â§6) and linked it from the index.
- **PROJECT_STATE correction.** The "what exists" table listed `ROADMAP.md` as
  "â¬œ empty, 0 bytes" â€” but it has ~7 KB of content. Split that row: `ROADMAP.md`
  âœ… written; `ARCHITECTURE.md`/`CHANGELOG.md` âœ… pointer; only `Makefile` /
  `requirements.txt` remain â¬œ empty.

### Files touched

| File | Tag | Note |
|---|---|---|
| `ARCHITECTURE.md`, `CHANGELOG.md` | **BUILD-NEW** | Pointer stubs (were 0 bytes) |
| `docs/manual/04-security.md` | **BUILD-NEW** | New manual section â€” resolves 3 dangling links |
| `docs/manual/README.md` | **DOC-EDIT** | Section 04 written + linked |
| `PROJECT_STATE.md` | **DOC-EDIT** | Manual sections + fixed the ROADMAP "empty" error |

### Tests run / passed / failed

| Command | Result |
|---|---|
| repo-wide markdown link scan (resolve every `](*.md)` target) | **PASS â€” 0 broken links** |
| grep: stale `docs/MANUAL.md` / trade rules in live docs | **clean** (only BUILD_LOG history retains old names) |
| any suite | **none** â€” docs only |

### Still empty (planned placeholders, not errors)

`Makefile`, `requirements.txt` (+ `requirements/{base,dev,prod}.txt`),
`.env.example`, `.gitignore`, `.editorconfig` â€” 0 bytes, to be filled when the
build/deps and confirmed source keys arrive. `.env.example` waits on which source
keys 026 will hold; `.gitignore` should be seeded before any `git init`.

### Next session should start at

Await the operator's remaining source URLs (â†’ `sources/links.md` inbox). Open
items: confirm A05/A06 agents; seed `.gitignore` + `.env.example` when keys are
decided; write manual section 03 (Architecture) so `ARCHITECTURE.md` can point at a
real section.

---

## Session 2026-09-06 â€” Phase-1 docs hardening (audit â†’ repair â†’ improve)

### Goal

Operator's call: stay in **Phase 1, docs only, no code.** Audit the existing docs for
real defects/drift (evidence-grade â€” grep, don't assume), then repair and improve them
so the source registry follows its own provenance rules. Four approved workstreams:
registry integrity, schema alignment, A05/A06 resolution + missing sources, and new
doc sections (glossary + ADRs + Phase-1 exit criteria).

### Audit findings (grep-verified, the value-add)

- **Source registry lost its own provenance.** `grep -rhoE 'S0[0-9]{2}' sources/`
  showed 8 gap IDs (`S018, S019, S030, S035â€“S039`) with **no master index** to answer
  "where is S030?". The loose "40 sources" count didn't reconcile (39 distinct IDs incl.
  dead `S023`; ~38 rows).
- **Catalog didn't deliver its promised schema.** `ROADMAP.md`'s template requires
  Provenance-field / Landing-folder / Rate-limit / Cost columns; `apis.md`/`datasets.md`
  rows had none (all merged into a prose "Free reality" column). `mcp.md` had a
  provenance column â†’ internal inconsistency.
- **Registry â†” contract mismatch.** Half the `sources/` rows targeted `A05`/`A06`,
  which `AGENTS.md` Â§3 didn't define. Manual `02` said "A01â€¦A08" â€” A08 had no source.
- **Planned sections missing:** Glossary (manual 07), ADRs (`docs/adr/` empty), and no
  Phase-1 "done" definition.
- **Recommended free sources never landed:** CCXT, Frankfurter, Reddit, Fear&Greed
  were noted only in prose.

### Decisions made and why

- **Master index lives in `sources/README.md`** (operator's call in the plan, over a
  separate `INDEX.md`) â€” one discoverable entry point. Gap IDs recorded as
  **reserved/dropped, never reused** (rule #1), so gaps are accounted-for, not silent.
- **Canonical row schema defined once in `sources/README.md`; type-files cite it.**
  `apis.md`/`datasets.md` now carry Rate-limit, Cost, Lands-in, Provenance-field, ToS.
  Unverified values marked `TBV`/`check` â€” **no fabrication**; existing â¬œ/ðŸ”œ status
  semantics preserved (â¬œ still means limits unverified).
- **A05/A06 promoted to `planned` fleet agents** in `AGENTS.md` Â§3 + Â§12 (not
  reassigned â€” half the catalog genuinely feeds them). Formalized in `ADR-0004`.
- **4 new sources landed** with fresh IDs S048 (CCXT), S049 (Frankfurter), S050
  (Reddit), S051 (Fear&Greed) â€” gap IDs deliberately left unallocated for clean history.
- **ADRs formalize existing decisions** (OS-for-a-fleet, gated execution, minimal
  stack, sources-by-type) â€” no new decisions; just findable/durable versions of
  `BUILD_LOG` history.

### Files touched

| File | Tag | Note |
|---|---|---|
| `sources/apis.md` | **BUILD-REWRITE** | New 13-col schema; + S049/S050/S051 |
| `sources/datasets.md` | **BUILD-REWRITE** | Schema-aligned (Access instead of rate limit) |
| `sources/infra.md` | **DOC-EDIT** | Schema + CCXT (S048) |
| `sources/mcp.md`, `sources/models.md` | **DOC-EDIT** | Schema-aligned subset |
| `sources/README.md` | **BUILD-REWRITE** | Master index + canonical schema + count reconcile; A05/A06 caveat removed |
| `AGENTS.md` | **DOC-EDIT** | Â§3 A05/A06 rows (+ dedup of a concurrent-edit collision), Â§12 roadmap |
| `docs/manual/02-structure.md` | **DOC-EDIT** | A08â†’A06 fix (concurrent), Files section populated, adr note |
| `docs/manual/README.md` | **DOC-EDIT** | Section 07 â†’ written + linked |
| `docs/manual/07-glossary.md` | **BUILD-NEW** | The glossary â€” all 026 terms |
| `docs/adr/README.md` + `ADR-0001â€¦0004` | **BUILD-NEW** | ADR index + 4 records |
| `ROADMAP.md` | **DOC-EDIT** | Deliverables ticked + Phase-1 "definition of done"; template â†’ points at canonical schema |
| `PROJECT_STATE.md` | **DOC-OVERWRITE** | New snapshot: counts, new files, A01â€“A06 |

**No source code written.** Docs only, per the operator's constraint.

### Tests run / passed / failed

| Command | Result |
|---|---|
| `grep -rhoE 'S0[0-9]{2}' sources/` â†’ reconcile against master index | see verification below |
| repo-wide markdown link scan | see verification below |
| any code suite | **none** â€” docs only |

### Concurrency note (reconcile explicitly, not silently)

Mid-session, a **concurrent editor** (a parallel session applying the same plan)
touched `AGENTS.md` and `docs/manual/02-structure.md` â€” A05/A06 and the A08â†’A06 fix
landed twice, briefly producing a duplicated/broken fleet table. Caught it, merged to a
single clean version (kept the "Intelligence"-suffixed naming + ADR-0004 reference),
and the operator confirmed **single-writer** for the rest of the session. Recording
here per the "reconcile explicitly" rule.

### Self-critique â€” fragile / assumed / untested

- **Rate-limit/cost values are still mostly unverified.** The schema now has the
  columns, but â¬œ rows carry prior-knowledge numbers, not today's provider docs. `TBV`
  marks the genuinely-unknown; the â¬œ status still means "verify before building."
- **The 8 reserved IDs are assumed droppable.** Their original candidates aren't in the
  repo, so "reserved/dropped" is the honest label â€” but if the operator recalls a real
  source for one, that history is lost to us. Flagged as an open question.
- **New-source rows (S048â€“S051) are â¬œ unverified** â€” landed as governed rows, not yet
  web-checked. Same rule as any â¬œ.
- **A05/A06 scope is thin.** They're rostered as `planned` with one-line domains; their
  detectors, coverage, and per-agent specs don't exist (manual Â§06 still planned).

### Open questions for the operator

1. The 8 reserved IDs â€” any real source you meant for them, or leave reserved?
2. Next: keep verifying â¬œ source rows, or start the deferred docs-only **Tier-1 design
   specs** (schemas / correlation / validation / coverage / execution-gate)?
3. Seed `.env.example` key-*names* now, or defer to connector time?

### Next session should start at

Phase 1 is near its "definition of done" (`ROADMAP.md`). Docs-only remaining: verify
top free rows â¬œ â†’ ðŸ”œ, list the buildable-now set, decide `.env.example`. Or, on the
operator's word, begin the **Tier-1 design specs** (still docs, no code). Do not start
connector/kernel code until the operator green-lights it.

---

## Session 2026-09-06 — CIE-OS migration + SP-1 fleet conformance

### Goal for this session

Bring the CIE-OS project's full code/data into 026 without losing the source, then
begin adapting it into 026's architecture. Operator directive: copy everything,
keep `F:\CIE-OS` intact, verify code, fix errors, and ask before anything risky.

### Audit findings (delta from last session)

- `F:\CIE-OS` is a separate git project (~1 GB / ~11k files) whose *real* content is
  two agents: `A001_Blockchain_Intelligence` (large, ~700 MB of it SQLite `.db` data)
  and `A002_News_Intelligence`. Its `src/`, `config/`, `docs/`, `scripts/` are empty.
- Both agents already match 026's design closely: A001/A002 IDs + domains match
  `AGENTS.md` §3; both are self-contained vertical pipelines (§1); both already obey
  the §0 laws (evidence ceiling, maturity gate, coverage-before-absence, split
  provenance, downward-only imports).
- **Gated-execution law verified by evidence, not trust:** A001 declares
  `NO_TRADE_EXECUTION = True` once in `config/constants.py` (not env-readable) and
  `tests/test_security.py` bans every signing primitive + asserts no write/REST path.
  A002 has no wallet/order path (news → prediction only).

### Decisions (with reasons)

Operator chose (asked via structured questions):
1. **Copy-as-is first, adapt later** — staged, lowest risk.
2. **Copy all data incl. the big `.db` files** — "jitna bhi data hai".
3. **Copy secrets but git-ignore them** — practical + safe.
4. **Merge same-named docs** — nothing lost.
5. Adapt phase starts with **SP-1 (fleet conformance) + SP-2 (laws audit)**, kernel
   (SP-3/SP-4) and deep-verify (SP-5) deferred.
6. Fleet status label = **substantial** (code + tests present; runtime-verify pending).

### Files touched (tagged)

- `agents/A001_Blockchain_Intelligence/**`, `agents/A002_News_Intelligence/**` —
  `data correction` (migrated as-is from CIE-OS; junk `.venv/.git/__pycache__/*.pyc/
  caches` excluded; 1221 + 59 real files, verified lossless).
- `integrations/CIE-OS/**` — `BUILD-NEW` (lossless mirror of CIE-OS's non-agent
  supporting files for provenance; CIE-OS `.claude` kept as reference, NOT activated).
- `agents/A001_.../agent.yaml`, `agents/A002_.../agent.yaml` — `BUILD-NEW` (026 §2 manifests).
- `config/agents/registry.yaml` — `BUILD-NEW` (fleet registry; was 0 bytes).
- `AGENTS.md` — `MINOR-FIX` (§3 A001/A002 planned→substantial + migration note; also
  CIE-OS's AGENTS.md merged below a marker).
- `docs/manual/02-structure.md` — `MINOR-FIX` (`agents/` section: empty→A001/A002 landed).
- `PROJECT_STATE.md` — `MINOR-FIX` (honest-status updated: kernel still empty, two
  agents migrated in; CIE-OS's PROJECT_STATE merged below a marker).
- `requirements.txt`, `.gitignore` — `MINOR-FIX` (merged CIE-OS deps; secrets +
  Python junk added to `.gitignore`).

### Tests / verification run

- Copy integrity: source real-files == dest real-files for both agents (junk excluded).
- **Syntax compile:** `py_compile` over all 841 `.py` files → **841 OK, 0 failures**
  (Python 3.14.7). This is syntax only; imports/tests not yet run (SP-5).

### Self-critique — fragile / assumed / untested

- **Untested:** nothing has been *run*. 841-file syntax pass ≠ working. A001 targets
  `python >= 3.11`; system is 3.14 — heavy optional deps (chromadb/grpcio/asyncpg)
  may lack 3.14 wheels. Deferred to SP-5.
- **Assumed:** manifest `memory` namespaces + `tools` are the *target* 026 contract;
  the agents are NOT wired to a shared brain/bus/tool-registry (those don't exist).
  `status: substantial` reflects source, not runtime.
- **Assumed:** A001 detector list in the manifest = the four wired to
  `evaluation/labelled.py`; the fuller catalog (`docs/intelligence/detection-catalog.md`)
  has more whose per-detector build state was not individually re-verified.
- **Fragile:** `__pycache__/*.pyc` generated by the syntax check now sit in the
  agent trees (git-ignored). Harmless; can be swept.

### Open questions for the operator

- Big `.db` files (~700 MB) are copied and kept on disk but git-ignored — confirm
  that's the intended long-term home (vs `data/` conventions in §2 structure).
- SP-3/SP-4 (build the kernel + wire the agents to it) is the large next effort and
  changes interfaces the agents depend on — needs its own design pass before code.

### Where the next session starts

SP-2 laws audit is done (recorded above). Next: either **SP-5 deep-verify** (venv +
deps + run each agent's tests, fix failures) or **SP-3 kernel design**. Operator to
choose. No kernel/connector code until then.

### Addendum — SP-5 deep-verify (2026-09-07)

Operator chose SP-5. Provisioned `F:\026\.venv` on **Python 3.14.7** (only version on
the machine; agents target `>=3.11`). Installed lean core+dev deps only —
`pydantic 2.13.5` / `pydantic-core 2.46.5` (3.14 wheel exists, no source build) /
`pydantic-settings` / `aiosqlite` / `pytest 9.1.1` / `pytest-asyncio` / `pytest-timeout`.

Results (verified by execution):
- **A001** — `python -m pytest -q` in the agent dir → **1831 passed, 1 skipped, 0 failed**
  in 61s. (README claimed 782; the suite is larger.)
- **A002** — 7 standalone offline suites run as scripts → **212 checks passed, 0 failed**
  (core 38, narrative 33, verification 28, impact 34, learning 35, phase6 31, phase7 13).

**Self-critique:** A002 passed *without* numpy/pandas/sklearn/transformers installed —
its ML paths (sklearn training, HF transformer detector, pandas correlation) took the
documented rule fallback and were **not exercised**. Installing those (esp. torch via
transformers) is a separate, heavier step with 3.14-wheel risk; deferred. A001's
detectors remain unvalidated (no measured error rate; archive key needed) — verification
here proves the code runs and its tests pass, not that any detector may alert.

Records updated: `config/agents/registry.yaml` (`runtime_verified: true`),
`PROJECT_STATE.md` (honest status). Next open work: SP-3 kernel design → SP-4 wiring.

---

## Session 2026-09-07 — SP-3 slice 1: the sentinel (conformance enforcer)

### Goal for this session

Build the first kernel slice the operator chose: a static, read-only **sentinel**
that reads the fleet and proves each agent's real code matches its declared manifest
(trust, execution-gate, secrets, registry agreement, deviation-only). Spec:
`docs/architecture/sentinel-conformance-design.md`; plan:
`docs/superpowers/plans/2026-09-07-sentinel-conformance.md`.

### Audit findings (delta)

- 026's `security/` was an empty scaffold; no platform code existed there.
- A001 already enforces its own read-only boundary in `tests/test_security.py`; the
  sentinel generalizes that idea to the whole fleet as declared policy.

### Files touched (tagged) — all `BUILD-NEW` unless noted

- `security/__init__.py`, `security/sentinel/__init__.py`, `security/sentinel/tests/__init__.py`
- `security/policies/sentinel.yaml` — policy-as-data (banned primitives, secret patterns,
  advice terms, trust rule, registry paths).
- `security/sentinel/policy.py`, `report.py`, `scan.py`, `fleet.py`, `sentinel.py`, `__main__.py`
- `security/sentinel/checks/`: `base.py`, `manifest.py` (C1), `trust.py` (C2),
  `execution.py` (C3), `secrets.py` (C4), `registry.py` (C5), `deviation.py` (C6)
- `security/sentinel/tests/`: `test_policy.py`, `test_report.py`, `test_scan.py`,
  `test_fleet.py`, `test_checks_manifest_trust.py`, `test_checks_exec_secrets.py`,
  `test_checks_registry_deviation.py`, `test_sentinel_integration.py`
- `requirements/base.txt` — `MINOR-FIX`, added `PyYAML` (sentinel + agents parse YAML).
- `scripts/sentinel.bat` — Windows one-click entry.
- `PROJECT_STATE.md`, `docs/manual/02-structure.md` — `MINOR-FIX` (record the sentinel).

### Tests run (verify by execution)

- `python -m pytest security/sentinel/tests -q` → **28 passed** (Python 3.14.7 venv).
- `python -m security.sentinel scan` → fleet verdict **HOLD** (exit 1): **A002 PASS**;
  **A001 HOLD** on one best-effort deviation flag (`decision/recommendations.py:10:
  'should buy'`), reviewed as **benign** — the docstring says the module emits
  "nothing about what anyone should buy or sell" (it declines advice). No `FAIL`.

### Decisions & a real fix surfaced by running against real code

- Operator decisions (2026-09-07): C6 = flag **and** best-effort check; `HOLD` = exit 1
  (warning); include C5 registry↔§3 cross-check.
- **Secrets false-positive fixed:** the initial `0x[0-9a-fA-F]{64}` private-key pattern
  flagged A001's public **event-topic hashes** (`contracts/signatures.py` TRANSFER_TOPIC
  etc.). Replaced with a **context-gated** pattern (only a 0x/hex value assigned to a
  `private_key`/`mnemonic`/`secret_key`-named var). Locked with two regression tests
  (hash → PASS, `PRIVATE_KEY = "0x…"` → FAIL). Also refined C6 advice terms to
  advice-*shaped* phrases and excluded `tests/`/`fixtures/` — cut A001 deviation noise
  from 10 hits to 1.

### Self-critique — fragile / assumed / untested

- **C6 is best-effort** and text-based: it still flags an advice-shaped phrase inside a
  docstring (the one remaining A001 HOLD). Properly distinguishing an *emitted* string
  from a docstring needs AST work — a slice-2 improvement, named not hidden.
- **Deferred (out of slice-1 scope):** the runtime gate interface (`sentinel.check`),
  the money execution-gate state machine, and architecture-law (downward-only import)
  checks. These are named in the spec §2 as future slices.
- The sentinel scans source as text; it does not import agents (downward-only imports
  preserved).

### Open questions for the operator

- Should slice 2 add AST-based C6 (distinguish docstrings from emitted output) so A001
  reaches `PASS`, or is the current best-effort HOLD-for-review acceptable?
- Next kernel piece: SP-3 slice 2 (runtime gate seam) or the message bus (SP-4)?

### Where the next session starts

Sentinel slice 1 is built, tested (28 passed), and runs over the real fleet. Next:
operator picks slice 2 (runtime gate / bus). No bus/connector code until then.

---

## Session 2026-09-07 (cont.) — C6 AST upgrade + runtime gate + message bus

Operator: "1,2,3 complete karo" — do all three of the offered next steps. Done in
order smallest→largest, each test-first.

### 3 · C6 deviation AST upgrade  (`BUILD-NEW` scan helper, `MINOR-FIX` deviation)

- Added `security/sentinel/scan.py::python_string_literals` — AST-based; yields only
  **non-docstring** string literals (a docstring that declines advice must not itself
  read as advice). `deviation.py` now scans those, with a raw-text fallback on parse error.
- Result: A001's remaining benign HOLD (`recommendations.py` docstring "should buy") is
  gone. **Fleet verdict is now PASS** (`python -m security.sentinel scan` → A001 PASS,
  A002 PASS, exit 0). Genuine emitted advice is still caught (tests prove it).

### 2 · Runtime gate seam — `security/sentinel/gate.py`  (`BUILD-NEW`)

- `check_action(action, agent_manifest) -> GateResult(Decision.{ALLOW,HOLD,DENY})`.
  Deny-by-default: execution/trade/transfer/sign kinds → **DENY** (ADR-0002: no order
  without a gate that does not exist); `requires_approval` tool → **HOLD**; trust above
  the agent's level → DENY; tool outside declared surface → DENY; else ALLOW.
- The seam the bus calls; nothing else calls it yet. 5 tests.

### 1 · Message bus — `orchestrator/event_bus/`  (`BUILD-NEW`)

- `message.py` (Message + Budget + Response, wire dict with `from`), `trace.py`
  (append-only, replayable TraceLog), `bus.py` (MessageBus: register handler + send).
- `send` order: trace → no-handler refuse → **sentinel gate** on any declared action
  (DENY/HOLD short-circuit) → budget (exhausted → degrade, not go dark) → route to
  handler → Response. Handler crash is caught, never takes the bus down.
- Slice-1 proves the path with a stub/echo handler; wiring A001/A002's real pipelines
  (their runtime/DBs) is the next SP-4 slice. 6 tests.
- Platform-internal dependency: `orchestrator` imports `security.sentinel.gate` (a
  platform service). Agents import neither — downward-only imports still hold.

### Tests run

`python -m pytest security/sentinel/tests orchestrator/event_bus/tests -q` →
**42 passed** (Python 3.14.7). Fleet scan → PASS.

### Self-critique

- Bus handlers are stubs; no real agent is wired yet (SP-4 next slice). The gate is
  consulted only when a message carries an `action` — task messages without a declared
  action are not gated (by design; they carry no boundary-crossing act).
- Architecture-law enforcement (downward-only imports as a *test*) still deferred; the
  orchestrator→security dependency is asserted safe by reasoning, not yet by a test.

### Where next

Real-agent bus adapters (thin wrappers over A001's IntelligenceService / A002's cli), then
cross-agent correlation (§4). Or the brain (namespaced memory). Operator to choose.

---

## Session 2026-09-07 (cont.) — real agent↔bus adapters (`bootstrap/`)

Operator chose "Real agent↔bus adapters". The bus now routes to the agents' **actual**
read-only code, not stubs.

### Files (`BUILD-NEW`)

- `bootstrap/__init__.py`, `bootstrap/adapters.py`, `bootstrap/wire.py`,
  `bootstrap/tests/test_adapters.py`
- `bootstrap/` is the **composition root** — the only layer allowed to import both the
  kernel and the fleet (ADR-0001: the kernel itself still imports no agent). `wire.build_bus()`
  loads manifests via the sentinel fleet loader, creates a `MessageBus`, and registers the
  adapters.
- Adapters are **duck-typed** over the bus `Message` (read `.payload` only) so the agents
  never import the kernel. Both are strictly **read-only**:
  - `a001_handler`: puts A001's dir on `sys.path` just-in-time (A001 uses bare imports), then
    `IntelligenceService().detectors()/.skills()/.chains()` — catalogue ops that work with
    no DB, no network, no keys.
  - `a002_handler`: `agents.A002_News_Intelligence.config` — `SOURCES` / `sources_by_kind` /
    `get_settings()` (static registry + settings; no network).

### Tests run (verify by execution)

- `python -m pytest security/sentinel/tests orchestrator/event_bus/tests bootstrap/tests -q`
  → **46 passed** (Python 3.14.7). Fleet scan → PASS.
- The bootstrap tests prove a real query round-trips through the bus (A001 detectors
  catalogue; A002 sources/settings) AND that the gate still **denies** a trade action to
  the real A001.

### Self-critique — fragile / assumed

- **Import-hygiene wart (named, not hidden):** A001 uses bare top-level imports, so its
  adapter prepends A001's dir to `sys.path`. It works because `security`/`orchestrator`
  are imported (from the repo root) before that insertion and cached, so A001's own
  `security/`, `config/` etc. do not shadow the platform's. This is fragile under a
  different import order; the durable fix is to package A001 (a `pyproject`/namespace so it
  imports as `agents.A001_....*` like A002). Deferred.
- Adapters expose only read-only catalogue/registry ops. Real investigative queries
  (which need A001's DB / A002's live sources) are a later slice.
- Cross-agent correlation (§4) — the actual payoff — is still ahead; the plumbing (bus +
  gate + real handlers) is now in place for it.

### Where next

Cross-agent correlation over the bus (fuse an A001 finding with an A002 finding under §4
rules), or the shared brain (namespaced memory) that correlation reads/writes.

---

## Session 2026-09-07 (cont.) — architecture-law test + the brain

Operator chose "the brain and architecture law test". Done smaller-first.

### Architecture-law test — `tests/test_architecture.py`  (`BUILD-NEW`)

- Mechanically enforces downward-only imports (AGENTS.md §0/§10, ADR-0001) over *absolute*
  imports: `security` must not import up (orchestrator/bootstrap) or into the fleet;
  `orchestrator` must not import `agents`/`bootstrap` (importing lower `security` is fine);
  agents must not import `orchestrator`/`bootstrap`/`brain`; `brain` must not import up or
  into the fleet.
- Handles the migrated-agent name collision honestly: agent checks forbid only names no
  agent defines internally (`orchestrator`, `bootstrap`, `brain`) — so a hit is a genuine
  violation, not A001's own bare `import security`/`config`. 4 tests, all pass.

### The brain — `brain/`  (`BUILD-NEW`)

- `brain/store.py::Brain` — namespaced memory on stdlib sqlite3 (no new dep). Writes are
  **versioned** (append, never overwrite); reads are **logged**; nothing silent (§7).
  Namespaces validated: bare tokens (`global`, `entities`, `chain`, `news`) or scoped
  `projects/<id>` / `private/<agent>`.
- `brain/access.py::AgentBrainView` — scopes read/write to the agent's manifest
  `memory.reads`/`memory.writes`, with `projects.*` wildcard matching. A001 may write
  `chain`, A002 may write `news`, both cite shared `entities` (the correlation fuel); an
  undeclared namespace raises `NamespaceDenied`.
- 5 tests: versioning, read-logging, namespace validation, write-scope, and the
  cross-agent `entities` read (A001 writes, A002 reads) with A002 denied A001's `chain`.

### Tests run

`python -m pytest security/sentinel/tests orchestrator/event_bus/tests bootstrap/tests
brain/tests tests/test_architecture.py -q` → **55 passed** (Python 3.14.7). Fleet scan → PASS.

### Self-critique

- Brain is sync sqlite3, single-process, in-file; fine for slice-1. No embeddings / RAG /
  knowledge-graph yet (brain/ subdirs still empty) — those are later.
- Nothing wires the brain into the bus/agents yet: `AgentBrainView` is ready, but the
  adapters do not read/write the brain during a task. That join is what cross-agent
  correlation (§4) will use next.

### Where next

Cross-agent correlation (§4): an orchestrator flow that has A001 and A002 write findings to
the brain (own namespace + shared `entities`), then fuses them — weakest-confidence, split
provenance, conflicts recorded. Or deeper real adapters. Operator to choose.

---

## Session 2026-09-07 (cont.) — deeper real adapters (DB-backed reads)

Operator chose "Deeper real adapters". Expanded `bootstrap/adapters.py` beyond
catalogue/registry to **real DB-backed read queries** over the migrated databases.

### Changes (`MINOR-FIX` adapters, `BUILD-NEW` tests)

- A001 adapter ops now: catalogue (`detectors/skills/chains`, no DB) **+ DB reads**
  `metrics`, `coverage(chain)`, `flows(chain)`, `labels(chain)`, `health` — served by
  `IntelligenceService(database_path=agents/A001_.../data/a001.db)`, which is read-only by
  construction (no ingestion/write path on the facade).
- A002 adapter op `stats` — `Storage(a002.db)` → `count_items()` + `count_entities()`
  (async, run via `asyncio.run`; `init()` is idempotent schema-ensure, no data mutation,
  exactly as A002's own doctor does).

### Verify by execution (real data — this is the proof migration + kernel work together)

`python -m pytest ... -q` → **58 passed**. Live demo through the bus:
- A001 `metrics` → real gauges from a001.db (`storage_available`, detector states, uptime).
- A001 `coverage ethereum` → real window: heights 25723714→25723795, 82 blocks (45 complete,
  37 incomplete, 5 selective).
- A002 `stats` → **447 items, 107 entities** (real migrated news data in a002.db).
- A001 `trade` action → **denied** by the gate ("no execution gate exists") — on the real agent.

### Self-critique

- Reads only. No investigative op that would need live RPC (A001) or a live price fetch
  (A002) is exposed — those cross into network and are deliberately out.
- The import-hygiene wart (A001 dir on `sys.path`) is unchanged; still the durable fix is
  packaging A001.
- Agents still don't read/write the **brain** during a task; that join + cross-agent
  correlation (§4) remain the next real milestone.

### Where next

Cross-agent correlation (§4), or the brain↔task join. Operator to choose.

---

## Session 2026-09-07 (cont.) — +67 blockchain data sources for A001 (registry + A001 config)

Operator dropped `F:\blockchain-data-sources-notes.md` (85 blockchain sources) and chose
"Dono (central + A001)". Catalogued into the registry with stable IDs and added a safe
A001 machine-config — **A001's tested `config/rpc/` Python untouched**.

### Files touched (tagged)

- `sources/apis.md` — `BUILD-NEW` rows: **56** APIs (S052–S066, S075–S114, S116).
- `sources/infra.md` — `BUILD-NEW` rows: **9** RPC/node providers (S067–S074, S115) +
  a documented "not catalogued" note (embedded-wallet & tax tooling — not data feeds).
- `sources/links.md` — `BUILD-NEW` rows: **2** trusted awesome-list discovery portals
  (S117 igorbarinov/awesome-bitcoin, S118 best-of-crypto).
- `sources/README.md` — `MINOR-FIX` master index (67 new rows), counts
  (42→**109** catalogued, highest ID **S118**), ledger note (fresh IDs from S119).
- `config/sources/a001.yaml` — `BUILD-NEW` A001 machine-config: sources grouped by role,
  each referencing its stable ID + key-NAME env var (never a secret), free-first priority
  tiers. Does not replace/modify `agents/A001_.../config/rpc/`.

### Dedup & scope decisions

- ~9 already catalogued, mapped to existing IDs (Etherscan S010, Blockchain.com S009,
  CoinGecko S004, CoinMarketCap S007, Binance S002, Glassnode S013, CryptoQuant S014,
  Dune S017, Kaiko S012). Etherscan-family (BscScan/PolygonScan/…) noted as one Etherscan
  V2 key. Pump.fun/Coinpath fronted via BitQuery (S090). Etherscan Gas Tracker = S010 sub.
- **Deliberately not catalogued:** embedded-wallet/AA infra (Privy/Dynamic/Pimlico/
  Coinbase WaaS) and crypto-tax tooling (CoinLedger/TaxBit) — not intelligence data feeds,
  and (wallets) outside A001's read-only, no-keys trust surface.

### Verify by execution

`python scratchpad/verify_sources.py` → a001.yaml parses; master index **118 rows, 0
duplicates**, highest S118; a001.yaml's 70 referenced IDs all exist; apis(82)/infra(12)/
links(6) rows all present in the master index (files ↔ index in sync).

### Self-critique — honesty

- All 67 new rows are `⬜` (known, limits unverified) with `TBV` rate limits — **not**
  web-verified this session. A real check (auth/rate/cost/ToS per source) moves them to
  `🔜`/`✅` and gets recorded here. Nothing is marked verified that was not.
- `config/sources/a001.yaml` key-env names are best-effort; uncertain ones are `TBV`. No
  real keys anywhere (they belong in `.env`).
- Registry ≠ connectors: cataloguing a source does not fetch from it. Connectors land in
  `integrations/` later (Phase 2), and only then does a source reach `✅ live`.

### Where next

Per-source verification pass (move ⬜→🔜), or connectors for the Tier-1 keyless free
sources (DeFiLlama, Blockscout, Mempool.space, DexScreener, GeckoTerminal, PublicNode).
Or back to the kernel: cross-agent correlation (§4). Operator to choose.

---

## Session 2026-09-07 (cont.) — A001 bug-hunt (systematic-debugging)

Operator asked to find/fix bugs in A001 and confirm it works. Followed
systematic-debugging: gather evidence first, root-cause before any fix.

### Evidence gathered (Phase 1)

- `python -m cli doctor` → **14/14 OK** (chain registry, sensors 13/13, storage schema v8,
  decision gate 5 detectors/4 may-alert, credentials 1 keyed provider from `.env.local`,
  trade execution disabled/read-only, smoke investigation 0 failures).
- `python -m pytest -q` → **1831 passed, 1 skipped**.
- `ruff check` (installed ruff 0.16.6; mypy skipped — no 3.14 wheel, was source-building)
  → 494 F/B findings, but triaged: 410 F401 unused-import + B905/B007/F541/B904 = lint-debt
  (not functional bugs). Sharp bug-class: 1 F821, 1 B023, 3 F811, 1 F402, 3 B018, 21 F841.

### Root-cause of the "scary" findings (investigated, not guessed)

- **F821 `ssl` undefined (`tools/adapters/rest.py:134`)** — NOT a bug. It's a *string*
  return annotation with `ssl` deliberately lazy-imported inside the method (documented:
  read-only paths must not die if the `_ssl` DLL is unavailable). No runtime NameError.
- **B023 loop-closure (`tools/web/parser.py:126`)** — NOT a bug. The lambda is handed to
  `re.sub`, invoked synchronously in the same iteration, so `level` is correct.
- **F811 `Verdict` (`pipeline/__init__.py`)** — a latent hazard (not a crash). budget.py and
  materiality.py both define `Verdict`; the package imported both, the second (materiality)
  shadowed the first. Tests expect `pipeline.Verdict` = materiality's, and get it — so
  behavior is correct, but a future import re-order could silently flip it.

### Fix (Phase 4) — one targeted change

- `pipeline/__init__.py` — `MINOR-FIX`: removed the dead/shadowed `Verdict` from the
  `from .budget import …` line (+ a note). `pipeline.Verdict` is now unambiguously
  materiality's; budget's stays reachable as `pipeline.budget.Verdict`.
- **Verified:** ruff F811 on the file → clean; `pipeline.Verdict is materiality.Verdict`
  == True and `budget.Verdict` distinct; **full suite still 1831 passed, 1 skipped** (no
  regression).

### Verdict

**A001 works.** No functional/crash bugs found — the alarming ruff hits were an intentional
pattern, a false positive, and a latent (now-closed) hazard. What remains is **lint-debt**
(410 unused imports incl. likely intentional `__init__` re-exports, plus F841/B905/B004/…)
— harmless to runtime; a mass `--fix` is deliberately NOT applied (risky on `__init__`
re-exports; needs review). Offered to the operator as optional cleanup.

---

## Session 2026-09-08 — SP-1 price wiring (whale USD), TDD

Roadmap SP-1 (of the 12-SP A001→trading decomposition). Brainstormed → bounded →
TDD build. **Key find:** the DeFiLlama price *connector* already existed
(`sensors/market/price_sensor.py`, keyless, 33 tests) but was **unwired** — no consumer
used it. So SP-1 = wire it, not build it.

### Changes (TDD, red→green each)

- `sensors/market/price_sensor.py` — `BUILD-NEW` methods `historical_native_price(chain, at)`
  + `historical_token_price(chain, contract, at)` (DeFiLlama `/prices/historical/{ts}`),
  per-timestamp cache, positive-timestamp guard. Tests: `sensors/tests/test_price_historical.py`
  (5).
- `skills/whale_detection/transfers.py` — `MINOR-FIX`: `WhaleTransferSkill.__init__(price=None)`
  + `_native_usd(chain, value_raw)` (native decimals map: BTC 8, SOL 9, EVM 18); `_entry`
  made an instance method that now emits real `usd_value` + `usd_basis` when a price
  provider is wired, honest `0.0`/`"unpriced"` when not. Tests: `skills/tests/test_whale_usd.py` (4).
- `skills/registry.py` — `MINOR-FIX`: whale entry now `WhaleTransferSkill(price=PriceFeedSensor())`;
  `bounded_by` updated (native USD priced; token USD pending decimals; labels thin).

### Verify by execution

- `python -m pytest -q` → **1840 passed, 1 skipped** (was 1831; +9). No regression.
- `cli skills` → whale line no longer says "no price feed"; now "native transfers priced
  in USD (DeFiLlama)".
- **Live smoke** (real DeFiLlama, keyless): ETH current **$2496.89**, historical 24h-ago
  **$2505.78** — current + historical both real, end-to-end.

### Honest boundary (unchanged from design)

- **Native USD is live**; **token USD** is plumbed but stays undetermined until token
  decimals arrive (SP-4) — no fabrication.
- Whale skill uses **current** price for `usd_value` (transfers carry `height`, not a
  timestamp, in this skill); the **historical** method is ready for timestamp-aware
  consumers (backtest/pipeline). smart_money P&L wiring is SP-1's remaining half (next).
- `MaterialityGate` keep/drop logic untouched (protects the core path); a USD-floor in the
  gate is a later small step.

### Where next

SP-1 part 2: wire price into `smart_money` for a real (native) P&L signal. Then SP-2
(balances) / SP-3 (labels) / SP-4 (decimals+decoding) per the roadmap.

### SP-1 part 2 — smart_money price wiring (2026-09-08, TDD) — SP-1 COMPLETE

- `skills/smart_money/tracker.py` — `MINOR-FIX`: `__init__(price=None)` + `_native_flow_usd(chain, transfers, address)` (values an address's native in/out flows in USD; honest: flow value, NOT realized P&L — needs cost-basis + token prices). Added `native_flow_usd` to the profile; `_bounds` is now price-aware. Tests: `skills/tests/test_smart_money_pnl.py` (3).
- `skills/registry.py` — smart_money now `SmartMoneySkill(price=PriceFeedSensor())`; bounded_by updated.
- `intelligence/engines/tests/test_composition.py` — `MINOR-FIX`: the "price feed" limitation assertion updated to the token-side limitation ("token USD" / "token prices"), since native USD is now priced (limitations are collected from registry `bounded_by`, per `composition.py:188`).
- Verify: **1843 passed, 1 skipped** (+3); `cli skills` — both whale and smart_money bounds now say "native ... priced in USD (DeFiLlama)"; sentinel scan → A001 PASS (conformance intact). SP-1 (price wiring) done. Next: SP-2 balances.

---

## Session 2026-09-13 — SP-2 balances (wallet_profile), TDD

Same shape as SP-1: the balance *sensor* already existed
(`sensors/evm/rpc_sensor.py` `balance()`/`token_balance()`, tested) — wallet_profile
just did not use it. So SP-2 = wire it.

### Changes (TDD)

- `skills/wallet_lookup/profile.py` — `MINOR-FIX`: `WalletProfileSkill.__init__(balances=None, **kwargs)`
  + `_balance_wei(chain, address)`; `run()` now emits `native_balance_wei` (live current
  balance when a provider is wired) + `balance_basis`. Honest: None/"unavailable" without a
  provider — a partial-window sum is not a balance. Tests: `skills/tests/test_wallet_balance.py` (3).
- `skills/wallet_lookup/balances.py` — `BUILD-NEW`: `SensorBalances` adapts `SensorRegistry`
  to `native_balance(chain, address)`; unsupported (non-EVM) chain → None (degrade, not raise).
- `skills/registry.py` — wallet_profile now `WalletProfileSkill(balances=SensorBalances())`;
  bounded_by updated.
- `intelligence/engines/tests/test_composition.py` — `MINOR-FIX`: "balance sensor" limitation
  assertion → token/historical (native balance is now live).

### Regression fixed mid-build (systematic-debugging)

My first `__init__(self, balances=None)` dropped the base Skill's `absence_threshold` kwarg
→ 12 window/floor tests failed with `unexpected keyword 'absence_threshold'`. Root cause:
base `Skill.__init__` takes config kwargs. Fix: forward `**kwargs` to `super().__init__` in
all three wired skills (wallet_profile, whale, smart_money). Backward-compatible again.

### Verify by execution

- `python -m pytest -q` → **1846 passed, 1 skipped** (+3). No regression.
- `cli skills` → wallet_profile no longer "no balance sensor"; now "native balance read live
  (RPC eth_getBalance)".
- **Live smoke:** `SensorBalances().native_balance("ethereum", <vitalik>)` → **6.71 ETH** (real,
  via configured RPC provider). sentinel scan → A001 PASS.

### Honest boundary

Native **current** balance is live. **Token balances** (balanceOf over an address's
touched tokens) and **historical** (block-time / archive) balance are follow-ups. Non-EVM
chains have no balance sensor yet → None.

### Where next

SP-3 (labels) or SP-4 (token decimals — unblocks token USD + token balances). Then SP-5
(skills full) etc.

---

<!-- ============================================================ -->
<!-- MERGED FROM CIE-OS: F:\CIE-OS\BUILD_LOG.md on 2026-09-06 -->
<!-- 026's original content is ABOVE. CIE-OS original also preserved at integrations\CIE-OS\ -->
<!-- ============================================================ -->

# BUILD_LOG.md â€” CIE-OS A001 Blockchain Intelligence Agent

> Append-only history. Never overwritten. Current snapshot lives in
> `PROJECT_STATE.md`.

---

## Session 2026-08-11

### Goal for this session

1. Establish the Section 4 continuity system, which did not exist.
2. Run the mandatory Section 3 codebase audit and produce a Reuse Map backed by
   executed commands rather than assumption.
3. Migrate `F:\Agents\.env.local` into the CIE-OS tree.

### Audit findings (delta from last session)

No previous session recorded â€” `PROJECT_STATE.md` and `BUILD_LOG.md` were both
absent. This is session zero **for the continuity system only**; the codebase
itself is substantial and largely working (692 Python files, ~128,614 LOC).

Findings established by execution:

- `python -m pytest -q` at the agent root: **831 passed, 0 failed**, 45.28s.
  Two `ResourceWarning`s from `aiosqlite` in `memory/storage/tests/test_storage.py`
  (connections deleted before close). Not failures; not fixed this session.
- `python -m cli doctor`: 13/13 checks `ok`, exit 0.
- `python -m cli metrics`: ethereum has 45 blocks and 14,457 transactions
  stored, 0 withdrawn by reorg.
- `python -m cli providers`: 21 endpoints configured, 8 usable, 13 dormant.
  **0 keyed providers active.**

Priority Stack position: **Tier 0 is `DONE` for ethereum** (verified, not
assumed). **Tier 1 is `PARTIAL`** â€” the code exists and its unit tests pass,
but it has never run against a data window wide enough to emit anything.
`a001_coverage_supports_absence{chain="ethereum"} 0` and
`a001_detectors_alerting 0` are the system correctly declining to speak, not a
defect.

Two Section 6 invariant problems found and **not** silently absorbed:

1. **`no_trade_execution=True` does not exist in the codebase.**
   `grep -rni "trade" --include=*.py` returns only incidental matches â€” a
   durability comment in `database/connection.py:64`, prose in
   `intelligence/analysis/`, a BIP-39 wordlist in `tools/blockchain/wallet.py`,
   and an intent-router keyword list. The actual behaviour is correct (the CLI
   help states A001 holds no keys, signs nothing, and never submits a
   transaction; there is no signing or exchange-write path), but the hardcoded
   flag the invariant names is unimplemented. The guarantee is implicit rather
   than enforced. Recorded as VIOLATED-AS-SPECIFIED.
2. **Import direction is `UNVERIFIED`.** No mechanical enforcement of the
   downward-only rule was found. Not claimed as holding.

One Section 14 concern: `except Exception: pass` at
`memory/base/conversation.py:1523` and `:1538`. Off the A001 data path, but
unclassified suppression. Not fixed this session.

### Files touched

| File | Tag | Note |
|---|---|---|
| `agents/A001_Blockchain_Intelligence/.env.local` | **BUILD-NEW** | Migration target. Did not exist |
| `PROJECT_STATE.md` | **BUILD-NEW** | Section 4 continuity |
| `BUILD_LOG.md` | **BUILD-NEW** | Section 4 continuity |

**No source code was modified.** 831 tests passed before the session's changes
and nothing on a code path was altered, so the suite's meaning is unchanged.

### The `.env.local` migration

Source `F:\Agents\.env.local` (445 bytes) contained:

- `A001_PYTHON=F:\CIE-OS (crypto intelligence engine-opreting system\.venv\Scripts\python.exe`
- three commented, empty provider keys (`ALCHEMY_API_KEY`, `ETHERSCAN_API_KEY`,
  `INFURA_API_KEY`)

**No live credentials were present**, so this migration did not handle any
secret and the Section 18 escalation trigger did not fire.

Three decisions, with reasons:

1. **Target = agent root, not repo root.** `config/dotenv.py` searches
   `.env.local` then `.env` across four directories, nearest first, and returns
   on the **first file found**. The repo root already holds an empty `F:\CIE-OS\.env`,
   which was being found and yielding zero variables â€” the exact silent failure
   `config/dotenv.py`'s own module docstring was written to prevent. Placing the
   file at the agent root shadows it. It also keeps the file agent-scoped, so
   A002 does not inherit A001's configuration (Section 0: no shared state).

2. **`A001_PYTHON` corrected â€” MINOR-FIX.** The migrated path pointed at
   `F:\CIE-OS (crypto intelligence engine-opreting system\...`, which **does not
   exist on this machine** (`ls` confirms). Migrating it verbatim would have
   carried a dead path forward. `a001.bat` checks `if exist` before using it, so
   a dead value falls through to the upward `.venv` search and then to system
   Python â€” which lacks `pydantic-settings` and `aiosqlite`, and makes a working
   agent look broken. Corrected to `F:\CIE-OS\.venv\Scripts\python.exe`,
   verified present.

3. **File written ASCII-only, no BOM â€” deliberate.** It is parsed by two
   fragile readers. `config/dotenv.py:137` skips any name that is not
   alphanumeric-plus-underscore, so a UTF-8 BOM would turn `A001_PYTHON` into
   `\ufeffA001_PYTHON` and **silently drop the first variable**. `scripts/a001.bat`
   reads the same file with `for /f delims==` under the console codepage.
   Verified: first bytes are `# C I E - O S` (no BOM) and
   `grep '[^ -~]'` finds nothing.

The commented key list was expanded from 3 names to the 9 the provider catalog
actually reports, so the file matches what `python -m cli providers` tells the
operator to set. All remain commented and empty â€” no behaviour changed, no
false activation.

### Tests run / passed / failed

| Command | Result |
|---|---|
| `python -m pytest -q --timeout=300` | **error** â€” `unrecognized arguments: --timeout=300`; `pytest-timeout` is not installed. Re-run without it |
| `python -m pytest -q` | **831 passed**, 0 failed, 2 warnings, 45.28s |
| `python -m cli doctor` | 13/13 `ok`, exit 0 |
| `python -m cli metrics --db data/a001.db` | ethereum 45 blocks / 14,457 tx |
| `python -m cli providers` | 21 endpoints, 8 usable, 13 dormant |

Post-migration verification:

| Check | Result |
|---|---|
| `dotenv.parse()` on the new file | `{'A001_PYTHON': 'F:\\CIE-OS\\.venv\\Scripts\\python.exe'}` â€” exactly one variable |
| BOM / non-ASCII scan | Clean |
| `cli doctor` credentials line | `ok â€” 0 keyed provider(s) active; 1 variable(s) from F:\CIE-OS\agents\A001_Blockchain_Intelligence\.env.local` |
| `cli providers` env line | `1 variable(s) from F:\CIE-OS\agents\A001_Blockchain_Intelligence\.env.local` |
| `a001.bat` resolution block, replicated in a scratch `.bat` | `RESOLVED: F:\CIE-OS\.venv\Scripts\python.exe` |

Before the migration both commands reported `0 variable(s) from F:\CIE-OS\.env`.
The batch block was replicated rather than running `scripts/a001.bat` directly,
because that script performs a live 25-block ingest and ends in `pause`.

### Decisions made and why

- **Everything got `REUSE`.** Nothing was replaced. Section 3.2 requires failing
  tests, an invariant violation risking correctness, or a structural block â€” and
  the suite is fully green. The two invariant problems found are *missing
  enforcement*, which is a gap to close, not grounds to replace working code.
- **The nine empty top-level directories were left alone.** They contradict
  Section 8's vertical-slice discipline, but they are inert and removing them is
  a preference, not a justification. Logged below instead.
- **`no_trade_execution` was not added this session.** Section 18 requires
  stopping and asking before touching a trade-execution boundary. Reported to
  the operator rather than implemented unilaterally.

### Proposed improvements (not acted on)

- `PROPOSED-IMPROVEMENT`: add `no_trade_execution=True` as a real constant in
  `config/constants.py`, asserted at agent startup and surfaced by
  `cli doctor`, turning the read-only guarantee from implicit into enforced.
- `PROPOSED-IMPROVEMENT`: add mechanical enforcement of the downward-only
  import rule (e.g. `import-linter`), so that invariant can move from
  `UNVERIFIED` to `HOLDS`.
- `PROPOSED-IMPROVEMENT`: classify or narrow the two `except Exception: pass`
  sites in `memory/base/conversation.py`.
- `PROPOSED-IMPROVEMENT`: close the two `aiosqlite` connections in
  `memory/storage/tests/test_storage.py` with `async with` to clear the
  `ResourceWarning`s.
- `PROPOSED-IMPROVEMENT`: add `pytest-timeout` to the dev requirements so a
  hung test cannot stall a suite run.
- `PROPOSED-IMPROVEMENT`: delete the nine empty top-level directories, or add a
  one-line README to each stating the owning module, so an audit is not
  misled by them.
- `PROPOSED-IMPROVEMENT`: remove the now-redundant empty `F:\CIE-OS\.env`, which
  exists only to be shadowed.

### Self-critique â€” what is fragile, assumed, untested

- **Fragile:** the migrated file's usefulness depends on `F:\CIE-OS\.venv`
  staying put. If the venv moves, `A001_PYTHON` is dead again and the failure is
  a silent fallback to system Python, not an error.
- **Fragile:** `config/dotenv.py` returns on the **first** file found, so
  creating a `.env` in the agent directory later would shadow this `.env.local`
  and quietly drop `A001_PYTHON`.
- **Assumed:** that `memory/`, `planning/` and `tools/` are healthy. Their tests
  pass, but they were not read â€” 74,702 LOC across 330 files was assessed by
  test result and structure only. Their invariant column is `UNVERIFIED` and
  should stay that way until someone reads them.
- **Assumed:** that `Tier 0 = DONE` generalises beyond ethereum. It does not.
  Only ethereum has ingested data; the other eight chains are registry entries
  with readable sensors and nothing more.
- **Untested this session:** ingestion against a live chain, the REST interface,
  the visualize/dashboard path, backup/restore, and every Tier 1 intelligence
  module against real data rather than fixtures.
- **Not verified:** whether `F:\A001_Blockchain_Intelligence\` at the drive root
  is a stale duplicate of the agent. It was noticed and not investigated.

### Open questions for the operator

1. Delete the source `F:\Agents\.env.local` now that its contents are migrated
   and verified? It was left in place â€” the contents are copied and the one real
   value was corrected, so nothing is lost either way.
2. Add `no_trade_execution=True` as a real enforced constant? Section 18 says a
   trade-execution boundary is an escalation, so this is the operator's call.
3. Is `F:\A001_Blockchain_Intelligence\` (drive root) a stale duplicate that
   should be removed, or a deliberate second checkout?
4. Should provider keys be obtained? 13 of 21 endpoints are dormant. Not
   required for correctness, but it bounds throughput and historical depth.

### Next session should start at

**Tier 1, the first real vertical slice.** Widen the ethereum coverage window
(`python -m cli ingest --chain ethereum --blocks N --tokens`) until
`a001_coverage_supports_absence{chain="ethereum"}` reads 1 and at least one
detector is licensed to alert, then trace a single intelligence output from
terminal alert back to raw ingestion with its provenance intact â€” the Section 19
end-to-end scenario, on one chain.

Do **not** start Tier 2 (additional chains) before that passes.

> **Correction, appended 2026-08-11 (session 2):** the clause "and at least one
> detector is licensed to alert" was wrong. Alerting is gated on `VALIDATED`
> maturity, which requires a measured error rate from `evaluation/` against a
> labelled window â€” not on data volume. No amount of ingestion moves it. See
> session 2 below.

---

## Session 2026-08-11 (second session)

### Goal for this session

Operator chose: close the two Section 6 invariant gaps first, then attempt the
Tier 1 vertical slice. Also approved adding the `no_trade_execution` constant
(Section 18 escalation) and deleting the migrated source env file.

### Audit findings (delta from session 1)

**Correction to session 1.** Session 1 recorded the read-only guarantee as
"implicit, not enforced". That was too strong, and reading
`tests/test_security.py` disproved it: `test_no_signing_primitive_exists_in_the_source`,
`test_every_rest_route_is_read_only` and `test_the_service_exposes_no_write_operation`
already enforce it by scanning the source and the public surface. What was
genuinely missing was only the *named constant* Section 6 specifies. Step 1
shrank accordingly.

**Correction to session 1.** Session 1 said alerting was blocked by a narrow
coverage window. Wrong. `decision/maturity.py` gates alerting on `VALIDATED`
maturity via a measured error rate; coverage is a separate gate governing
*negative* claims. The two are independent and were conflated.

**Import direction, previously `UNVERIFIED`, is now measured:** exactly **2**
upward imports across the 11 ranked layers, plus **1** resulting cycle. Far
better than feared for a 128k-LOC codebase.

### ACTIVE BLOCKER discovered â€” log completeness is not recorded

Found while running the Step 3a backfill. A 25-block ingest with `--tokens`
reported `tokens: 0 transfer(s)` â€” impossible on ethereum mainnet, where the
same run stored 8,623 transactions.

Root cause, verified by direct call rather than inference:

```
sensor.logs(from_height=25723761, to_height=25723761)
  -> determined: False, reason: "3 endpoint(s) tried, none answered"
```

The open endpoints refuse `eth_getLogs`. The poller's handling is correct and
deliberate â€” it counts `logs_undetermined` and keeps the block. But the
shortfall never reached the stored row (`complete` is set from the block's own
quality, `database/writer.py:177`), `supports_absence` never consults
completeness (`skills/base.py:85`), and nothing was printed.

This **blocks Step 3**: backfilling 3,600 blocks this way would flip
`supports_absence` to 1 and license negative claims over a window whose
transfers were never fetched. The backfill was therefore **not run** â€” at the
measured 7.6 s/block it would have cost ~7.5 hours to produce a poisoned window.

### Files touched

| File | Tag | Note |
|---|---|---|
| `config/constants.py` | **MINOR-FIX** | Added `NO_TRADE_EXECUTION` + `__all__` entry |
| `cli/main.py` | **MINOR-FIX** | Added `trade execution` doctor check; added `logs` line + shortfall warning to `ingest` |
| `tests/test_security.py` | **MINOR-FIX** | Added `test_trade_execution_is_disabled_and_cannot_be_switched_off` |
| `tests/test_architecture.py` | **BUILD-NEW** | Layer direction + cycle ratchet, 7 tests |
| `F:\Agents\.env.local` | **deleted** | Migration source, approved by operator |
| `PROJECT_STATE.md` | overwritten | |
| `BUILD_LOG.md` | appended | |

### Tests run / passed / failed

| Command | Result |
|---|---|
| `python -m pytest -q tests/test_security.py` | 17 passed |
| `python -m pytest -q tests/test_architecture.py` | **1 failed, 5 passed** â€” the cycle test found `intelligence <-> skills` |
| `python -m pytest -q tests/test_architecture.py` (after ratchet) | 7 passed |
| `python -m pytest -q` (full) | **839 passed, 0 failed**, 42.51s â€” up from 831 |
| `python -m cli doctor` | **14/14 ok**, exit 0; new line `trade execution ok â€” disabled; 6 route(s) read-only` |
| `python -m cli ingest --blocks 3 --tokens` | Now prints `logs: 0 captured, 3 undetermined, 0 dropped` + WARNING |

The architecture cycle test failing on first run is recorded deliberately: it
was written before the violation was known to exist, and it found one.

### Decisions made and why

- **`NO_TRADE_EXECUTION` is not configurable and not read from the
  environment.** A boundary a deployment can switch off is a default, not a
  boundary â€” the same reasoning `decision.maturity` applies to
  `ALERT_MATURITY`. The doctor check pairs the constant with a live surface
  scan, because a flag reporting "ok" beside an exposed write route would be
  exactly the reassuring lie the check exists to prevent.
- **Enforced 2 of the 3 documented layer rules.** `layered-architecture.md` Â§5
  also says "no skipped layers"; that is stricter than the Section 6 invariant,
  the codebase has never met it, and asserting it would produce a test that
  fails on arrival and gets deleted. Only downward-direction and no-cycles are
  asserted. The omission is documented in the test module itself.
- **The 2 upward imports and 1 cycle were allowlisted, not fixed.** Both fixes
  mean relocating a shared name to a lower layer, which changes a package's
  public surface â€” scoped work, not a side effect of adding a test. The
  allowlist is a two-way ratchet: a new violation fails, and so does an entry
  that has been fixed but left behind.
- **The `ingest` visibility fix was made; the deeper completeness fix was
  not.** Printing the shortfall is unambiguously right and touches nothing.
  Making `complete` reflect log completeness, and `supports_absence` require
  it, changes stored-data semantics and the meaning of an existing column â€”
  that needs the operator.
- **The backfill was not run.** Building a 7.5-hour window on a known-poisoned
  path would have been the expensive way to produce a wrong answer.
- **The 28 tainted blocks were left in place.** Deleting stored observations is
  irreversible; the operator decides.

### Proposed improvements (not acted on)

- `PROPOSED-IMPROVEMENT`: record log completeness on the block row â€” either a
  `logs_complete` column or by folding the log shortfall into `complete` â€” and
  make `Coverage.supports_absence` require it. This is the blocker's real fix.
- `PROPOSED-IMPROVEMENT`: have `cli ingest` exit `EXIT_DEGRADED` when logs are
  undetermined, as it already does for rejections. Not done unilaterally: it
  changes an exit-code contract the scheduled task reads.
- `PROPOSED-IMPROVEMENT`: relocate `DEFAULT_PERCENTILE` and `Stance` downward to
  clear the allowlist and break the cycle.
- Carried forward, unchanged: `pytest-timeout` missing; two
  `except Exception: pass` sites in `memory/base/conversation.py`; two
  `aiosqlite` `ResourceWarning`s; nine empty top-level directories; the
  redundant empty `F:\CIE-OS\.env`.

### Self-critique â€” what is fragile, assumed, untested

- **Fragile:** the architecture test ranks only the 11 packages the doc names.
  Twelve others are explicitly `UNRANKED` and therefore unchecked â€” including
  `tools/`, `planning/` and `blockchain/`. Coverage of the invariant is real
  but partial, and the module says so.
- **Fragile:** the cycle check is package-level. A cycle *within* one package
  passes it.
- **Assumed:** that `eth_getLogs` failure is provider-side and not a bug in
  A001's log request. Evidence points at the provider â€” the identical code path
  captured 26,987 transfers on 2026-08-10 â€” but no keyed endpoint was tried, so
  this is `PROBABLE`, not `VERIFIED`.
- **Untested:** whether the 45 older blocks are themselves fully log-complete,
  or merely got more logs than the newer ones. They were not audited per-block
  against an independent source.
- **Untested this session:** the REST interface, `visualize`, backup/restore,
  and every Tier 1 module against real data. Unchanged from session 1.
- **Not verified:** `F:\A001_Blockchain_Intelligence\` at the drive root. Noticed
  in session 1, still not investigated.

### Open questions for the operator

1. **The blocker fix.** Add a `logs_complete` column, or fold the log shortfall
   into the existing `complete` flag? The second is less schema churn but
   overloads a column whose current meaning is "the block record was complete".
2. **The 28 tainted blocks** (25723761â€“25723788) â€” delete and rewind the
   checkpoint to 25723760, or keep and let the completeness fix reclassify them?
3. **Provider keys.** This has stopped being only a throughput question: a keyed
   endpoint that serves `eth_getLogs` is the difference between a usable Tier 1
   window and none. 7.5 hours for 3,600 blocks on open endpoints is also
   impractical on its own.
4. Still open from session 1: is `F:\A001_Blockchain_Intelligence\` a stale
   duplicate?

### Next session should start at

**The blocker, not the slice.** Decide question 1, implement it with a
regression test that a log-incomplete block cannot license a negative claim,
then re-attempt the Tier 1 slice. The slice's success criterion remains
`supports_absence 1` plus one traced end-to-end output â€” **not** an alert, which
is gated on evidence that does not exist yet.

---

## Session 2026-08-11 (third session)

### Goal for this session

Fix the blocker recorded above. The operator delegated open question 1 (new
column vs. reuse the existing flag) rather than answering it, so the choice is
made and justified below.

### Decision on the blocker's shape

**Reuse `blocks.complete`. No schema migration.**

Reading `normalization/quality.py` settled it. That module already describes the
exact failure, in its own docstring, as the reason it exists:

> "a thin record reaching a detector unlabelled is read as complete, and 'no
> large transfers in this block' is then asserted from a record that never
> contained transfers at all."

And `Severity.INCOMPLETE` is already defined as *"Usable, but narrower than it
looks. A consumer must not infer absence."* That is precisely the claim a
log-refused block needs to carry. A `logs_complete` column would have added a
second, parallel vocabulary for a distinction the codebase had already drawn â€”
and left `complete` still lying.

The bug was never a missing concept. It was that the shortfall had no route from
the poller, which knew, to the row, which reported.

### Files touched

| File | Tag | Change |
|---|---|---|
| `sensors/envelope.py` | **MINOR-FIX** | New `CaptureGap` enum; `RawRecord.capture_gaps` |
| `sensors/__init__.py` | **MINOR-FIX** | Export `CaptureGap` |
| `ingestion/poller.py` | **REFACTOR** | `_queue_logs` â†’ `_read_logs`; logs read before the block is queued, queued after it |
| `normalization/quality.py` | **MINOR-FIX** | `assess_block(..., capture_gaps=)` + `logs_captured` finding |
| `normalization/normalizer.py` | **MINOR-FIX** | Pass `record.capture_gaps` through |
| `database/analytics.py` | **MINOR-FIX** | `HeightWindow.complete_blocks/.incomplete_blocks/.all_complete`; window query counts complete rows |
| `skills/base.py` | **MINOR-FIX** | `supports_absence` requires completeness; `limitation` explains |
| `ingestion/backfill.py` | **REFACTOR** | Gained `include_logs` and log counters; had **no log handling at all** |
| `cli/main.py` | **MINOR-FIX** | Backfill branch passes `include_logs`; log reporting shared by both capture paths |
| `ingestion/tests/test_ingestion.py` | **MINOR-FIX** | `FakeChain.logs()` + `serves_logs`; 7 new tests |
| `normalization/tests/test_normalization.py` | **MINOR-FIX** | 2 new tests |
| `skills/tests/test_skills.py` | **MINOR-FIX** | 1 new test |
| `data/a001.db` | **data correction** | 28 rows `complete=1` â†’ `0` |

### The second half of the blocker, found by the self-critique

The first pass fixed only the poller. Writing the self-critique surfaced the
obvious question â€” *what about the other capture path?* â€” and checking it found
the same defect, worse:

`ingestion/backfill.py` had **no log handling whatsoever**. No `include_logs`
parameter, not one mention of logs in the file. `cmd_ingest` accepted `--tokens`
in backfill mode, configured a token repository, printed `tokens: 0 transfer(s)`
â€” and never asked for a log anywhere. Every block a backfill captured was stored
looking whole.

This was the more dangerous of the two, because a historical range is precisely
what a deep coverage window gets built from. Fixed by mirroring the poller:
`_read_logs`, read-before-queue, gap on failure, counters on `BackfillProgress`.

Two smaller corrections came with it, both in the backfill branch of
`cmd_ingest`: `job.run()` used the default batch of 50 regardless of `--blocks`,
so `--backfill --blocks 500` silently fetched 50; and `writer.drain` was sized
for blocks alone, which is half of what a run now produces.

### The ordering change in the poller

The one subtle piece. Logs must be **queued after** the block (token transfers
reference their block by foreign key), but the outcome must be known **before**
the block is queued (so it can be stamped on it). Those are not in conflict â€”
read and queue are separate steps â€” but the original code fused them.

One edge case had to be handled explicitly: logs fetched successfully but no
room left in the queue for them. Queueing the block anyway would store it
claiming completeness while discarding logs already in hand. The poller now
checks for room for **both** records before committing, and marks the gap if it
cannot have both. That failure is recoverable; the silent one was not.

### Tests run / passed / failed

| Command | Result |
|---|---|
| `python -m pytest -q` (after the source change, before new tests) | 839 passed â€” **nothing broke, and nothing covered the new behaviour** |
| `python -m cli ingest --blocks 2 --tokens` (live) | `logs: 0 captured, 2 undetermined`; blocks 25723789/90 stored **`complete=0`** where the same path produced `complete=1` before |
| `Coverage` over the live window | `supports_absence: False`, limitation names the incomplete count |
| `python -m pytest -q ingestion/ normalization/ skills/ tests` | 118 passed |
| `python -m cli ingest --backfill --start 25723714 --blocks 2 --tokens` (live) | `logs: 0 captured, 2 undetermined`; both blocks stored **`complete=0`** |
| `python -m pytest -q` (full, final) | **849 passed, 0 failed** |
| `python -m cli doctor` | 14/14 ok, exit 0 |

The 839-pass run after the source change is recorded deliberately: a green suite
that proves nothing is the reason Section 14 requires the regression test, not
the fix.

### The data correction

28 blocks (25723761â€“25723788) were stored `complete=1` with zero transfers by
the pre-fix code. The fix does not reach existing rows, so the window would have
kept counting them as whole.

Corrected with a scoped `UPDATE`: ethereum, canonical, `complete = 1`, zero
token transfers, and inside the range where log refusal was directly verified.
The 45 blocks holding real transfers were untouched. A verified snapshot was
taken first via the existing `cli backup`:
`data/a001-ethereum-20260811T102050Z.db`.

This is a correction, not a deletion, and it fails safe: if the judgement were
wrong, the effect is a window that refuses to license an absence it could have
supported. The opposite error is the one that produces confident falsehoods.

### Decisions made and why

- **Reused the existing flag** rather than adding a column â€” see above.
- **`capture_gaps` excluded from `record_id`.** Two captures of one block are
  the same observation whether or not one also obtained that block's logs.
  Folding the gap into the identity would break the dedup the record exists to
  provide. Asserted by a test.
- **`assess_block` takes the gaps as a parameter** rather than reading them off
  a new `CanonicalBlock` field. Everything else it checks is derivable from the
  block; log capture is not, and is not a property of the block at all. The
  function stays pure, which its own design goals require.
- **The correction was applied rather than escalated.** Section 18 reserves
  escalation for weak-justification replacements, architecture-level source
  conflicts, and trade/secrets boundaries. This was none of those, the evidence
  was direct, a backup existed, and the error direction is conservative.

### Proposed improvements (not acted on)

- `PROPOSED-IMPROVEMENT`: `cli ingest` should exit `EXIT_DEGRADED` when logs are
  undetermined, as it already does for rejections. Still not done: it changes an
  exit-code contract the scheduled task reads.
- `PROPOSED-IMPROVEMENT`: a `cli` repair path for retro-correcting completeness,
  so the next occurrence does not need a hand-written `UPDATE`.
- `PROPOSED-IMPROVEMENT`: relocate `DEFAULT_PERCENTILE` and `Stance` downward to
  clear the architecture allowlist and break the `intelligence <-> skills` cycle.
- Carried forward: `pytest-timeout` missing; two `except Exception: pass` sites
  in `memory/base/conversation.py`; two `aiosqlite` `ResourceWarning`s; nine
  empty top-level directories; the redundant empty `F:\CIE-OS\.env`.

### Self-critique â€” what is fragile, assumed, untested

- **Assumed, and this is the weakest link:** that all 28 corrected blocks were
  log-refused rather than genuinely transfer-free. The evidence is strong â€”
  ethereum blocks with 95â€“711 transactions each, ingested with `--tokens`, in a
  range where `sensor.logs()` was directly observed returning `determined:
  False` â€” but it is inference over a range, not a per-block observation. Rated
  `PROBABLE`, not `VERIFIED`. The error direction is conservative.
- **Both capture paths are now covered**, but only because the self-critique
  asked where else the bug could live. The first pass fixed the poller and
  declared the blocker resolved; it was resolved on one of two paths, and the
  unfixed one was the more important. Worth remembering as a process note: the
  fix felt finished before it was.
- **Untested:** the queue-full branch that drops fetched logs and marks the gap.
  It is guarded by a capacity check and marked `pragma: no cover`, so it is
  reasoned-about, not exercised.
- **Untested:** whether the 45 "complete" blocks are genuinely log-complete.
  They hold 26,987 transfers, which is strong evidence they were served â€” but no
  per-block reconciliation against an independent source was done.
- **Unchanged from earlier sessions:** REST interface, `visualize`,
  backup/restore round-trip, and every Tier 1 module against real data remain
  untested. `memory/`, `planning/`, `tools/` remain unread.

### Open questions for the operator

1. **A provider key is now the critical path.** Not a throughput question any
   more: without an endpoint that serves `eth_getLogs`, no window can ever
   support a negative claim, so Tier 1 cannot be validated at all. Which
   provider?
2. The 45 blocks captured on 2026-08-10 are still marked complete on the
   strength of holding 26,987 transfers. Should they be reconciled against an
   independent source before a window is built on them?
3. Still open: is `F:\A001_Blockchain_Intelligence\` (drive root) a stale
   duplicate?

### Late additions â€” the Tier 1 slice actually ran, and a claim was wrong

Two things were established after the blocker fix was written up.

**1. The Tier 1 vertical slice works end to end, today.** The absence gate needs
logs; *positive* claims do not â€” the whale and wallet skills read native value
transfers from the `transactions` table. Run against a real stored address:

```
cli investigate --db data/a001.db --address 0x5fa36dfe10ce3ee46479790076afe328bef7e2e2
  Signal 40.0/100   Confidence 0.60 (moderate)
  [affirmed]     likely: whale-scale transfer activity observed
                 retracted by: the transfer resolving to an internal rebalance ...
                 caveat: alerting requires validated maturity; never backtested
  [undetermined] cannot be determined: whether a dormant wallet reactivated
                 caveat: 32 of 77 stored blocks are incomplete ...
```

The Section 9 provenance chain was then closed by hand, all the way down:
conclusion â†’ evidence artifact â†’ `tx_hash 0xc8093c1e...` â†’ stored transaction
(668.56 ETH) â†’ block 25723775 â†’ `parent_hash` linkage â†’ `source_provider
publicnode` â†’ `source_record_id block-068f054f...` â†’ `observed_at`. That is the
Section 19 end-to-end scenario, minus the alert â€” which is correctly withheld.

Worth noting: **this session's own fix appears in that output**, and on the right
conclusion. The incomplete-window caveat attached to the *undetermined* dormancy
finding â€” a negative claim â€” and not to the affirmed whale finding.

Also verified: `cli visualize` renders a dashboard, and `cli serve` answers on
`/coverage`, `/investigate`, `/detectors`, `/skills`, `/health`, `/metrics`, with
the new completeness fields exposed over the API.

**2. "A provider key is the critical path" was wrong.** It was concluded from
ethereum alone. Base's open endpoints *do* serve `eth_getLogs`:

```
cli ingest --db data/base.db --chain base --blocks 10 --tokens
  logs   : 10 captured, 0 undetermined, 0 dropped
  tokens : 740 transfer(s), 133 NFT transfer(s)
  window : 15 blocks, 15 complete, contiguous True, all_complete True
```

The base window's only limitation is now depth â€” "only 15 blocks stored, 3600
needed" â€” which is the failure mode that ingestion alone fixes. Measured:
**base ~3.2 s/block** against **ethereum ~7.6 s/block**, so a 3,600-block base
window is ~3.2 hours, resumable, no key required.

A generalisation from one chain, in a codebase whose Section 10 exists
specifically to forbid that. Recorded rather than quietly edited.

### Next session should start at

**Build the 3,600-block base window.** Nothing blocks it:

```
python -m cli ingest --db data/base.db --chain base --blocks 500 --tokens
```

Repeated, or scheduled via `scripts/install-task.ps1`; the checkpoint makes it
resumable. Confirm `supports_absence` reads 1 *and* `all_complete` stays true,
then re-run the investigate â†’ provenance trace on base with a licensed negative
claim included. That closes the Tier 1 gate.

Detector promotion to `VALIDATED` remains out of scope â€” it needs a labelled
window and `evaluation/backtest.py`, which is its own project.

---

## Session 2026-08-11 (fourth session)

### Goal

Continue building. Verify the Section 11 multi-agent claim left `UNVERIFIED`,
then build the anomaly engine â€” the one Tier 1 module Section 19 requires that
did not exist.

### Section 11 â€” verified, and it holds

Checked rather than assumed:

- `intelligence/engines/composition.py:194-203` records conflicting fields
  instead of overwriting them, with the reason stated in the code: *"Overwriting
  would hide a genuine disagreement behind a plausible value."* Covered by
  `test_conflicts_are_recorded_not_resolved`.
- `_weakest(coverages)` takes the weakest coverage, not the mean.
- `FinalScoreEngine` weights score *values* but sets
  `confidence = min(...)` and preserves the component breakdown. Section 11's
  prohibition is on averaging child conclusions; a numeric aggregate that keeps
  its components visible and takes worst-case confidence is not that.
- `EvidenceValidator` recomputes the content hash for chain-of-custody and
  enforces the tier ceiling.

Status moves from `UNVERIFIED` to `HOLDS`. No gap found.

### A serious bug found while building â€” `consume()` dropped records silently

Caught by watching the base window build, not by a test.

`cli ingest --blocks 100 --tokens` reported `logs: 100 captured` but
`stored: 32 block(s)`, and the window went non-contiguous. Cause:
`RecordWriter.consume()` drained **one** batch of `DEFAULT_BATCH = 64` records
and returned. A 100-block run with tokens queues 200 records, 64 of them were
written â€” 32 blocks â€” and the remaining 136 died with the process.

The checkpoint had already advanced to height 100, because the poller commits
the position when a record is *queued*, not when it is written. Heights 33-100
were therefore recorded as done and never fetched again.

Confirmed in the data before fixing: two gaps in `data/base.db`, of **68 heights
each** â€” exactly 100 âˆ’ 32.

This never showed earlier because every previous run was under 32 blocks.

Fixed in `database/writer.py`: `consume` now drains until the queue is empty,
using `batch` as the commit size it was always documented to be. Regression test
`test_consume_drains_the_whole_queue_not_one_batch` fails on the old behaviour.

### The anomaly engine

Audited before building, per Section 3. `intelligence/scoring/anomaly.py`
already existed but consumed `subject["anomalies"]`, and **nothing produced it** â€”
an orphaned scorer. What was missing was the analyzer.

Built `intelligence/analysis/anomaly.py` (DET-ANOMALY-01), wired into
`DEFAULT_ANALYZERS`, the `score` stage, `_CLAIM_SPECS`, and the maturity
registry at `IMPLEMENTED` with the same `blocked_by` as its peers.

Design constraints taken from Section 12 and Section 13:

- Reports **deviation only**. Never bullish, bearish, manipulation, wash
  trading, or smart money â€” asserted by a test that scans the rendered output.
- Grades on the evidence standard's vocabulary: `NORMAL / UNUSUAL / SUSPICIOUS
  / HIGH_RISK_PATTERN / INSUFFICIENT_EVIDENCE`.
- `NORMAL` is a negative claim, so it requires `absence_meaningful`. Without
  coverage the verdict is `INSUFFICIENT_EVIDENCE`, not `NORMAL`.
- Under 20 observations, or a population with no spread, is
  `INSUFFICIENT_EVIDENCE` rather than a verdict.

### A bug I introduced, and caught before it shipped

The first version computed the modified z-score on **raw** transfer values. Run
against real data it produced:

```
HIGH_RISK_PATTERN â€” 1581 outlier(s) in a population of 5000 (max z=88104.08)
```

31.6% of ordinary ethereum traffic flagged as anomalous, and it had already
added 30 points to the signal score of a live investigation.

Measured both ways on the same 5,000 transfers:

| scale | outliers | share | max z |
|---|---|---|---|
| raw | 1,581 | 31.6% | 88,104 |
| log10 | 0 | 0.0% | 2.5 |

The estimator assumes approximate normality around the centre. Transfer values
are log-normal across eight orders of magnitude, so on the raw scale the MAD is
negligible against the spread and nearly everything clears the cutoff. A robust
estimator on the wrong scale is still wrong.

Fixed by transforming to log10 first, and the `SUSPICIOUS`/`HIGH_RISK` bands
retuned from 10/50 to 5/8, which were meaningless on the raw scale.

Regression test `test_a_log_normal_population_is_not_flagged_wholesale` was
verified to actually catch it: **40% flagged without the transform, 0% with**,
against an asserted ceiling of 2%.

Note for the record: this does not contradict the whale detector flagging the
largest of those transfers. Percentile rank and distributional outlier are
different questions â€” the largest sample from a log-normal population is
expected to be the largest, and being so is not a departure from the
distribution.

### One more wiring gap, found by reading the live output

The report stage listed findings from a hardcoded `("whale", "dormant")` tuple.
The new detector was therefore scoring and reaching the decision gate while
never appearing in the findings a reader sees. Now derived from whichever
analyzer findings carry a summary.

### Files touched

| File | Tag | Change |
|---|---|---|
| `database/writer.py` | **MINOR-FIX** | `consume` drains the whole queue |
| `intelligence/analysis/anomaly.py` | **BUILD-NEW** | DET-ANOMALY-01 |
| `intelligence/analysis/__init__.py` | **MINOR-FIX** | Export |
| `intelligence/core/stages.py` | **MINOR-FIX** | Register analyzer, score contribution, derive the findings list |
| `decision/conclusions.py` | **MINOR-FIX** | `_CLAIM_SPECS["anomaly"]` |
| `decision/maturity.py` | **MINOR-FIX** | DET-ANOMALY-01 at `IMPLEMENTED` |
| `database/tests/test_database.py` | **MINOR-FIX** | 1 regression test |
| `intelligence/analysis/tests/test_analyzers.py` | **MINOR-FIX** | 12 new tests |

### Tests run / passed / failed

| Command | Result |
|---|---|
| `python -m pytest -q database/tests/test_database.py` | 29 passed |
| `python -m pytest -q intelligence/analysis/tests/test_analyzers.py` | 33 passed |
| `python -m pytest -q` (full) | **862 passed, 0 failed** (was 850) |
| `python -m cli detectors` | 3 detectors, all `implemented`, **0 may alert** |
| Live `cli investigate` after the log fix | `anomaly not determinable (no deviation found, but the window cannot license an absence)` |
| Base window build, chunk 2 | `200 blocks, 200 complete, contiguous=True` â€” was 32/100 before the `consume` fix |

The full-suite run took 205s rather than the usual ~50s; the base window build
was competing for disk and network at the time. Not a code regression.

### Self-critique

- **Two of this session's three bugs were found by watching real output, not by
  the suite.** The `consume` truncation and the raw-scale anomaly both passed
  every test that existed. Unit tests confirm what a component does with data
  you thought to give it; neither would have surfaced without running the thing
  against a real chain.
- **The anomaly detector has never been validated against labelled data.** Its
  thresholds (3.5 / 5 / 8, min population 20) are principled and sourced, but
  unmeasured. It sits at `IMPLEMENTED` for exactly that reason.
- **Untested:** the `HIGH_RISK_PATTERN` and `SUSPICIOUS` bands have unit
  coverage but have never fired on real chain data, because the one real
  population tested had no genuine outlier.
- **Assumed:** that log10 is the right transform for every chain's value
  distribution. Verified on ethereum only. Base may differ, and no test asserts
  the assumption holds per-chain.
- **Base window still building** â€” 200 of 3,600 blocks at the time of writing.

### Next session should start at

Finish the base window, then re-run the investigate trace on base where
`supports_absence` will be true â€” the first time A001 will be able to issue a
licensed *negative* claim, and the first real exercise of the anomaly detector's
`NORMAL` verdict.

Then: exchange flow intelligence (needs an address label source) and terminal
depth. Detector promotion to `VALIDATED` remains its own project.

---

## Session 2026-08-11 (fifth session) â€” selective capture

### Goal

The operator reported that a previous project mirrored every blockchain
transaction locally and computed over the copy, which became heavy and buggy.
**That anti-pattern was in A001**, and the first job was to measure it rather
than accept or dismiss the report.

### Measured, before changing anything

| chain | blocks | size | per block |
|---|---|---|---|
| ethereum | 77 | 54.2 MB | **0.70 MB** |
| base | 437 | 175 MB | **0.40 MB** |

Ethereum at 7,200 blocks/day â†’ **~5 GB/day, ~150 GB/month, one chain**. Across
fifteen chains, 30â€“50 GB/day. The operator's diagnosis was correct.

334 transactions per ethereum block were being stored so that a handful could
later be counted. The counting can happen once, at capture.

### What was built

**Schema v3** (`database/migrations.py`, forward-only, verified against an
existing v2 database with data preserved):
`block_aggregates`, `hourly_aggregates`, `entities`, `labels`.

**`tiers/`** â€” where data lives and for how long:

| Tier | Window | Holds |
|---|---|---|
| CACHE | seconds | raw provider responses, in memory only |
| HOT | 7 days | per-block aggregates + material transactions |
| WARM | 90 days | hourly aggregates â€” the anomaly baseline |
| LEDGER | forever | entities, track records, labels |

`tiers/retention.py` states the policy as data, not behaviour, so it can be
reported rather than inferred. 90 days for WARM because institutional and
smart-money patterns are measured in months.

**`pipeline/`** â€” `materiality.py` (percentile-based gate, never a fixed
currency amount) and `aggregate.py` (the counters that make dropping honest).

### Correction to the approved plan

The plan said to reuse `memory/storage/cache.py` for the cache tier. **Reading
it showed that was wrong** â€” it is async and `MemoryEntry`-shaped, built for
conversational agent memory, and the ingestion path is synchronous.

The correct reuse was already in the codebase: `blockchain/rpc/clients/cache.py`
(`ResponseCache`), which is sync, bounded, never caches failures, and derives
lifetimes from finality rather than a fixed clock â€” an immutable block is held
indefinitely while a head-dependent read is barely held at all. It is already
wired through `ChainDispatcher` into every sensor read. **Tier C needed no work.**

### A bug in my own code, caught before it shipped

`BlockAggregateRepository.totals_between` first summed value columns with
`SUM(CAST(value AS INTEGER))`. Amount columns are zero-padded TEXT precisely
because SQLite's INTEGER is signed 64-bit, ceiling ~9.22e18 â€” about nine ether
in wei.

Verified rather than reasoned about: SQLite does not truncate here, it **raises
`integer overflow`**. Any window summing more than ~9.2 ETH â€” which is nearly
every window â€” would have failed outright. Counts are now summed in SQL; values
are summed in Python, whose integers are unbounded.

Regression test `test_large_totals_are_exact` uses 150 ETH deliberately.

### Result â€” measured on real ethereum data

Filter, over the 77 stored blocks (25,743 real transactions):

```
derived floor    : 13.03 ETH  (99.5th percentile of the chain's own distribution)
transactions seen: 25,743
kept (material)  : 66   (0.26%)
dropped          : 25,677
```

Disk, same blocks written the new way:

| | old | new |
|---|---|---|
| per block | 720.8 KB | **2,926 bytes** |
| ethereum/day | ~5 GB | **20.1 MB** |
| 90 days | ~450 GB | **1.77 GB** |

**252Ã— reduction.** The plan's target was under 5 KB/block.

Caveat stated: this figure covers aggregates only. The 66 material transactions
add roughly 0.3 KB/block at typical row size â€” still inside the target, but not
included in the 2,926.

### Tests

| Command | Result |
|---|---|
| `pytest -q database/` | 50 passed (v2â†’v3 migration preserves data) |
| `pytest -q tiers/ tests/test_architecture.py` | 18 passed |
| `pytest -q pipeline/ tiers/ tests/test_architecture.py` | 35 passed |
| `pytest -q` (full) | **890 passed, 0 failed** (was 862) |
| `cli doctor` | 14/14 ok, exit 0 |

`tiers` and `pipeline` added to the architecture test's layer order and to
`pytest.ini` testpaths â€” without the second, the new tests would have been
written and never run.

### Self-critique

- **The 252Ã— figure is a replay, not a live run.** Real transactions, real
  values, but read from the existing store rather than streamed from a live
  block. The live path is not yet wired to the new pipeline.
- **The materiality gate's label rule is inert.** No label source is
  configured, so exchange and bridge flows below the value floor are invisible.
  The gate reports this through `limitation()` rather than failing quietly, but
  it is a real coverage hole and it is the operator's stated Tier-1 signal.
- **Tier W and Tier L have schema but no repositories yet.** The baseline
  rollup and entity ledger are designed and migrated, not implemented.
- **Untested:** the floor rising under budget pressure. The mechanism exists
  (`with_floor`) and nothing exercises it.
- **The old full-copy path is still the one `cli ingest` uses.** Nothing has
  been switched over; both exist side by side.

### Next session should start at

Wire the live capture path to the new pipeline and re-measure against a real
ingest rather than a replay. Then Tier W rollup and Tier L entity ledger, which
is what smart-money detection needs to start accumulating at all.


---

## Session 2026-08-11 (fifth) â€” selective pipeline wired to live capture

### Goal

Wire the new selective pipeline into the real capture path and measure it
against live chain data, not a replay.

### Result â€” the duplication anti-pattern is fixed and measured

| | old (full copy) | new (selective) |
|---|---|---|
| marginal cost | 536,986 B/block | **1,502 B/block** |
| base @2s | 21.60 GB/day | **61.9 MB/day** |
| ethereum @12s | 3.60 GB/day | **10.3 MB/day** |
| 15 chains Ã— 90 days | ~28 TB | **~82 GB** |

**358Ã— reduction.** The plan's target was <5 KB/block; actual is 1.5 KB.

The plan text said "roughly 700Ã—" â€” that was an estimate written before
measurement. The measured figure is 358Ã—, and the plan should be corrected
rather than left to look achieved.

Live run, base chain, 30 blocks: `5,003 transactions seen, 6 stored (0.12%)`.
The 168 KB of fixed schema is paid once and excluded from the marginal figure;
an earlier 30-block sample reported 6.67 KB/block because that overhead was
still being amortised, which overstated the cost.

### Files touched

| File | Tag | Change |
|---|---|---|
| `pipeline/writer.py` | **BUILD-NEW** | `SelectiveWriter` â€” wraps `RecordWriter`, filters `block.transactions` before storage |
| `normalization/quality.py` | **MINOR-FIX** | `capture_floor` param + `selective_capture` finding |
| `cli/main.py` | **MINOR-FIX** | `--selective` / `--floor` flags, both capture paths, backfill head fix |

### Two bugs found by running it, not by reading it

1. **Backfill demanded a head read it never used.** `cmd_ingest` called
   `sensor.head()` before checking `--start`, and returned `EXIT_DEGRADED` when
   it failed. When base's endpoints stopped answering head reads, a backfill
   over a fixed historical range â€” every height settled and fetchable â€” refused
   to run. This is why the overnight 3,600-block job stalled at 700 contiguous
   blocks and then burned every remaining chunk doing nothing. Fixed: the head
   is read only when the caller did not supply a start.

2. **`--selective` was ignored by the backfill path.** Only the poller branch
   used it, so `--selective --backfill` would have stored every transaction of a
   historical range while reporting itself selective â€” and a historical range is
   exactly where the volume is. Both paths now honour it.

### Design note: selective capture vs "incomplete"

Writing only material transactions makes `len(block.transactions) <
block.transaction_count`, which fired the existing `transactions_complete`
finding: *"N of M transactions could not be normalized"*. That is factually
wrong â€” they normalized fine and were dropped on purpose â€” and would have sent
someone hunting a parser bug that does not exist.

`assess_block` now takes `capture_floor` and emits `selective_capture` instead,
with an exact boundary: *"do not infer that no transfer below <floor> occurred;
transfers at or above it were all captured."* Still INCOMPLETE, correctly â€” but
a consumer can now tell which side of the floor its question falls on.

`transaction_count` is deliberately left at the chain's own figure. Lowering it
to the material count would make a busy block read as a quiet one â€” the exact
misreading the aggregate exists to prevent.

### Tests

| Command | Result |
|---|---|
| `pytest -q` | **893 passed, 0 failed** |
| `cli doctor` | 14/14 ok, exit 0 |
| live `--selective` (poller) | 30 blocks, 5,003 seen, 6 kept (0.12%) |
| live `--selective --backfill --start` | 20 blocks, 3,085 seen, 4 kept â€” head never read |

### Open

- **Rate limits are now the binding constraint, not code.** Base's free
  endpoints stopped answering head reads under sustained load. This is exactly
  what the per-day/month budget ledger is for; it is the next task and is no
  longer optional.
- The 3,600-block absence window still has not been built. Two attempts failed
  for two different reasons, both now fixed.
- `supports_absence` should become floor-aware: a selectively captured window
  can license absence claims *above* the floor and not below. Currently any
  selective block counts as incomplete, so the gate stays shut.

### Next session should start at

The call-budget ledger (`pipeline/budget.py`), then rebuild the 3,600-block base
window with both fixes in place.

---

## Session 2026-08-11 (sixth) â€” persistent call-budget ledger

### Goal

Build the per-day / per-month call budget the free tiers actually meter on.
Rate limits became the binding constraint last session: base's endpoints stopped
answering head reads under sustained load, which is what stalled the 3,600-block
window.

### What was built

`pipeline/budget.py` + schema **v4** (`call_ledger` table).

`blockchain/rpc/rate_limit/bucket.py` already handles the per-minute dimension
and stays untouched. What it cannot do is remember: its state is a dict in
memory, so every restart hands the process a fresh minute. That is fine for a
minute and useless for a month, and the scheduled task runs every ten minutes
as a new process.

Design decisions, each with a reason:

- **Attempts are counted, not successes.** A provider counts the request when
  it arrives. Recording only successful calls undercounts precisely during
  retries, timeouts and 429 storms â€” the periods that burn the most allowance.
  So the ledger is written before the call goes out, and a failed call costs.
- **Day and month tracked separately; the worse one binds.** A provider can be
  comfortable today and out of allowance for the month. Tracking only the day
  walks into a wall it could have seen coming.
- **UTC windows.** A ledger on local time double-counts or skips an hour twice
  a year, and the provider is not resetting on the operator's timezone.
- **A ceiling is a belief, not a fact.** A 429 observed while the ledger still
  shows headroom is the provider stating its real limit;
  `observe_rejection()` records it and every later decision uses the lower
  figure. **The spend is never rewritten** â€” what was used is history, what is
  allowed is an estimate, and conflating them destroys the evidence that the
  estimate was wrong.
- **A provider with no known ceiling is never throttled.** Unmetered and
  undocumented providers are real; inventing a number produces confident
  throttling with no basis.
- **Conserve at 85%, do not stop at 100%.** A chain that goes dark at 23:00
  every day is worse than one that stays coarse from 20:00. `TIGHT` recommends
  degradation; it never applies it silently.

### Tests

| Command | Result |
|---|---|
| `pytest -q pipeline/tests/test_budget.py` | 15 passed |
| `pytest -q` (full) | **908 passed, 0 failed** |
| `cli doctor` | 14/14 ok, `storage ok â€” schema v4`, exit 0 |

Verified by execution, not reasoning: day resets while month carries; the worse
window binds; a 429 drops a believed ceiling from 5,000 to the 300 actually
spent and flips pressure to `EXHAUSTED`; an unmetered provider stays `UNKNOWN`
after 50,000 calls.

### Stopped deliberately short of wiring

The ledger is built and tested but **nothing writes to it yet on the real call
path**. That was a choice, not an omission.

Wiring it properly means aggregating `CallResult.attempts` per provider inside
`blockchain/rpc/clients/dispatch.py`, which is where the calls actually happen.
The approximation available at the CLI level â€” the poller's step count â€” is a
*lower bound* on calls made, and a budget that quietly undercounts is worse than
no budget: it reports headroom that does not exist. That is the same class of
false confidence this project keeps finding and fixing, and it was not worth
introducing to close a task.

Also noted: the transport layer should not grow a storage dependency. The
budget belongs to the caller, consulted around the call, not inside the
dispatcher.

### Next session should start at

1. Aggregate `CallResult.attempts` per provider and record spends through
   `CallBudget.spend()` â€” the seam is `ChainDispatcher.call`'s return path.
2. Then rebuild the 3,600-block base window with all three fixes in place
   (`consume` drain, backfill head, budget).

---

## Session 2026-08-12 â€” coverage learns *why* a block is incomplete

### Goal

Fix the incompleteness reason. Selective capture had shut the absence gate on
itself: every block it writes is incomplete, `complete` is one bit, and one bit
cannot separate a block that was filtered from a block that was never fetched.

### The bug, stated exactly

Two failures were stored identically and read as the worse one.

| | logs refused | filtered at a floor |
|---|---|---|
| what is missing | transfers nobody can describe | everything below a written-down number |
| what it licenses | no negative claim at all | "nothing at or above the floor happened" |
| what was stored | `complete = 0` | `complete = 0` |

So `Coverage.limitation` told an operator that selectively captured blocks
*"are incomplete; their transfers were never fetched"* â€” false, and false in the
direction that sends someone hunting a transport bug that does not exist. And
`supports_absence` stayed shut forever on any selective window, which threw away
the entire point of capturing selectively: the drop is bounded and the bound was
known at capture time.

### What changed

| File | Tag | Change |
|---|---|---|
| `normalization/quality.py` | **MINOR-FIX** | `QualityReport.incomplete_reason` + `.bounded`; `BOUNDED_CHECKS` |
| `database/migrations.py` | **BUILD-NEW** | schema **v5** â€” `blocks.incomplete_reason`, `blocks.capture_floor` |
| `database/repositories.py` | **MINOR-FIX** | `save()` takes and stores both |
| `database/writer.py`, `pipeline/writer.py` | **MINOR-FIX** | both capture paths pass the reason; selective passes the floor |
| `database/analytics.py` | **MINOR-FIX** | `HeightWindow.selective_blocks` / `unfetched_blocks` / `capture_floor` / `all_captured` |
| `skills/base.py` | **MINOR-FIX** | `supports_bounded_absence`, `absence_floor`, `supports_absence_above()`; corrected `limitation` |

### Decisions, each with its reason

- **The reason is stored, not derived.** A block whose transactions were all
  dropped at a floor is indistinguishable, by inspection, from one fetched
  without expansion. Only the capture knows, so if it does not say, nothing
  later can.
- **Stored as the check names themselves**, comma-separated
  (`"logs_captured,selective_capture"`). A second vocabulary for the same facts
  is a translation layer that drifts, and the names are already stable
  identifiers.
- **`BOUNDED_CHECKS` is deliberately narrow** â€” `selective_capture` alone.
  Being wrong in that direction licenses a claim the data cannot carry.
  `provenance` was left out: a block that cannot be cited is a weaker record
  whatever else it contains.
- **An empty reason on an incomplete block is *not* bounded.** That is every row
  written before v5, and the truthful reading is "incomplete, and nobody
  recorded why" â€” exactly the case a negative claim must not rest on. Old data
  therefore gains nothing, which is correct.
- **The floor is padded text and the window takes `MAX()`.** Unpadded, `MAX()`
  returns the longest string, so a floor of 9 wei would outrank one of 10 ether
  and the window would claim a *stronger* absence than it holds. Highest, not
  mean or latest: one hour of raised floor under budget pressure bounds the
  whole window.
- **An empty block is never stamped with a floor.** Nothing was filtered, so
  nothing was dropped. Stamping it would let an empty block raise a window's
  floor and narrow every claim drawn from it.
- **`supports_absence` stays strict and stays the default.** The bounded form
  needs a value named to use it. A bounded claim read as unbounded is the
  failure; the reverse costs only a claim that could have been made.
- **Classification is in Python, not SQL.** `window()` groups by reason â€” a
  handful of rows whatever the chain's height â€” and buckets them against
  `BOUNDED_CHECKS`. Policy written into a `CASE` expression is policy nobody
  can find.

### One existing test had to change

`test_a_v1_database_upgrades_without_losing_blocks` staged its "old" database by
writing through today's `RecordWriter`, which now names v5 columns against a v1
schema. The staging insert is now v1's own column list. The test's subject is
the migration, and it was breaking on the wrong thing.

### Verified by execution

| Check | Result |
|---|---|
| `pytest -q` | **924 passed, 0 failed** (was 908; 16 new) |
| `cli doctor` | 14/14 ok, `storage ok â€” schema v5`, exit 0 |
| live `ingest --selective`, base, 12 blocks | 1,700 tx seen, 1 kept (0.06%) |
| migration on a copy of `a001.db` (v2, 77 eth blocks) | â†’ v5, 45/32 split intact |
| migration on a copy of `live_selective.db` (v3, 230 base blocks) | â†’ v5, no data lost |

The live 12-block window, read back through `Coverage`:

```
selective_blocks         : 12      unfetched_blocks: 0
supports_absence         : False   <- unchanged, and correct
supports_bounded_absence : True    <- new
absence_floor            : 1000000000000000000
limitation: 12 of 12 blocks were captured selectively at a floor of
            1000000000000000000; an absence is evidence at or above that
            floor, not below it
```

Before this change the same window reported *"12 of 12 stored blocks are
incomplete; their transfers were never fetched"* and licensed nothing.

### Self-critique

- **No consumer reads the bounded form yet.** `wallet_lookup/profile.py`,
  `SubjectComposer`, `decision/recommendations.py`, the dashboard card and
  `telemetry/metrics.py` all still ask `supports_absence` and still get False.
  They inherit the corrected *message* immediately and the corrected *gate* not
  at all. That was scoped deliberately â€” the gate change is one decision per
  consumer about what a floor means for its own question â€” but until it lands,
  the practical win is honesty in the limitation line, not a detector that
  answers more.
- **Only new captures benefit.** The 230 selectively captured blocks already in
  `live_selective.db` carry no reason and stay classified as unfetched. That
  window also fails contiguity (230 blocks across a span of 18,578), so nothing
  is lost today, but the general point stands: this is a forward fix.
- **`logs_captured` is treated as unbounded, which is stricter than the truth.**
  A refused log read costs token and NFT transfers; the native transfers in that
  block were still captured whole. A finer model would bound the claim per
  record kind rather than per block. Erring strict here is the safe direction,
  but it is an approximation and it is now the reason a `--tokens` run with one
  refused fetch closes a window that could still answer for native value.

### Next session should start at

1. Decide, per consumer, what a bounded absence means for its question â€” the
   dormancy skill is the clear first one ("no material movement above X"), and
   it is where the corrected gate actually changes an answer.
2. Then the original queue: aggregate `CallResult.attempts` into
   `CallBudget.spend()` at `ChainDispatcher.call`'s return path, and rebuild the
   3,600-block base window.

---

## Session 2026-08-12 (later) â€” the call ledger gets a writer

### Goal

Step 2 of the queue above, first half: wire `CallBudget` to the real call path.
The ledger has been built, tested and unwritten-to since the sixth session. A
budget nothing writes to is a table, not a budget.

### The seam

The two constraints were already recorded and they point in opposite
directions. The count only exists in `blockchain/rpc/clients/dispatch.py` â€”
that is where requests actually leave the process. The ledger only exists in
`pipeline/budget.py` â€” that is storage, and the transport must not grow a
storage dependency to reach it.

So the transport now *reports* rather than records:

```
SpendSink = Callable[[str, str, int], None]     # (chain, provider, calls)
```

Three primitives, deliberately. The type is what keeps the layers apart, and a
signature made of strings and an int cannot quietly acquire an import later.
`CallBudget.recorder()` builds the other end.

### What changed

| File | Tag | Change |
|---|---|---|
| `blockchain/rpc/clients/dispatch.py` | **BUILD-NEW** | `SpendSink`; `ChainDispatcher(on_spend=...)`; `_report_spend()` |
| `blockchain/rpc/clients/dispatch.py` | **MINOR-FIX** | `CallResult.provider_attempts` â€” requests that actually went out, per provider |
| `blockchain/rpc/clients/__init__.py`, `rpc/__init__.py` | **MINOR-FIX** | export `SpendSink` |
| `pipeline/budget.py` | **BUILD-NEW** | `CallBudget.recorder()` |
| `pipeline/budget.py` | **MINOR-FIX** | `spend()` docstring now states where it is actually called from |
| `cli/main.py` | **MINOR-FIX** | `ingest` opens the database first, builds the dispatcher with the sink, prints the ledger |

### Decisions, each with its reason

- **`provider_attempts` is a new field, not a read of `failures`.** `failures`
  also holds candidates the local limiter refused, and a request that never
  left the process cost the provider nothing. Charging for those would make
  throttling look like usage and close a budget on a chain that was never read.
  `BUDGET_EXHAUSTED` is therefore the one outcome that reports an empty tuple.
- **Counted before the response, reported after the read.** The increment sits
  immediately before `_execute`, so a call that then times out is still spent â€”
  the sixth session's "attempts, not successes" survives intact. The *report*
  happens once per provider on `call`'s return path, so one logical read is one
  ledger write instead of one per retry. What that costs is a process killed
  mid-read: those requests reached the provider and go uncounted. The
  alternative costs a database write on the hot path of every retry, in exactly
  the 429 storms this ledger exists to survive. The undercount is bounded by
  one read; the alternative's cost is not bounded at all.
- **A sink that raises does not lose the answer.** The chain read is already in
  hand when the sink runs. It is logged at `exception` level rather than
  swallowed, because a ledger that silently stops recording reports headroom
  that does not exist â€” which is the failure mode the whole module is built
  against.
- **The database opens before the transport in `cli ingest`.** It has to: the
  ledger lives in the capture database and the dispatcher takes its sink at
  construction. A sink installed after the first call is a sink that missed a
  call, and the first call of a run is the head read â€” the one most likely to
  be the call that runs a free tier out.
- **No ceilings were configured.** Nothing in the provider catalog carries a
  per-day or per-month figure, and alchemy's free tier meters compute units,
  not calls. Inventing a number here would produce confident throttling with no
  basis â€” the sixth session's own decision. So every provider reads `UNKNOWN`
  and none is throttled. What the wiring buys today is the *measurement*, which
  is the thing that has to exist before any ceiling can be believed.
- **`check()` is still not consulted before a call.** With no ceiling known,
  every verdict is `allowed`, so consulting it would add a code path that
  cannot fail and cannot be tested against a real refusal.

### Verified by execution

| Check | Result |
|---|---|
| `pytest -q` | **937 passed, 0 failed** (was 924; 13 new) |
| `cli doctor` | 14/14 ok, schema v5, exit 0 |
| live `ingest --selective`, base, 5 blocks | 7 calls each to alchemy and base-official, ledgered |
| the same command again, 3 blocks, new process | 7 â†’ **12** each; the ledger survived the process |

```
budget     : alchemy 12 call(s) today, 12 this month (no ceiling known)
budget     : base-official 12 call(s) today, 12 this month (no ceiling known)
```

Fourteen calls for five blocks, split across two providers â€” which is also the
first time the per-block call cost of selective capture has been visible at all.

### Self-critique

- **Only `cli ingest` is wired.** Every other entry point â€” the API routes, the
  skills, `cli investigate`, `cli wallet` â€” builds its dispatcher through
  `SensorRegistry()` with no sink and spends silently. The ledger therefore
  undercounts A001's real usage by however much those paths read. `ingest` is
  the path that spends at volume, so this is the right first one, but the
  budget's own honesty rule says an undercount must be named: it is named here.
- **The 429 signal is still not connected.** `_dispatch` already detects a
  provider's 429 and penalises the local limiter, and `observe_rejection()`
  exists to turn that same event into a lowered ceiling. They are not joined,
  because a 429 from a per-second burst and a 429 from an exhausted daily quota
  are indistinguishable at this seam, and reading the first as the second would
  permanently cripple a believed daily ceiling on a burst that the limiter
  already handled. Joining them needs a discriminator that does not exist yet.
- **Nothing reads the ledger except a print.** It accumulates and it is
  displayed. No capture decision consults it, which is the correct state while
  every ceiling is unknown, and the wrong state the moment one is not.

### Next session should start at

1. The bounded-absence consumer decision, still item 1 from the previous
   session â€” the dormancy skill first.
2. Rebuild the 3,600-block base window. Not an implementation task: it is a
   sustained live capture, and rate limits, not code, are what stopped the last
   two attempts. The ledger now measures what it costs while it runs.

---

## Session 2026-08-14 â€” 15-chain restructure + terminal depth (Step 5)

### Goal for this session

Complete Step 5 of the handoff plan: create a `chains/` directory structure with
one numbered directory per chain (01â€“15), each containing `README.md`,
`endpoints.yaml`, `limits.yaml`, and `adapter.py`. Bitcoin gets its own UTXO
adapter shape. This is the final implementation step; Steps 1â€“4 were already
DONE.

### What was built

**Base adapter module** (`chains/__init__.py`, `chains/base.py`):

- `ChainAdapter` (abstract base) with properties: `chain`, `chain_type`,
  `sensor_family`, `is_account_based`, `is_utxo`, `has_sensor`.
- `EvmAdapter(ChainAdapter)` â€” for 13 EVM chains. `is_account_based=True`,
  `has_sensor=True`, `sensor_family="evm"`.
- `UtxoAdapter(ChainAdapter)` â€” for Bitcoin. `is_account_based=False`,
  `is_utxo=True`, `has_sensor=False`, `sensor_family="utxo"`. Docstring
  explains five concrete reasons the EVM account model produces wrong output
  on UTXO chains.
- `SolanaAdapter(ChainAdapter)` â€” for Solana. `has_sensor=False`,
  `sensor_family="solana"`. Notes slots-vs-blocks difference.

**15 numbered directories** (`chains/01_ethereum/` through `chains/15_bitcoin/`),
each containing:

| File | Contents |
|---|---|
| `__init__.py` | empty (package marker) |
| `adapter.py` | imports from `chains.base`, creates adapter instance |
| `endpoints.yaml` | all providers from catalog; access level, archive, logs, rate_limit; API key fields **empty** with `env_var` naming convention |
| `limits.yaml` | chain_type, has_sensor, finality, reorg_depth, block_time, constraints list â€” sourced from `knowledge/chains.py` |
| `README.md` | chain properties table, what A001 can do on this chain, provider count, known limits |

60 files in chain directories + 2 in `chains/` root = 62 new files.

**Terminal depth** â€” `cli chains` updated to reference the per-chain directory
structure: `"Per-chain details: chains/<number>_<chain>/ (README.md,
endpoints.yaml, limits.yaml, adapter.py)"`.

**17 new tests** (`chains/tests/test_chains.py`):

- All 15 directories exist with the four required files
- Chain order matches `ChainName` registry
- Endpoints/limits YAML have required fields and providers
- All adapters importable as `ChainAdapter` instances
- EVM chains use `EvmAdapter` with correct properties
- Solana uses `SolanaAdapter`, `has_sensor=False`
- Bitcoin uses `UtxoAdapter`, `is_utxo=True`, `is_account_based=False`,
  `has_sensor=False`
- Chain names match between YAML, adapters, and directories
- No API keys in endpoint files
- READMEs exist and mention observability

`pytest.ini` updated to include `chains` in testpaths.
`test_architecture.py` updated to include `"chains"` in the `UNRANKED` set.

### Design decisions

1. **The 15 chains are the existing 15 in the registry.** TRON, Sui, TON,
   Aptos, NEAR, Cosmos are not in the registry â€” they are aspirational, not
   part of Step 5.
2. **Thin per-chain adapters that import from the base.** The existing sensor
   registry and dispatcher handle actual chain interaction; adapters are the
   structured metadata and type-safety layer.
3. **Bitcoin gets `UtxoAdapter`, not `EvmAdapter`.** No accounts with balances,
   no event logs, common-input-ownership is probabilistic. The adapter and
   README document why EVM assumptions produce wrong output.
4. **Solana gets `SolanaAdapter`.** Slots differ from blocks, RPC dialect is
   different. No sensor exists yet â€” `has_sensor=False`.
5. **endpoints.yaml uses `env_var` references.** No credential appears in any
   tracked file. `.env.local` remains the only place for keys.

### Bugs found and fixed

1. **PyYAML not installed.** `ModuleNotFoundError: No module named 'yaml'`
   when running tests. Fixed by rewriting `test_chains.py` to use regex-based
   YAML parsing (`_read_yaml_field`, `_yaml_has_field`, `_count_providers`)
   instead of `yaml.safe_load`. Zero new dependencies.
2. **YAML comment in parsed value.** `_read_yaml_field` returned
   `"bitcoin_like  # UTXO, NOT account-based"` instead of `"bitcoin_like"`.
   Fixed by stripping inline comments: `if "#" in val: val = val[:val.index("#")].strip()`.

### Verified by execution

| Check | Result |
|---|---|
| `pytest -q` | **1,101 passed, 0 failed** (was 937; 164 new across Steps 3â€“5) |
| `cli doctor` | **14/14 ok**, schema **v7**, exit 0 |
| `cli chains` | **15** chains registered, 13 observable, 13 token-capable |

### Self-critique

- **Adapters carry no runtime behaviour.** They are structured metadata â€” the
  sensor registry and dispatcher still do the actual RPC work. This is correct
  for now (a `UtxoAdapter.fetch_utxos()` with no Bitcoin sensor to back it would
  be dishonest), but it means `adapter.py` adds type safety and documentation,
  not functionality.
- **`has_sensor=False` for Solana and Bitcoin is stated, not enforced.** If
  someone later writes a Solana sensor and forgets to update the adapter, the
  adapter's claim that no sensor exists becomes a lie. No test guards against
  this because the sensor registry is dynamic and chain-sensor mapping is
  convention, not registration.
- **The YAML files are not machine-validated beyond regex.** Without PyYAML in
  the dependency tree, the tests check field presence and basic structure but
  cannot validate full YAML schema. A malformed YAML file that happens to match
  the regexes would pass.

### Next session should start at

1. Run PROMPT 2 (final audit) â€” 7 checks with evidence, plus Section 19
   criteria assessment.
2. Three decisions left on purpose: wire labels to whale skill, attribute
   token transfers, connect exchange flow to a detector.

---

## Session 2026-09-15 — LuxAlgo MCP research → A007 scaffold + queued-upgrade docs

### Goal for this session

The operator researched LuxAlgo (`mcp.luxalgo.com/mcp` — 42 hosted MCP tools,
free/keyless for public data: trading-concept library, historical edge stats,
18 government/public-record datasets, prop-firm Monte Carlo sim, personal
journal, plus a local-only Broker SDK and Whale Options MCP) and asked: how
many new agents does this need, in which fleet layers, and is any of it better
as an upgrade to an agent that already exists (built or reserved)?

### Audit findings

Read `AGENTS.md`, `ROADMAP.md`, `PROJECT_STATE.md`, `docs/manual/06-agents.md`,
`sources/README.md` before proposing anything (per `AGENTS.md` §9.2 — audit
before building). Findings that shaped the design:

- The fleet already reserves `A03`–`A06` for exactly this kind of data (`A05`
  Market Data, `A06` Macro/Econ were promoted 2026-09-06 for this reason) — most
  of LuxAlgo's data is an **upgrade to an already-reserved, unbuilt slot**, not
  a reason for new agent numbers.
- `sources/mcp.md` had **zero MCP sources** catalogued (a literal placeholder
  row) — LuxAlgo is the fleet's first.
- Project is explicitly in **Phase 1 (source inventory)** — `ROADMAP.md`: *"Do
  not start connector/kernel code until the operator says Phase 1 is done."*
  So this session stayed docs-only: no agent code, no kernel wiring.
- One category (`trackers_*`'s 10 government/insider datasets — Congress
  trades, insider Forms 3/4/5, 13F, lobbying, campaign finance, PAC, patents,
  clinical trials, FDA, hearings) didn't cleanly fit any reserved slot without
  blurring `A04` (Sentiment) or `A06` (Macro/Econ) — flagged to the operator as
  a fork (split across A04/A06 vs. a new dedicated slot); operator chose the
  new slot.

### Design decisions

1. **`A007` "Public-Record Intelligence"** scaffolded — manifest + README only,
   `status: scaffold`, `trust: 1` (no detectors/tests yet, per `AGENTS.md` §2),
   `enabled: false` in `config/agents/registry.yaml`. Owns the 10
   government/insider datasets above. Numbered `A007` (3-digit, matching the
   `A001`/`A002` rename) rather than `A07`, per the operator's explicit
   instruction — note this leaves `A03`–`A06` on the older 2-digit form; not
   reconciled this session (out of scope, not asked).
2. **`trackers_*`'s COT/Fed-communications/legislation subset** → `A06`
   Macro/Econ (matches its existing domain). **Wikipedia pageviews** → `A04`
   Sentiment (attention proxy, not a filing).
3. **`edge_*` (Edge Stats) + Whale Options (separate local MCP)** → `A05`
   Market Data (matches its existing domain — OHLCV/quotes/orderbook/microstructure).
4. **`library_*` (850+ concepts)** → NOT an agent. Shared reference → `brain/global/`
   via `librarian`, since it's not agent-specific data.
5. **`propfirms_*` (Monte Carlo sim)** → NOT an agent. A stateless calculator
   with no sensors/ingestion/evidence chain doesn't fit the agent definition in
   `AGENTS.md` §1. Queued as a new tool/skill for `T01`, which already does
   paper-trade-before-real gating — the same job philosophically.
6. **`journal_*` (OAuth) + Broker SDK (local, operator's own keys)** — left as an
   **open question**, not assigned. This is the operator's own trading data, not
   "external world" intelligence like `A001`–`A06` — doesn't fit the fleet's
   domain split. Recorded in `PROJECT_STATE.md` per `AGENTS.md` §9's
   escalate-don't-decide rule, rather than picked unilaterally.

### Files touched

- `BUILD-NEW` `agents/A007_Public_Record_Intelligence/agent.yaml` — scaffold manifest
- `BUILD-NEW` `agents/A007_Public_Record_Intelligence/README.md` — scope, in/out list, build starting point
- `MINOR-FIX` `config/agents/registry.yaml` — added `A007` entry, `enabled: false`
- `MINOR-FIX` `AGENTS.md` — §3 fleet table: added `A007` row + origin note; §12 roadmap line
- `MINOR-FIX` `docs/manual/06-agents.md` — §1/§2 notes updated; new §6 "Queued upgrades from LuxAlgo research"
- `data correction` `sources/mcp.md` — replaced the empty placeholder row with `S119` (LuxAlgo MCP, hosted) and `S120` (Whale Options, local MCP)
- `MINOR-FIX` `sources/infra.md` — added `S121` (LuxAlgo Broker SDK)
- `MINOR-FIX` `sources/README.md` — master index: added `S119`–`S121`, updated counts (109→112 rows, 0→2 MCP, 12→13 infra, highest ID `S118`→`S121`), added `A007`/`T01`/`librarian` to the consuming-agents legend
- `MINOR-FIX` `PROJECT_STATE.md` — added open question #4 (Journal + Broker SDK placement)

### Verified by execution

None — this session is documentation and a scaffold manifest only, no runnable
code. `agent.yaml` schema was hand-checked against the working example in
`AGENTS.md` §2 (field-for-field) but not run through any validator (026 has
none yet).

### Self-critique

- **`A007`'s domain boundary is a judgement call, not a measured one.** "Insider
  filings are a distinct domain from macro/econ" is defensible but not the only
  reasonable split — Approach A (fold everything into `A04`/`A06`) was presented
  as the alternative and the operator picked the new slot; a future session
  could still merge it back if `A007` stays thin.
- **None of `S119`–`S121`'s rate limits, exact ToS, or ID-vs-key requirements are
  verified** — all `TBV`/`check`, same as most of the existing registry. Nothing
  here has been called yet.
- **The `A03`–`A06` vs `A007` numbering mismatch (2-digit vs 3-digit) is now
  live in the docs** and wasn't reconciled — flagged above, operator's call.

### Open questions for the operator

Recorded in `PROJECT_STATE.md` (open question #4): where do `journal_*` and the
Broker SDK belong — extend `T01`, surface via `operator-io`, or wait for a
dedicated agent later?

### Next session should start at

If the operator green-lights it: verify `S119`–`S121` against LuxAlgo's actual
docs (rate limits, exact auth flow for `journal_*`, whether Whale Options needs
its own repo/install step) and advance them ⬜ → 🔜, same as the rest of Phase 1's
"definition of done" checklist in `ROADMAP.md`. Building `A007` (or upgrading
`A04`/`A05`/`A06`/`T01`) stays gated behind the operator's Phase 1 → Phase 4
green light.

---

## Session 2026-09-15 (cont.) — A03–A06 renumbered to A003–A006 (operator request)

### Goal for this session

Follow-up to the LuxAlgo scaffold session above: the operator asked to align
all A-series agent IDs to the 3-digit format (`A001`/`A002`/`A007` already use
it; `A03`–`A06` were still 2-digit — flagged as an open inconsistency in the
previous entry's self-critique).

### What changed

Renamed `A03`→`A003`, `A04`→`A004`, `A05`→`A005`, `A06`→`A006` — ID only, no
change to status/domain/trust/anything else. Applied via word-boundary
find/replace (`\bA0[3-6]\b` → `A00[3-6]`) across every *living* doc that
references them:

`AGENTS.md` · `docs/manual/06-agents.md` · `docs/manual/07-glossary.md` ·
`README.md` · `ROADMAP.md` · `PROJECT_STATE.md` · `sources/README.md` ·
`sources/apis.md` · `sources/datasets.md` · `sources/models.md` ·
`sources/mcp.md` · `sources/infra.md` · `config/agents/registry.yaml` ·
`agents/A007_Public_Record_Intelligence/README.md` ·
`security/sentinel/tests/test_fleet.py`

### Deliberately NOT touched

- **`BUILD_LOG.md` itself (all prior entries).** Append-only, never overwritten
  (`AGENTS.md` §0) — past entries describe what was true *at the time*; this
  entry is the reconciliation, not a rewrite of history.
- **`docs/superpowers/plans/2026-09-07-sentinel-conformance.md`** — a dated
  planning artifact, same reasoning.
- **`agents/A001_Blockchain_Intelligence/identity/non_functional_requirements.md`**
  — its `## NFR-A03` is A001's own internal requirement-numbering scheme, not
  a fleet agent ID. The word-boundary regex would have matched it as a false
  positive (`NFR-A03` → boundary between `-` and `A`); caught by reading every
  file's match context *before* running the batch replace, excluded from the
  file list.
- **`AGENTS.md` §2's example manifest** (`id: A003`) — not "left old," this one
  *should* say `A003` now: it's the worked example for building the DeFi Flow
  agent, and DeFi Flow is `A003` post-rename. Verified, not just swept along.

### Verified by execution

`pytest security/sentinel/tests/test_fleet.py -v` → **2 passed**. This is the
one code file touched (a test fixture + assertion); `parse_fleet_table` skips
rows on the literal string `"reserved"` in the name column, not on ID
digit-count (`security/sentinel/fleet.py` line 30), so the rename couldn't
have changed which rows get skipped — confirmed by reading the source *and*
by running the suite, not one or the other.

### Self-critique

- **Ran a batch sed across 15 files on one word-boundary pattern.** Checked
  every file's match context by hand *before* running it (the
  `non_functional_requirements.md` false positive was caught this way), but a
  batch operation is still a batch operation — worth a `git diff` read-through
  before this gets committed.
- **Only one of the 15 touched files had a test suite.** The rest are docs/
  tables — correctness there was checked by re-reading the diffs, not by any
  automated check (026 has no markdown-link/ID-consistency checker yet, per
  `PROJECT_STATE.md` → *Verification basis*).

### Next session should start at

Nothing blocking. Before committing: a final `git diff` skim across all 15
files (cheap, and this session's own self-critique says to).

---

## Session 2026-09-18 — merge Jules AI branches into T01 + fix data/ gitignore

### Goal for this session

The operator connected **Jules AI** (Google's coding agent) to the GitHub repo
and had it write a lot of code. Locally only `main` was visible, so the work was
invisible until `git fetch --all` — which revealed **29 unmerged remote branches**
(A001/A002/T01/T02/A006/A007). Operator's request: analyse them, merge the T01
ones "in my own way" (rewriting to reconcile conflicts), keep safety, update docs,
and delete only the branches whose work actually landed.

### Audit findings (delta from last session)

- **29 Jules branches on origin, none merged into `main`.** Naming: `jules.ai`
  (empty), `jules/*`, and many `feat/*`, `fix/*`, `refactor/*`, `test-*` with long
  numeric suffixes. Authored by `google-labs-jules[bot]`.
- **Real bug (independent of Jules):** `.gitignore` line 55 `data/` (meant for the
  runtime DB dir `T01/data/`) also matched the *source* package
  `T01/backend/data/` (collector.py + database.py). Those are imported by
  `bot.py`/`real_engine.py`, so **a fresh clone of `main` could not boot T01** —
  the source was never committed, only present on the operator's disk. Jules
  force-added its own copies onto branches, which is why its branches "had" them.
- **Four T01 branches overlapped hard** — `feat/t01-fees-expectancy`,
  `refactor-generate-signal`, `feature/t01-autonomous-predictions-and-reflection`,
  `feature/t01-live-paper-trade` (+ `feat/t02-swarm` touching T01 too) all rewrite
  the same core files (`engine.py`, `risk.py`, `signals.py`, `paper_engine.py`,
  `indicators.py`) in incompatible ways. A straight merge of all was impossible.

### What changed (two commits)

1. **Gitignore fix** — un-ignore `T01/backend/data/*.py` while keeping the runtime
   `trades.db` ignored; also ignore `*.db-wal`/`*.db-shm` (WAL sidecars). Committed
   the three source files (`__init__.py`, `collector.py`, `database.py`).
2. **T01 feature merge** (hand-reconciled, not `git merge`) — took the clean
   implementation of each feature and dropped the buggy/duplicate ones:
   - Paper **fees + expectancy** (config `PAPER_FEE_PCT`, correct round-trip
     accounting; expectancy metric + UI tile) — from `feat/t01-fees-expectancy`.
   - **ATR + VWAP** indicators; **ATR-adaptive stops/targets + volatility sizing**
     via a single `_stop_distance` so sizing and the stop always agree; multipliers
     are config knobs. Fixed-% fallback preserves old behaviour when ATR is absent.
   - **VWAP confluence** sub-signal; `signals.py` refactored into per-factor helpers
     (from `refactor-generate-signal`) **with the explanatory comments preserved**.
   - **Trailing stops** via a pure `risk.maybe_trail_stop`, shared by both engines;
     new `db.update_trade_stop_loss`.
   - **Binance→Kraken (HTTP 451) fallback** folded into the *existing rich*
     collector (kept retry/testnet/API-key handling) — NOT the thin Jules rewrite.
   - First T01 tests: `tests/test_t01_merge.py` (17 cases).

### Deliberately NOT merged (with reasons)

- **Multi-scenario `decide()`** (reflection branch) — it sorts three
  threshold-variant scenarios "by confidence," but confidence = `|net|/MAX` is
  independent of the threshold, so all actionable scenarios tie and it silently
  collapses to the most-aggressive threshold. Illusory; left out.
- **Duplicate hardcoded `0.001` fee** in the reflection branch's paper_engine
  (entry fee not in the PnL cost basis → inconsistent accounting). Kept the
  config-driven, correct version instead.
- **Sharpe/Profit-Factor `self_tune` rewrite** (t02-swarm) — untested change to the
  live tuner on a trading bot; kept `main`'s tested accuracy-based tuner.
- **`reflect_on_losses` loop** — a second learning loop nudging the *same*
  `net_threshold` on the same close as `self_tune` (they stack). It is also the
  "one global knob" approach that roadmap #16 explicitly criticises; not real
  per-trade attribution. Left #16 as a planned spec.
- **The thin 32-line collector rewrite** (live-paper-trade) — would have regressed
  the rich collector (lost retry/backoff/testnet). Ported only its Kraken idea.

### Verified by execution

- `python -m compileall backend/` → clean.
- `python -m pytest tests/ -q` → **17 passed**.
- Import smoke test: every T01 backend module imports; config knobs load.
- Integration run: open @100 (ATR stop 97, TP 106) → price 105 trails stop to
  102.90 → pullback to 102.5 exits via the trailed stop at **+76.58** (fees
  applied), instead of round-tripping to the original 97 stop. Confirmed working.
- (Installed `pandas`/`numpy`/`ccxt` into the root `.venv` — already in T01's
  `requirements.txt`, not new deps — so tests could run.)

### Self-critique

- **Rewrote a live trading engine.** Risk is contained: paper-by-default, the hard
  accuracy gate is untouched, fees only make paper *more* conservative, and ATR/
  trailing are config-gated with safe fixed-% fallbacks. Real-engine PnL was left
  fee-free on purpose (the exchange charges real fees; simulating them would
  double-count).
- **ATR uses a simple rolling mean, not Wilder's smoothing**, and VWAP is a rolling
  24-bar window, not session-anchored — both are the pragmatic approximations Jules
  wrote; good enough for a signal nudge, flagged in §4.1/#6 as such.
- **Branch deletion + push to origin deferred to operator confirmation** — deleting
  shared remote branches is destructive; the list is staged for a final yes/no.

### Next session should start at

Push these two commits to `origin/main`, then (on operator confirm) delete the
merged Jules branches: `feat/t01-fees-expectancy`, `refactor-generate-signal`,
`feature/t01-autonomous-predictions-and-reflection`, `feature/t01-live-paper-trade`.
Keep `feat/t02-swarm-intelligence` (it's the T02 agent, only partially T01) and all
A001/A002/A006/A007 branches for their own review. Open idea for the operator:
fold expectancy into the accuracy gate (win-rate ≠ edge).

---

## Session 2026-09-18 (cont.) — finish what was left: build roadmap #16 (loss reflection)

### Goal for this session

Operator pushed the 3 merge commits and deleted the 4 merged T01 branches
themselves (verified: origin/main = 2e18bdc; 4 branches gone; t02-swarm + A0xx
safe). Then asked to complete anything still *left* from the four T01 branches.

### What was actually left

Audited the four branches against what the merge landed:
- `feat/t01-fees-expectancy` — fully merged. `refactor-generate-signal` — fully
  merged. `feature/t01-live-paper-trade` — its real feature (Kraken 451 fallback)
  merged. So nothing left in those three.
- `feature/t01-autonomous-predictions-and-reflection` — ATR/VWAP/trailing were
  merged, but TWO things were deliberately dropped and never rebuilt: the
  **multi-scenario predictions** and the **loss reflection** (`reflection.py`).
  The reflection is roadmap #16 — "does T01 know *why* a trade lost" — which the
  operator had explicitly asked about earlier. Jules's version was the weak
  "one global knob" approach #16 itself criticises, so it was correctly dropped;
  the right move now is to build #16 *properly*.

### What changed (one commit, d3b8cb3)

Built roadmap #16 for real, plus the predictions as honest telemetry:
- **ADX(14)** indicator → every entry labelled **trend/chop** via `ADX_TREND_MIN`.
- **signals.py**: record dominant sub-signal family + regime + ADX on each signal;
  add per-family `factor_weights` (down-weight a losing family) and an `adx_min`
  regime gate (suppress entries in weak/low-ADX tape).
- **trades table**: `entry_factor` / `entry_regime` / `entry_adx` columns +
  idempotent ALTER-TABLE migration; `open_trade` tags them via a `meta` dict.
- **risk.py**: optional `stop_mult` so a stop-out streak can widen the ATR stop.
- **strategy/reflection.py** (new): `diagnose()` + `diagnose_and_correct()` group
  recent losers by cause and apply ONE targeted fix each — raise `adx_min` (chop
  cluster), down-weight the losing family, or widen the stop (stop-out cluster).
  All bounded + tightening-only; a *different* knob than `self_tune`, so no
  collision.
- **engine.predict_scenarios()**: non-acting conservative/standard/aggressive
  foresight on the tick; the bot still trades only the standard signal. This fixes
  the Jules multi-scenario bug (its confidence sort was threshold-independent, so
  it silently always acted on the loosest threshold).
- **bot.py**: tag entries, run reflection after each close (alongside self_tune),
  broadcast predictions.

### Deliberately NOT built

- The spec's explicit "stopped-out-then-price-reverses" pattern detector — needs
  post-exit price tracking infra. Handled instead by the simpler "stops mostly
  hit → widen the stop" rule; flagged as still-open in agent.md #16.
- Frontend UI for predictions/reflection — the data is broadcast on the tick, but
  I did not build canvas UI for it (couldn't browser-test it this session), so I'm
  not claiming a working dashboard surface. Backend telemetry only.

### Verified by execution

- `compileall backend/` → clean. `pytest tests/` → **30 passed**
  (17 merge + 13 new reflection cases).
- Full import smoke incl. `bot` + `reflection`; new knobs default no-op
  (`adx_min=0`, `atr_stop_mult=0`, `factor_weights={}`) → behaviour unchanged until
  a diagnosed streak moves them.
- Integration: 8 synthetic losers (chop / bb / stop_loss) → `diagnose()` attributes
  100% chop, 100% bb, 100% stop_loss → `diagnose_and_correct()` applies
  `adx_min→5`, `weight[bb]→0.8`, `atr_stop_mult→1.75`; a low-ADX bar with the raised
  gate then returns hold. End-to-end confirmed.

### Self-critique

- **Threaded `stop_mult` through risk + both engines' `open_trade`.** Small
  signature growth, but kept sizing and the stop reading the same distance so risk
  can't desync from the stop.
- **Reflection can stack three corrections on one diagnosis** (as the synthetic
  test showed). That's intended — each targets a different, independent cause — but
  on real, mixed data it will usually fire at most one. Bounds/clamps make a
  triple-fire harmless.
- **ADX/ATR/VWAP are simple-mean approximations, not Wilder's smoothing** — a
  deliberate, consistent choice, fine for a signal/regime nudge; flagged in §4.1.

### Next session should start at

Commit d3b8cb3 is local only — push it to `origin/main` when ready. Optional:
a small dashboard surface for `predictions` + the current reflection tuning, and
the stretch #16 "stop-then-reverse" detector. The 27 remaining Jules branches
(T02-swarm, A006, A007, ~24 A001/A002) are still unreviewed.

---

## Session 2026-09-18 (cont.) — merge Jules agent branches, part 1: T02 Swarm

### Goal for this session

Operator asked to bring in the three remaining "new agent" Jules branches one by
one: T02 (swarm), A007 (full pipeline), A006 (scaffold). This entry covers **T02**.

### What changed (T02 Swarm Trading Intelligence)

Brought in only the new agent folder from `feat/t02-swarm-intelligence` (via
`git checkout <branch> -- agents/T02.../`), NOT the branch's competing T01
"institutional" rewrite (superseded by this session's own T01 reconciliation) and
NOT its root `progress.md` scratch note. T02 is a working agent-based market
simulator: 1000 heterogeneous bots (trend/mean-reversion/contrarian/noise/
momentum/random) reacting to a trade event, SQLite store, a skill, and a CLI.

Fixed three real bugs found while verifying:
- **`store/database.py` leaked connections** — `with sqlite3.connect() as conn`
  commits but never closes; on Windows that kept the .db locked so tests couldn't
  delete it. Rewrote with `contextlib.closing` (+ `with conn` for the txn).
- **`tests/test_swarm.py`** had the same unclosed-connection bug in its verify step
  → wrapped in `closing()`.
- **`cli/main.py`** — an argparse help string contained a bare `%`, which Python
  3.14's stricter argparse rejects ("badly formed help string"); escaped to `%%`.

Registered T02 in `config/agents/registry.yaml` (enabled, trust 1,
runtime_verified) and added it to the `AGENTS.md` §3 fleet table + the
`docs/manual/06-agents.md` tables.

Sentinel fix (needed to register a T-series agent): `security/sentinel/fleet.py`'s
fleet-table parser regex was hardcoded to `A\d+`, so it literally could not see
`T`-series IDs — widened to `[AT]\d+`. Also fixed a **pre-existing** sentinel
failure unrelated to this work: A007's `AGENTS.md` row name carried a
`*(scaffold)*` prefix that didn't match its manifest name → removed the prefix
(status stays in the Status column). Fleet verdict went FAIL→PASS.

### Naming flag for the operator (not silently decided)

T02 never places an order (`execution_enabled: false`, reports simulated reactions
only). By `06-agents.md` §1's own one-line test — *does it ever place an order?* —
that makes it **intelligence‑flavoured**, so the `T` (execution) badge is arguably
wrong; it may belong in the `A`-series. Kept the branch's `T02` name and flagged
the renumbering as an open operator call in AGENTS.md §3 and 06-agents.md §2.

### Verified by execution

- `pytest agents/T02_Swarm_Trading_Intelligence/tests/` → **4 passed**.
- `python -m agents.T02_Swarm_Trading_Intelligence.cli.main --db <tmp> --change 0.03`
  → runs end-to-end (1000 bots → Buy/Sell/Hold summary).
- `python -m security.sentinel scan` → **fleet verdict PASS** (A001, A002, A007, T02).
- `pytest security/sentinel/tests/test_fleet.py` → 2 passed (regex change safe).

### Deliberately NOT merged

- The branch's T01 core rewrite (Sharpe/PF self_tune, 2.0× ATR stop, short-side
  trailing) — competes with this session's reconciled T01; its own `progress.md`
  shows it was mid-flight. Skipped, with its two T01 test files.
- `progress.md` (Jules planning scratch) — not committed to main.

### Next session should start at

Part 2: A007 full pipeline (`feat/build-a007-agent`), then part 3: A006 scaffold
(`scaffold-a006-macroecon-agent`). T02's commit is local — push with the others.

---

## Session 2026-09-18 (cont.) — merge Jules agent branches, part 2: A007 pipeline

### Goal for this session

Part 2 of 3: bring in the A007 Public-Record Intelligence **pipeline** from
`feat/build-a007-agent`. On main, A007 was scaffold-only (manifest + README); this
branch adds the real ingestion → normalization → store → detectors code + tests.

### What changed (A007)

Brought in the A007 agent folder from the branch (`git checkout <branch> -- agents/A007.../`):
- `ingestion/mcp_client.py` — congress + insider trade fetch (**MOCK data only**;
  the real LuxAlgo MCP fetch is a TODO — `mock=False` returns `[]`).
- `normalization/cleaner.py` — normalizes trades; parses `$X - $Y` amount ranges.
- `store/db.py` — SQLite tables `congress_trades` + `insider_trades`
  (`data/processed/a007.db`, matching A002's convention).
- `intelligence/cluster.py` — two real detectors: `DET-PUBREC-CLUSTER-01`
  (multiple politicians trading one ticker+direction in a window, sliding-window
  with subset-dedup) and `DET-PUBREC-CORRELATION-01` (congress↔insider convergence
  on the same ticker+direction+window).
- `agent.yaml` — the branch declared both detectors (`maturity: implemented`,
  ceilings 0.60/0.65). Also flipped `status: scaffold → partial` (see below).
- `tests/test_pipeline.py` — end-to-end pipeline + correlation tests (2 pass).

Registry/fleet: A007 `scaffold → partial`, `enabled: false → true`,
`runtime_verified: true`, aligned the status across registry + AGENTS.md §3 table +
manifest (the sentinel enforces they match — a mismatch first showed as HOLD
"status drift"). Updated AGENTS.md prose, `docs/manual/06-agents.md` §1/§2, and the
A007 README (was "no code, no tests" — now describes the pipeline honestly).

### Judgement calls

- **Status `partial`, not the branch's `substantial`.** A007 has real detector
  logic + tests, but ingestion is mock-only (no live fetch) and there's no CLI/skill
  — genuinely less than A001/A002 ("substantial", live connectors). `partial` is the
  honest label; recorded the mock-only caveat in the registry comment, AGENTS.md,
  06-agents.md, and the README so nobody mistakes it for a live alerting agent.

### Verified by execution

- `pytest agents/A007_Public_Record_Intelligence/tests/` → **2 passed**.
- `python -m security.sentinel scan` → **fleet verdict PASS** (A001, A002, A007, T02).
- Combined sweep (A007 + T02 + sentinel fleet tests) → 8 passed.

### Next session should start at

Part 3: A006 scaffold (`scaffold-a006-macroecon-agent`). All three agent commits
(T02, A007, and soon A006) are local — push with the earlier T01 commits.

---

## Session 2026-09-18 (cont.) — merge Jules agent branches, part 3: A006 scaffold

### Goal for this session

Part 3 of 3: bring in the A006 Macro/Econ Intelligence **scaffold** from
`scaffold-a006-macroecon-agent`. Unlike T02/A007 this branch has no pipeline code —
just a manifest + README promoting A006 from a `planned` reserved slot to a
registered `scaffold` fleet member.

### What changed (A006)

Brought in the A006 agent folder (`README.md` + `agent.yaml`) from the branch. The
manifest is a clean scaffold: `status: scaffold`, `trust: 1`,
`execution_enabled: false`, `detectors: []` (cannot alert — no code). Domain is
Forex / global macro (economic releases, central banks, rates, yields).

Registered A006 in `config/agents/registry.yaml` (`enabled: false`, scaffold) and
updated `AGENTS.md` §3 (planned → scaffold) + `docs/manual/06-agents.md` §1/§2.
Did NOT `git checkout` the branch's copies of AGENTS.md / registry / 06-agents /
PROJECT_STATE — those were cut from an older main and would have clobbered the T02
and A007 work from parts 1–2; applied the A006 additions by hand instead.

### Name-match gotcha (same class as A007's)

The manifest name is `Macro/Econ Intelligence` (no spaces around the slash) but the
old AGENTS.md §3 row said `Macro / Econ Intelligence` — the sentinel compares the
table name to the registry + manifest name exactly, so I normalised the table row
to `Macro/Econ Intelligence`. (The A006 branch's second commit, "Fix A007 name…
and fix sentinel scan", was Jules independently hitting the same name-match rule I
fixed in part 1 — its A007 fix was already covered.)

### Verified by execution

- `python -m security.sentinel scan` → **fleet verdict PASS** — A001, A002, A006,
  A007, T02 all PASS. (A006 is a scaffold with no code, so no unit tests to run.)

### Wrap-up: all three agent branches merged

T02 (working simulator, 4 tests), A007 (pipeline + 2 detectors, 2 tests, mock
ingestion), A006 (scaffold). Fleet now has five sentinel-PASS members
(A001/A002/A006/A007/T02). Six local commits sit ahead of origin (the T01 #16 pair
+ T02 + A007 + A006) — push when the operator is ready. Open follow-ups: T02
numbering (A- vs T-series), A007 live-MCP ingestion + CLI, A006 has no code yet,
and the ~24 remaining A001/A002 Jules fix/perf/test branches are still unreviewed.

---

## Session 2026-09-18 (cont.) — merge the 24 A001/A002 Jules branches

### Goal for this session

Review the 24 remaining A001/A002 fix/perf/test/refactor branches, then merge the
good ones, verify each, and delete the empty branch.

### Review outcome

- **8 A001 refactors** (token_flow, security scanner, docker adapter, exchange_flow,
  subprocess adapter, token_unlock, poller `_process_height`, CallBudget bulk) —
  all mechanical "split a long method into helpers" / bulk-query changes, each on a
  DIFFERENT file → no inter-conflicts, behavior-preserving by intent.
- **6 A002 features** — options-IV (Deribit), Google Fact Check API, translation
  (DeepL/Google/Libre), async healthcheck fix, regex-compile perf, N+1 narrative
  load fix — each on a different file.
- **7 A002 test-only** — coverage for `_direction_of`, `_platt_scale`,
  `coordination_score`, `_price_at`, `_assess_risk_factors`, `_detect_regime`,
  `predict_asset` e2e.
- **SKIPPED 2**: `implement-options-iv-fetching` (competing loser — 3 API calls +
  bare except vs the chosen `fix-options-iv-fetching`'s 1 call + precise handling)
  and `test-improvement-direction-of` (redundant 1-test dupe of the 4-test
  `add-test-predict-direction-of`).
- **empty**: `jules.ai` (0 commits) — to be deleted.

### How they were merged

`git cherry-pick` per branch (preserves Jules authorship). The 8 A001 and 6 A002
features cherry-picked cleanly (distinct files). The 7 A002 tests were where the
conflicts lived — four append to `test_impact.py` and two to `test_verification.py`
— resolved by keeping every added test function + its `__main__` call and merging
the shared `from ...predict import ...` line into one. Also **fixed one weak
merged test**: `test_fact_check.py` hit Google's live API with a fake key and had
no assertions → rewrote it offline (disabled-without-key returns [] with no
network, enabled flag, singleton) in a follow-up commit.

### Verified by execution (baselines first, then after merge)

- A001: baseline **1846 passed / 1 skipped** → after 8 refactors **1846 passed / 1
  skipped** (identical — behavior preserved).
- A002 pytest: baseline **42 passed** → after all 13 A002 branches **55 passed**.
- Ran the check()-style A002 suites as scripts to confirm real pass/fail (pytest
  only sees "did not raise"): `test_impact.py` **63 passed / 0 failed**,
  `test_verification.py` **45 passed / 0 failed**, `test_predict.py` 4 passed.

### Caveat flagged (not blocking)

fact-check / options-IV / translation each add a **blocking `urllib`** call that,
if invoked from an async path, would stall the event loop — the healthcheck branch
merged here shows the right fix (`asyncio.to_thread`); wrapping the others the same
way is a good follow-up.

### Next session should start at

22 commits (21 branches + the fact-check test fix) are local → push. Delete the
empty `jules.ai`. The 21 merged source branches and the 2 skipped ones
(`implement-options-iv-fetching`, `test-improvement-direction-of`) can be deleted
from origin once the operator confirms. All Jules branches will then be resolved.

---

## Session 2026-09-27 — dashboard frontend rebuilt from zero · page 1: `026` (home)

### Goal for this session

Operator deleted the old basic Vite scaffold (untracked, never committed) and asked for
the operator console to be rebuilt from zero, **page by page**, starting with the home
page. Design brief agreed in chat: dark premium, 3D animation, scroll effects, 3D icons,
pixel font, "agentic architecture" backdrop; 8 pages named in the project's own
vocabulary (`026`, `correlation`, `news.intelligence`, `agents`, `brain`, `orchestrator`,
`sentinel`, `trace`). UX rules taken from Anthropic's agent-building/tool-writing posts,
Microsoft HAX and Google PAIR: no black boxes, human-readable names, maturity/confidence
always visible, "cannot be determined" is a shown state.

### What was built (`dashboard/frontend/`, all BUILD-NEW)

- **Stack:** Next.js 16.3 (App Router, Turbopack) per `docs/STACK.md` (not Vite, which the
  old scaffold used) · Tailwind v4 · three + @react-three/fiber · motion · yaml.
- `lib/fleet.ts` — server-only loader: reads `config/agents/registry.yaml` + every
  `agents/*/agent.yaml` **per request** (`force-dynamic`). Unregistered agent dirs show
  as `planned`. Verified by execution against the real repo: 20 agents, 7 registered,
  20 detectors, **0 validated**, 2 kernel-wired (A002, A015), 1 execution-enabled (T01),
  6 distinct tools.
- `app/page.tsx` + components — hero with a WebGL fleet constellation (orchestrator voxel
  core, sentinel geodesic shell, registered agents inner ring, planned outer ring; **bus
  pulses only on kernel-wired agents**, orange ring on T01 = execution-gated; hover a node
  → real manifest card, orbits pause while inspecting), six laws with CSS-3D voxel icons,
  sticky-scroll 8-stage pipeline (isometric stack), fleet snapshot (6 stat tiles + all 20
  agents), correlation example (labelled "illustrative — not live data"), footer.
- Design system in `app/globals.css`: build maturity = ordinal one-hue ramp (validated
  with the dataviz ordinal check on the dark surface); status colors reserved for real
  states with icon + label (e.g. "0 validated — none may alert until backtested").
- `.claude/launch.json` (MINOR-FIX): old `hub-frontend` Vite config (port 5173) →
  `dashboard` on port 3000. `public/fonts/FONTS.md` (MINOR-FIX): documents the current
  Silkscreen fallback for Pixel Code.

### Verified by execution

- `tsc --noEmit` clean; `next build` clean (after fixing a Turbopack tracing warning —
  `process.cwd()/../..` made the tracer pull the whole repo into the server bundle).
- In the browser: hero renders, scene/text don't overlap at 1024 and 1280 px, node hover
  shows the right agent (T02: "4 tools · 1 detector · trust 1"), no horizontal overflow at
  375 px, all 20 fleet tiles + real stats render.
- **Bug found by verification and fixed:** `.frame` was unlayered CSS, so its
  `position: relative` / `border` silently beat Tailwind utilities — the hover card
  rendered in page flow instead of top-right, planned tiles lost their dashed border.
  Moved into `@layer components`.

### Self-critique

- **Untested visually:** the sticky-pipeline stage stepping and the scroll reveals — the
  browser pane stopped drawing frames (`requestAnimationFrame` never fired), so motion's
  scroll tracking could not be observed. Logic is standard `useScroll` → `floor(p × 8)`.
- **Fragile:** the hero layout tuning (scene offset 0.27 × viewport width, ring radii)
  was checked at 1024/1280 px only, not ultra-wide.
- **Assumed:** stage descriptions in the pipeline paraphrase AGENTS.md / A001 docs; the
  correlation card uses AGENTS.md §4's hypothetical `DET-EXPLOIT-02` (not a real A001
  detector) — hence the "illustrative" label.
- No tests for `lib/fleet.ts` beyond the one-off execution check.

### Open questions for the operator

1. Pixel Code font: download the OFL release into `public/fonts/` (needs your OK), or
   keep Silkscreen?
2. Should the dashboard ever be served beyond localhost? `lib/fleet.ts` reads repo files
   directly — fine locally, but a hosted build needs the backend API instead.

### Next session should start at

Page 2 — `correlation` (the fleet network graph, full 3D). The loader in `lib/fleet.ts`
and the `HeroScene` building blocks are reusable there. Nothing committed yet.

**Addendum 2026-09-28:** open question 1 resolved — operator approved Pixel Code. Added
`public/fonts/PixelCode.woff2` (v2.2 Regular, 26 KB, OFL-1.1, from
github.com/qwerasd205/PixelCode) + `PixelCode-OFL.txt`; loaded via `next/font/local`;
Silkscreen fallback removed. Verified: served HTML preloads PixelCode, no Silkscreen,
`tsc` clean, hero renders in Pixel Code.

---

## Session 2026-09-28 — dashboard page 2: `narratives` + A002 topic categories

### Goal for this session

Operator renamed/re-scoped page 2: the planned `correlation` (fleet graph) and
`news.intelligence` pages merge into **one news page, `narratives`**, categorising A002's
news **both** by verdict (rumor/fake/real) and by topic (operator chose "both").

### Audit findings (before building)

- A002's live DB `a002.db` was **empty** (mtime 2026-09-15; BUILD_LOG 2026-09-07 had
  recorded 447 items in it). The same 447 items / 107 entities / 234 narratives sat in the
  legacy `a02.db` (2026-08-11). Neither file is git-tracked. Root cause not proven — likely
  something re-created `a002.db` empty around the 2026-09-15 renumbering.
- Topic category was **never persisted**: `classify_category()` only ran on demand in the
  impact path (5 `impact_events` rows).

### What changed

- **A002 (MINOR-FIX, operator-approved):** `Narrative.category` (None = never classified);
  the engine sets it with A002's own `classify_category()` each cycle;
  `Storage` migrates a nullable `category` column and writes it on insert/update.
  Regression checks added to `tests/test_narrative.py` (every narrative categorised,
  BTC-ETF story → `etf`, category persisted).
- **A002 data correction:** backed up the empty file as `a002.db.empty-backup-2026-09-28`,
  copied `a02.db` → `a002.db` (legacy file untouched), migrated, backfilled 234 categories
  with A002's classifier, then ran a live `scan` (144 fetched, 143 stored) → 590 items,
  362 narratives, **0 uncategorised**.
- **Dashboard (BUILD-NEW):** `/narratives` — `lib/narratives.ts` (read-only `node:sqlite`,
  http(s)-only source URLs, 6 sources per claim), `lib/verdict.ts`, `NarrativeCity` (3D
  towers: one per topic, one cube per narrative, stacked real→fake; hover = claim, click =
  topic filter; tallest tower centred), `NarrativesView` (verdict scale grouped
  real-leaning / rumor / fake-leaning with all 7 levels incl. zeros, topic chips, search,
  sort, evidence drawer with source tier/outlet/stance). Header shows scan freshness
  (warns > 24 h) and A002's detector maturity read live from its manifest.
  Nav/Footer moved to `components/Nav.tsx` with a current-page state; nav is now
  026 · narratives · agents · brain · orchestrator · sentinel · trace.
  `@types/node` 20 → 24 (runtime is Node 24; needed for `node:sqlite` types).
- **Palette:** verdict scale is diverging blue ↔ orange with a gray midpoint. Each side
  passes the dataviz ordinal check on `#0c0e12`; neutral `#454a52` clears ΔE 15 against
  both neighbours but is < 3:1, so it always ships with a label; "disputed" = same gray +
  hatch texture.

### Verified by execution

- A002: test_narrative 33 → **36 pass**; pytest **55**; core 38, verification 45, impact
  63, learning 35, phase6 31, phase7 13 — all 0 failed (unchanged).
- Dashboard: `tsc` clean, `next build` clean. In the browser: 362 narratives render;
  verdict filter (likely false → 4), topic filter (hack → 10, all hack stories), search
  (`BTC` → 10), sort by coordination (49, 49, 40), evidence drawer, external links carry
  `noopener`, 3D hover shows the real claim and a click filters that topic; 0 horizontal
  overflow at 375 px; home page still renders with the new nav.

### Self-critique

- **Classifier quality is the weak link, and it is not validated:** 283 of 362 narratives
  land in `general`; e.g. an "Inflationary effects of … war" story is `general`, not
  `macro`, because the rule needs the exact word `inflation`. The page says the topic
  comes from an unvalidated classifier, but the numbers should not be over-read.
- **Architecture shortcut:** the dashboard reads A002's SQLite directly instead of going
  through the bus / a backend API (STACK.md's BFF). Read-only and local, but it bypasses
  the sentinel's read logging.
- The `a002.db` data loss was repaired, not explained.
- Scroll reveals still not observable in the pane (no rAF) — as on page 1.

### Open questions for the operator

1. Improve A002's topic classifier (e.g. word-stem rules, real labelled data) before
   anyone trusts the topic split?
2. Keep `a02.db` + `a002.db.empty-backup-2026-09-28`, or delete them now that `a002.db`
   holds everything?
3. Should the dashboard get a real backend API next, so reads go through the bus?

### Next session should start at

Page 3 — whichever the operator names next (`agents` is the natural one: full tools +
detectors per agent, which `lib/fleet.ts` already loads). Nothing committed yet.

---

## Session 2026-09-28 (cont.) — dashboard page 3: `agents`

### Goal

Operator deferred deployment (open question: which host — "antidploy" not identified; a
snapshot deploy was proposed because the pages read local files and A002's gitignored DB)
and asked for the `agents` page, with an animation **controlled by the mouse**.

### What was built (all BUILD-NEW unless noted)

- `lib/fleet.ts` (MINOR-FIX, extended): full manifest contract per agent — role, version,
  model tier/fallback/temperature/note, memory reads/writes, `requires_approval`,
  invariants, charter lines, detectors with ceiling + note, registry origin, source path;
  planned agents get their README meta line + first mission paragraph.
- `components/AgentModel.tsx` — the selected agent as a 3D tower of its 8 pipeline layers;
  tools orbit the *skills* layer, detectors the *intelligence* layer (hollow = implemented /
  muted, solid = validated), base rings = trust level, orange ring = execution-gated.
  Controls: drag to spin (flick inertia; window listeners so R3F hover/click still work),
  `touch-action: pan-y` (vertical swipe scrolls the page, horizontal drag spins),
  Ctrl/⌘ + wheel or trackpad pinch to zoom (plain wheel keeps scrolling and shows a hint),
  − / + / reset buttons, double-click reset, idle auto-spin after 4 s, hover pauses the
  orbit so the part stays under the cursor, assembly animation on every agent switch.
- `components/AgentsView.tsx` — roster (vertical on desktop, horizontal strips on mobile),
  stage, and the contract: facts (trust meaning per AGENTS.md §6, kernel-wired,
  runtime-verified, invariants, model), tools (access derived from the tool verb — labelled
  as derived), detectors (maturity with icon + label, ceiling, note), memory namespaces,
  approvals, charter, provenance. Picking a part in 3D opens an in-stage fact card
  ("See in contract ↓" scrolls on request); hovering a table row lights the part in 3D.
  Selection lives in `?id=` (shareable; unknown ids fall back to the first agent).
- `app/agents/page.tsx`; nav `agents` live; home fleet tiles and hero nodes now open
  `/agents?id=…`.

### Verified by execution

`tsc` + `next build` clean (`/agents` dynamic). Browser: real mouse drag rotates, `+`
zooms, reset returns; detector click → card "DET-EXCHANGE-01 · implemented — muted ·
ceiling 0.60" with no page jump and the table row highlighted; roster switch updates URL
and closes the card; T01 shows the execution ring, approvals `real_trading · order.place ·
store.delete` and "no typed tools"; planned A011/A016 show their README spec; `?id=<script>`
falls back safely; hero node click → `/agents?id=T02`.
**Bug found and fixed:** the mobile roster strip widened the page to 1500 px (an implicit
grid column sized to its 2752 px content) — fixed with `grid-cols-1` (`minmax(0,1fr)`);
the selected agent is scrolled into the strip horizontally without moving the page.

### Self-critique

- Tool "access" (read/write/call) is inferred from the tool name's verb, not declared in
  any manifest — labelled as derived, but it is an interpretation.
- Ctrl+wheel zoom and pinch were not exercised with a real trackpad here; wheel zoom logic
  is untested beyond code review. Idle spin and inertia were only seen, not measured.
- The 3D pipeline tower shows all 8 layers for every registered agent — it does **not**
  mean each agent has built all 8 layers (A001's own docs say several are empty).

### Next session should start at

Deployment decision (host + snapshot approach) or page 4 (`brain`, `orchestrator`,
`sentinel`, `trace`) — operator's call. Nothing committed yet.

---

## Session 2026-09-28 (cont.) — dashboard page 4: `sentinel`

### Audit (before building)

- `security/sentinel` is real: `scan --json` runs 6 checks per registered agent
  (manifest, trust, execution, secrets, registry, deviation) → PASS/HOLD/FAIL; the runtime
  gate `check_action` returns allow/hold/deny and is called by `orchestrator/event_bus/bus.py`.
- Current scan: **all 7 PASS**, but not all PASSes are evidence: T01's execution check is an
  **exemption** ("execution_enabled=true; gate not asserted" — its order path is not
  scanned), A006's execution check scanned 0 files (no code), and the deviation check
  scanned **0 files for 6 of 7 agents** (their output code is not under the configured
  `output_dirs`).
- **There is no approval queue**: a held action is returned to the sender and traced in
  memory (`gate_hold`); nothing persists it.

### What was built (BUILD-NEW unless noted)

- `lib/sentinel.ts` — runs the sentinel's own CLI (`execFile`, no shell, fixed args) with a
  result cache and one-scan-at-a-time; reads the policy YAML; reads `EXECUTION_KINDS` from
  `gate.py`; asks the real `check_action` via a stdin JSON call (manifest path resolved from
  the registry server-side, never from the client).
- Route handlers `app/sentinel/scan` (POST, no input) and `app/sentinel/gate` (POST; agent
  must be registered, tool must match `^[a-z][a-z0-9_.]{0,63}$`, kind must be read/write or an
  execution kind). Route handlers, not server actions, so an 8–40 s scan does not block
  gate asks (Next dispatches server actions sequentially per client).
- `components/SentinelView.tsx` — status strip, "Ask the gate" simulator with history, the
  7 × 6 scan matrix (exempt / 0-file PASSes shown as **∅** with a warning line, expandable
  per-agent evidence), policy cards, trust ladder (effective trust from the scan), and an
  honest "approval queue: not built" panel.
- `components/SentinelDome.tsx` — 3D dome: agents coloured by scan verdict inside a geodesic
  shell (the gate), the bus at the centre; each gate answer animates a packet — allow crosses
  the shell, hold parks and pulses on it, deny falls back.
- `components/Spin.tsx` (REFACTOR) — the drag/zoom/reset controls extracted from
  `AgentModel` so both 3D stages share one implementation; `AgentModel` now uses it.

### Verified by execution

- Gate endpoint vs the real gate: A002 `brain.write` → allow; `external.post` → hold; any
  execution kind → deny; undeclared tool → deny; T01 `order.place`/`order` → deny (the bus
  gate denies all orders — T01 trades through its own internal path); hostile inputs
  (unregistered agent, `x; rm -rf /` as a tool, unknown kind) → 400.
- UI: auto-scan on first visit renders the matrix and the ∅ warning ("1 exemption, 7 PASS
  looked at 0 files"); simulator HOLD / DENY / ALLOW with reasons + history; a green packet
  seen in flight; fresh-tab loads of `/sentinel` and `/agents` log **no console errors**
  (earlier hydration warnings were test artifacts: an injected `scroll-behavior` style and a
  hot edit). `tsc` + `next build` clean after silencing a second whole-repo tracing warning
  (`execFile` `cwd`).

### Self-critique

- `passKind` decides "exempt" by matching the sentinel's summary text ("not asserted") — if
  that wording changes, the marker silently disappears. A structured flag from the sentinel
  would be better.
- The dev server listens on all interfaces (Next prints a LAN URL), so anyone on the local
  network can trigger a scan or a gate ask. Both are read-only and input-checked, but the
  console should bind to localhost or require auth before it grows write actions.
- Scan timing varies a lot (9 s from the CLI, 13–37 s under the dev server on F:).
- Packet animation verified from one screenshot only (the pane rarely runs rAF).

### Open questions for the operator

1. Should the sentinel's deviation check be pointed at where output code actually lives
   (6 agents scan 0 files today)? That is a security-module change — operator's call.
2. Should T01's execution path get a real sentinel assertion instead of an exemption?
3. Bind the dashboard to localhost (`next dev -H 127.0.0.1`) now?

### Next session should start at

Remaining pages (`brain`, `orchestrator`, `trace`) or deployment. Nothing committed yet.

---

## Session 2026-09-28 (cont.) — dashboard page 5: `trace`

### Audit

`orchestrator/event_bus/trace.py` keeps an **in-memory** `TraceLog` only — no file, no
`logs/`, and no live kernel loop sends traffic. So there is no bus history to show. The
only composition root is `bootstrap.wire.build_bus()` (A001 + A002 read-only adapters,
real manifests, real sentinel gate); A015's kernel adapter is registered separately via
`orchestrator.adapters.a015.register`. T01, T02, A006, A007 have no bus handler.

### What was built (BUILD-NEW)

- `dashboard/backend/trace_round.py` — first file in `dashboard/backend`: runs one round of
  messages through `build_bus()` + A015's kernel adapter (no brain handle → nothing
  written), returns every `Response` and the bus's own trace entries; big payloads truncated.
- `lib/trace.ts` + `app/trace/run/route.ts` — validates each message against the registry
  (agent registered, snake_case op, budget 0–100, action tool/kind against the gate's
  kinds, ≤ 12 messages) and **rebuilds the bus payload server-side**: adapters read other
  payload keys (A015 reads `event_log_dir` → arbitrary JSON reads), so a client payload never
  reaches the bus. `run()` in `lib/sentinel.ts` is now shared and forces UTF-8 stdout.
- `components/TraceView.tsx` — honest "no history, you are the traffic" note, a round
  composer (to / type / op / optional declared action / exhausted budget), a one-click
  sample round that takes one message down every path, and a trace log per round with a
  per-message replay of the bus's own entries (`send → gate_hold`, `+ms`) and the raw
  message/response JSON.
- `components/BusFlight.tsx` — 3D replay (shared `Spin` controls): orchestrator → sentinel
  gate ring → agent lanes; ok returns home, held parks at the gate, denied bounces, degraded
  dies after the gate (budget), no_handler fizzles before the gate (bus order: handler check
  first); click a lane to address that agent.
- `lib/status.ts` (REFACTOR) — sentinel/gate/bus colour maps moved out of the 3D files, so
  `SentinelView` and `TraceView` no longer pull three.js into their main bundle.

### Verified by execution

- Endpoint: sample round → ok ×3 (A001 detectors, A002 stats 590 items, A015 0 events),
  held (external.post), denied (trade), no_handler (A007), degraded (budget 0), 14 trace
  entries; a smuggled `payload.event_log_dir` was dropped (bus got `{intent, limit}` only);
  unregistered agent / injected op / negative budget / unknown kind / empty / non-JSON → 400.
- UI: sample round renders 7 rows with reasons + trace ids; row expand shows
  `send → gate_hold`; composed round (A001 health → ok 3.4 s, T01 → no handler); 3D replay
  seen with a green packet crossing the gate and a grey one fizzling. `tsc` + `next build`
  clean.
- **Found, not caused:** `tests/test_architecture.py` has 1 failure —
  `orchestrator/adapters/a002.py -> agents` (committed in d36247d). 9 other architecture/bus
  tests pass. Left for the operator (layering decision); flagged as a separate task.

### Self-critique

- `BUS_OPS` in `lib/trace.ts` mirrors the Python adapters by hand (UX only — adapters still
  reject unknown ops), so it can drift.
- The page runs real adapter code (A001's IntelligenceService, A002's `Storage.init()`
  schema-ensure) — read-only by construction, but every round costs 1–4 s of Python.
- Rounds live only in the browser tab; a real persisted trace needs the kernel loop (SP-4).

### Next session should start at

`brain` or `orchestrator` page, deployment, or the architecture-test fix. Nothing committed yet.

---

## Session 2026-09-28 (cont.) — dashboard page 6: `orchestrator`

### Audit

`orchestrator/core`, `router`, `scheduler`, `workflows`, `memory` hold **0 bytes** of code;
only `event_bus/` (bus, message, trace) and `adapters/` (a002, a015) exist.
`config/models/models.yaml` is **empty** — no tier→model routing — and there is no
platform-level LLM client. A "chat with the orchestrator" cannot be honest today: there is
no planner to answer, and adding one means an LLM + API key (a secrets boundary →
operator decision, AGENTS.md §9).

### What was built (BUILD-NEW)

- `components/OrchestratorConsole.tsx` — a Pixel Code command console that routes by hand
  over what exists: `<ID> <op>` → `/trace/run` (real bus), `gate <ID> <tool> <kind>` →
  `/sentinel/gate`, `scan` → `/sentinel/scan`, `agents`, `<ID>` (its ops), `open <page>`,
  `clear`, `help`; ↑/↓ history, Tab completion, a trailing `<GO>` accepted (the operator's
  Bloomberg idea); payloads expandable.
- `lib/orchestrator.ts` — measures `orchestrator/` per module (source files, bytes, test
  files) and the model-routing file size, live from disk.
- `components/OrchestratorCore.tsx` + `OrchestratorAnatomy.tsx` — 3D module anatomy on the
  shared `Spin` controls: built modules solid and sized by code (log scale) with packets,
  empty ones wireframe; click a module for its files.
- `app/orchestrator/page.tsx` — capability table (plan / route / fuse / gate / budget /
  trace / schedule, each with its evidence path), anatomy, model-tier requests vs the empty
  routing file. Nav `orchestrator` live.

### Verified by execution

Page data: Plan not built, Route partial, Fuse not built, Gate + Budget built, Trace partial;
modules `adapters` 3 files 7.9 KB, `event_bus` 4 files 6.4 KB, five empty; tiers
reasoning-heavy × 5 (A001 A002 A006 A007 T02), no LLM × 2 (A015 T01). Console: help,
agents, `A001` op list, `T01` → no handler, Tab (`A0` lists, `A01` → `A015`), unknown
command, `A002 stats` → ok 692 ms, `gate A002 external.post write` → hold, `A007 health` →
no_handler, `A001 detectors <GO>` → ok, ↑ history. 3D anatomy rendered; module drill-down
lists `event_bus` files. `tsc` + `next build` clean.

### Self-critique

- The capability table's "built / partial" for gate, budget and trace is hand-judged from
  code I read (with evidence paths), not measured.
- Console `open` uses client navigation; `scan` from the console waits for the full scan.

### Open question for the operator

Should the orchestrator get a real planner (LLM-backed chat)? It needs a model choice,
`config/models/models.yaml`, and an API key kept out of the repo — your call.

### Next session should start at

`brain` page (last one), deployment, or the architecture-test fix. Nothing committed yet.

---

## Session 2026-09-28 (cont.) — dashboard page 7: `brain` (all pages built)

### Audit

`brain/store.py` (sqlite3, versioned writes, logged reads) and `brain/access.py`
(`AgentBrainView`, deny outside `memory.reads/writes`) are real and tested, but **no code
outside tests constructs a persistent `Brain(<path>)`** — every brain is `:memory:`, so the
shared brain holds **no records**. `brain/prompts/system.md` is empty. No librarian, no
embeddings/RAG yet.

### What was built (BUILD-NEW)

- `dashboard/backend/brain_check.py` — runs `AgentBrainView` on a throwaway in-memory
  `Brain()`: allowed writes are made twice (versions 1 → 2 + history), allowed reads show
  the read log entry, violations return `NamespaceDenied`'s message.
- `lib/brain.ts` — memory-contract map from the manifests (`projects.*` shown as
  `projects/*`), a small scan of platform code for `Brain(<path>)` (persistence wired or
  not), the system-prompt size; `app/brain/check/route.ts` validates agent (registry),
  op, and namespace (`NAMESPACE_RE` mirrors `valid_namespace`); the manifest path comes
  from the registry, never the request.
- `components/BrainMap.tsx` — 3D contract: namespaces inner ring (sized by readers,
  hollow when nobody writes them), agents outer ring; write edges carry packets agent →
  namespace, read edges namespace → agent; click to focus. `components/BrainView.tsx` —
  focus panel with derived insights, access matrix (hover-linked to the 3D), "Ask the
  brain" checker. `app/brain/page.tsx` — adds the build-status table.
- `components/Nav.tsx` (MINOR-FIX) — every page is live, so the disabled "soon" link
  branch was deleted.

### Verified by execution

Checker vs real code: A002 write news → allowed (v1 → v2), write chain → denied, read
entities → allowed + logged, write projects/x → allowed; A001 write global → denied; T01
read global → denied; `../../etc` namespace, unknown op, unregistered agent → 400; a
smuggled `manifest` path is ignored. UI: the three checks render with their explanations;
the 3D map renders (global/entities hollow, T01 dark). `tsc` + `next build` clean after a
third whole-repo tracing warning (`lib/brain.ts` dynamic `path.join`) was silenced.

### Findings worth the operator's attention

- **global and entities are read by 6 agents and written by none** (AGENTS.md gives them
  to the librarian, which is not built) — they will stay empty.
- **Only `projects/*` lets one agent's write reach another agent's read.** Every agent's own
  namespace (chain, news, macro, public_record, markets, market) is read by nobody else, so
  cross-agent correlation through the brain has no path today except project spaces.
- **A first version of the insight panel was wrong** ("shared: none" — it ignored
  namespaces every agent both reads and writes). Caught on review, fixed before hand-off.

### Self-critique

- The persistence check scans five platform directories for `Brain(<non-empty args>)`; a
  brain built elsewhere (e.g. inside an agent) would be missed.
- "Built / not built" for the librarian and embeddings is hand-stated with evidence.

### Next session should start at

Deployment (host + snapshot), the architecture-test fix (task chip raised), or commit the
dashboard work. **Nothing is committed yet** — the whole dashboard is untracked.

---

## Session 2026-09-29 — live data supervisor + A002 event detection

### Goal (operator)

Make the dashboard live: A001 rescan every 30 min, A002 every 2 hours; detect
upcoming scheduled events in the news and, at each event time, rescan **both**
agents twice 5 min apart; no need for the PC to stay on — on every power-on it
should start the rescans step by step. Also gave the operator local launchers
(`start-026.vbs` dashboard+T01, `start-live.vbs` supervisor, `stop-026.bat`).

### What was built

- **A002 event extraction (BUILD-NEW):** `intelligence/events.py` — best-effort
  parser that returns a future scheduled event only when an explicit date/time
  (ISO, "Month DD", "DD Month", weekday, "at 2pm/14:00") resolves inside a
  14-day horizon **and** a scheduling keyword sits in the same sentence. Uses
  `dateutil` (already installed). `tests/test_events_snapshot.py` — 10 checks (ISO, month
  name, weekday→next occurrence, past/beyond-horizon/vague rejected). New CLI
  `events` command prints upcoming events as JSON from recent items.
  Real data: 590 items → 2 real upcoming events (a CPI report; one loose weekday
  match — the stated ceiling). A002 pytest still 55 passed; doctor OK.
- **Supervisor (BUILD-NEW):** `live/supervisor.py` — runs the agents' own CLIs on
  schedule (A001 `cli.main ingest` from its own dir to satisfy its bare
  `interfaces`/`cli` imports; A002 `scan`), fires both twice per detected event,
  persists `live/state.json`, logs to `live/supervisor.log`, survives any error in
  the loop, and does a step-by-step refresh at launch. `live/test_supervisor.py` —
  10 checks (`_due`, event fires both agents, 5-min second run, missed-event skip).
- **Launchers:** `start-live.vbs` (hidden), `stop-026.bat` extended to also stop
  the supervisor by command line; `live/README.md` documents startup-folder
  auto-run and tuning. `.gitignore` gains `live/state.json`.

### Verified by execution

Ran the supervisor for real (twice): A002 scan exit 0 (live news, events
watch-listed), A001 ingest exit 0. Both test suites green.

### Tuning decision + honest ceiling

A001 token ingest is ~600 logs/block and far too slow on a free Alchemy key —
50 blocks+tokens did not finish in 3.5 min. Set the live loop to **60 blocks,
no tokens** (~100 s, finishes): keeps blocks/transactions/chain fresh, but
**exchange-flow (token) data refreshes only on a manual token ingest**, and A001
still lags Ethereum's head on a free key. Both are tunable constants at the top of
`supervisor.py`. Told the operator plainly.

### Self-critique

- Event extraction is heuristic (weekday matches like "announced on Thursday" can
  push a past reference to next Thursday). Fine for a watch list, not truth.
- The supervisor is a single local process; if a run hangs past its subprocess
  timeout it is killed, but a wedged agent could still delay a cycle.
- A001 head-lag on a free RPC key is a real limitation, not yet solved.

### Next session should start at

Commit + push this (touches A002 agent code + adds `live/`), then deployment or
the A001 detector reconciliation. Not committed yet.

---

## Session 2026-09-28 (cont.) — dashboard pages 8–9: `onchain` (A001) and `desk` (T01)

### Goal

Operator asked for two more pages, built one by one with full data integration: A001's
blockchain data (named `onchain`) and T01 trading (named `desk`). Desk scope chosen by the
operator: full paper control + live data + a real-mode switch; no manual order ticket
(T01 has no manual order path — a new one would have to be the gate first, ADR-0002).

### `onchain` (BUILD-NEW)

- `dashboard/backend/onchain_snapshot.py` — A001's own IntelligenceService through the bus
  adapter (health, coverage, flows, detectors, chains, metrics); `lib/onchain.ts` — cached
  snapshot (60 s, single flight) + read-only `a001.db` queries (blocks, BigInt-exact values,
  top transfers with labels, token activity, selective-capture gap).
- `components/ChainHelix.tsx` (3D, shared Spin controls): the 82 stored blocks in order on a
  helix, height = tx count, coloured by capture state; click a block for its largest
  transfers. `OnchainView.tsx` — stage, block panel, exchange-flow butterfly chart,
  Etherscan links only for validated hashes/addresses. `app/onchain/page.tsx` — stats,
  coverage, flows, largest transfers, tokens, detectors (code vs manifest), chain registry.
- **Wrong reading caught by checking the data:** "unfetched" blocks were first labelled
  "header only". The data says otherwise — their 11,286 transactions are stored; only the
  token-transfer logs are missing (0 token transfers). Labels and the flow caveat were
  rewritten; the real flow gap is the 5 selective blocks (84 of 1,601 transactions kept).

### `desk` (BUILD-NEW)

- `lib/t01.ts` + `app/desk/t01/route.ts` — a server proxy to T01's FastAPI (T01 rejects
  cross-origin browser POSTs and unknown Host headers). Reads and controls are an explicit
  allowlist (no passthrough); symbol/timeframe validated; `real-enable` also requires the
  typed phrase `ENABLE REAL MONEY` server-side. T01's own gate (accuracy ≥ 70 % over ≥ 50
  paper trades + Binance credentials) still decides.
- `components/CandleScape.tsx` (3D candles, volume, last-price line, paper-trade entry/exit
  markers; up/down in blue/orange, labelled) and `DeskView.tsx` (5 s snapshot poll, 15 s
  market poll, pauses when the tab is hidden): status strip, controls (symbol/timeframe,
  start/stop, emergency stop/resume, paper reset with confirm), order book, paper
  performance + equity curve, gate gauges, positions/trades (paper/real), signal factors,
  bot activity, and the real-mode dialog. A "T01 not running" state shows the start command.
- `.claude/launch.json` (MINOR-FIX) — added a `t01` entry; `tsconfig.json` target
  ES2017 → ES2020 (BigInt literals).

### Verified by execution

- Onchain: A001 service answered all six ops; totals 1,197.4 ETH deposited / 1,002.6 ETH
  withdrawn / net +194.8; coverage limitation shown verbatim; block click opens #25,723,789
  with its top transfers; 3D rendered.
- Desk (T01 started locally, paper only — **no Binance credentials anywhere, `real_enabled`
  unset**): snapshot live (BTC/USDT 1m ~83.4k, HOLD), 120 candles, 12/12 book levels, 400
  symbols; select → emergency-stop → resume → start → select back all worked and state was
  restored; guards: real-enable without the phrase → 400, injected symbol / bad timeframe /
  unknown op → 400; T01 stopped → 503 + start command in the UI. Real-mode dialog: button
  stays disabled for empty / wrong-case / partial phrase; cancel leaves `real_enabled` false.
  **Not tested on purpose:** submitting the phrase to T01 (enabling real money is the
  operator's act, even when T01 would refuse).
- All nine pages return 200 with their headings; `tsc` + `next build` clean.

### Findings for the operator

1. **A001 code vs contract:** its registry calls DET-WHALE/DORMANT/ANOMALY/EXCHANGE
   `validated` (ceiling 1.0, may alert); `agent.yaml` says `implemented` (0.60); and
   DET-EXPLOIT-02 is in the code but not in the manifest. One side is wrong — reconcile.
2. **A001 wording bug:** `skills/exchange_flow/flow.py:224` reports "across 59 hour(s)" by
   counting exchange-hour rows; the window is 16 minutes. The page builds its sentence from
   structured fields instead; the agent code was not touched.
3. **T01's real orders bypass the sentinel** — the desk says so in the gate panel and dialog.

### Self-critique

- T01's credentials state is not exposed by its API, so the gate panel can only say
  "checked by T01 when you enable".
- The desk polls; T01's WebSocket rejects the dashboard's origin, so updates lag by up to 5 s.
- Candle markers place a trade on the candle whose interval contains its timestamp; trades
  older than the 120-candle window are not drawn.

### Next session should start at

Commit the dashboard (all untracked), deployment, the architecture-test fix, or the A001
reconciliation above — operator's call.

---

## 2026-10-27 · T03 post-merge integration: $009-scalper dry-run, T01 bridge wiring, backtest results, testnet key docs

**Session goal:** complete the 4 items listed as pending after the T03 merge (e4190ca).

### What was done

#### 1 · T01 bridge wiring (T01 ← T03 consensus soft-veto) — DONE
- `agents/T01_Smart_Binance_Intelligence/backend/config.py` — added `T03_ENABLED`, `T03_SYMBOL`, `T03_TIMEFRAME` knobs (MINOR-FIX)
- `agents/T01_Smart_Binance_Intelligence/backend/strategy/engine.py` — added `_t03_root()`, `_t03_consensus()` helpers; modified `decide()` with T03 soft-veto: if T03 direction is opposite AND strength ≥ 0.75, signal is overridden to hold; otherwise T03 note appended to `details`; fails silently if T03 unavailable (MINOR-FIX)
- `agents/T01_Smart_Binance_Intelligence/.env.example` — added T03 integration block (MINOR-FIX)
- No T01 compile-time dependency on T03 — dynamic `sys.path` insert at runtime

#### 2 · Backtest results — all 8 strategies against BTC/USDT 1d 2023-01-01 → 2026-10-27

| Strategy       | Win rate | Total return | CAGR  | Sharpe | Max DD | Trades |
| -------------- | -------: | -----------: | ----: | -----: | -----: | -----: |
| $001-dennis    | 35.7%    | -33.6%       | -10.1%| -0.06  | -59.3% | 42     |
| $002-donchian  | 47.4%    | +53.4%       | +11.8%|  0.49  | -43.9% | 19     |
| $003-darvas    | 45.0%    | +83.9%       | +17.3%|  0.68  | -37.2% | 20     |
| $004-williams  | 37.8%    | +50.1%       | +11.2%|  0.47  | -56.8% | 156    |
| $005-seykota   | 43.8%    | +142.9%      | +26.1%|  0.87  | -34.4% | 16     |
| $006-raschke   | 54.7%    | +8.2%        |  +2.1%|  0.21  | -51.6% | 53     |
| $007-oneil     | 50.0%    | +147.4%      | +26.7%|  0.98  | -26.6% | 14     |
| $008-tudorjones| 30.8%    | +77.7%       | +16.2%|  0.62  | -40.0% | 13     |
| buy & hold BTC |   —      | +384%        |       |  1.12  |        |        |

Best strategies by Sharpe: $007-oneil (0.98) > $005-seykota (0.87) > $003-darvas (0.68)
Best by win rate: $006-raschke (54.7%) — lowest total return, high DD
**$001-dennis only loser** — negative return, will be soft-vetoed by T03 consensus when long majority = SHORT

#### 3 · $009-scalper dry-run — IN PROGRESS
- First run: downloads ~193k 5m bars + 4 MTF layers from Binance (one-time cache build)
- 5m cache (20 MB) written; 1m/15m/1h download still in progress in background
- Second run onwards: fast (cached)

#### 4 · Futures Testnet keys — documented (see below)

### Futures Testnet key setup (for operator)

1. Go to https://testnet.binancefuture.com → log in with Binance account
2. Create API key (no withdrawal permission needed; only futures testnet access)
3. Copy key + secret into `agents/T03_Strategy_Intelligence_Hub/.env`:
   ```
   BINANCE_FUTURES_TESTNET_API_KEY=<your_testnet_key>
   BINANCE_FUTURES_TESTNET_API_SECRET=<your_testnet_secret>
   ```
4. Run `python scripts/run_scalper.py '$009-scalper'` (dry-run, no flags) → should show "simulated(no keys)" → "futures_testnet" after keys are set
5. To transmit a paper order: `python scripts/run_scalper.py '$009-scalper' --arm --confirm I-CONFIRM-PAPER-ORDER`

### Self-critique

- Win rates are all below 55% on daily BTC; all below buy-and-hold Sharpe. These are raw strategy baselines — not tuned, no walk-forward, not ensemble-filtered. The T03 scanner consensus is a voting layer, not a standalone signal.
- $001-dennis should be audited or disabled — negative CAGR across a strong bull market is a signal quality problem.
- $009-scalper first run requires a multi-minute one-time download. Subsequent runs use cache.

### Open questions for operator

1. Do you want to disable/remove $001-dennis given negative performance? It pulls down T03 consensus.
2. Should backtest use `backtesting` engine instead of `vectorized` for more realistic fills?
3. Futures Testnet keys — have you set these up? $009-scalper will show mode=`simulated(no keys)` until you do.

### Next session should start at

Verify scalper dry-run output once background download completes (check logs/scalper_009-scalper.log).
Optionally: disable $001-dennis or re-tune its parameters.


---

## 2026-10-28 · Orchestration audit + Phase 0 hardening

### Goal
Audit only the orchestration, agent-to-agent connectivity and pipelines (report:
`docs/architecture/orchestration-network-audit-2026-10-28.md`), then fix the cheap, high-impact
defects ("Phase 0") test-first, one step at a time. No new architecture yet (Phase 1+).

### Corrections to earlier records (AGENTS.md section 11, rule 7: when wrong, say so)
- **2026-10-27 / commit 5d5cb61 "T03 consensus wired into T01 decide()" was wrong.** `decide()` had no
  caller; the live loop called `generate_signal` directly, so the veto never ran. Now live (below).
- **The audit's "usd budget is never spent" overstated it.** The bus already enforces usd; the
  handler that incurs a cost spends it (`message.budget.spend(usd=...)`). No handler costs money
  yet, so it is not a bug today. Pinned by a test, not changed.
- **"Supervisor died on 10-20" was imprecise.** It is launched by hand / at login, so being off is
  normal. The real gap was no signal that it was not running. Added `--status` + heartbeat.
- `registry.yaml` `kernel_wired` was wrong for A001 (false, but wired) and A015 (true, but only the
  dashboard registered it). Both now true and actually wired in `bootstrap/wire.py`.

### Changes (tags per AGENTS.md section 9)
- **MINOR-FIX** `orchestrator/event_bus/{bus,message}.py`: non-read message types must declare an
  action (deny-by-default); handler payload with `error` => failed Response; duplicate `register`
  raises; optional `timeout_s` (daemon-thread based); status `timeout`.
- **REFACTOR** adapters moved `orchestrator/adapters/` -> `bootstrap/adapters/` (a001, a002, a015);
  one payload key `intent` (legacy `op` still read); A002's two handlers merged (intents:
  narratives, sources, settings, stats). Fixes the red `test_architecture` (orchestrator imported
  `agents.*`). `bootstrap/wire.py` registers A001, A002, A015 with a 60 s handler timeout;
  `dashboard/backend/trace_round.py` no longer hand-registers A015.
- **MINOR-FIX** T01: `engine.apply_t03_veto` (BUY entries only; exits are never vetoed; asks T03
  about the traded symbol) called from `TradingBot._decide` with a 20 s cap; `decide()` removed.
  **`RealEngine.enabled` is now a property reading the DB flag** => dashboard enable/disable reaches
  the running bot. (Funds boundary: disable now takes effect immediately; enable no longer needs a
  restart. `_guard`, the accuracy gate and credential checks are untouched.)
- **REFACTOR** `live/supervisor.py`: `run()` returns success; `tick()`; backoff + jitter retry;
  OS lock (single instance); atomic state + corrupt-state set-aside; heartbeat + `--status`.
  `.gitignore` covers the new runtime files.
- **MINOR-FIX** A015: baseline on first poll, failed fetch reported (`ok`/`error`), shrink guard
  (<50% of previous), spot-only tracking, atomic snapshot write + corrupt-safe load, new
  `core/event_log.py` (**BUILD-NEW**) written *before* the snapshot advances, stable `event_id`s,
  `cli poll` exits 1 on failure.
- **MINOR-FIX** A002: RFC-822 `pubDate` parsing, secret redaction in connector errors, bounded
  retry with jitter in `http_get_sync`, WAL on `a002.db`.
- **MINOR-FIX** A007: natural-key ids (reruns no longer duplicate), `known_at` on detector output,
  live fetch raises `NotImplementedError` instead of returning `[]`.
- **data correction** AGENTS.md section 3 (T03 row), `registry.yaml`, T03 `agent.yaml` open item,
  `docs/manual/02-structure.md` (event_bus row), `live/README.md`, `PROJECT_STATE.md`.

### Verified by execution
Each fix started with a failing test (watched RED, then GREEN). Final per-suite results: platform
(orchestrator, bootstrap, brain, security, architecture, live) 97 pass / 2 fail; A002 64 (+ 7 script
suites green); A007 11; A015 37; T01 53; T03 18. Dashboard `trace_round.py` run end to end through
the real bus. The 2 failures are pre-existing (see open question 1).

### Self-critique
- **Fragile:** bus timeout leaves a timed-out handler running in its daemon thread (Python cannot
  kill it). The supervisor lock is tested on Windows only. A015's 50% shrink guard is a heuristic.
  A007's natural key collapses two genuinely identical lines. The `error` key convention means a
  handler must never use `error` for a non-failure.
- **Assumed:** spot-only is the right scope for A015 (derivative listings are no longer reported);
  a single-operator SQLite setup does not need a heavier transport yet.
- **Untested:** no live A015 poll (snapshots on disk are old and mixed-type; the first poll will
  re-baseline against spot only); no real network flake against A002's retry; the T03 veto only
  against a stubbed consensus; the supervisor loop was not started.
- **Not done (found by the audit, outside Phase 0):** T03 scalper `RiskEngine` is inert (fresh each
  step, wrong arg types), T03 cache key freezes intraday bars, A002 dedup drops copies instead of
  linking them and has a post-store clustering gap, `fetch_x_sync` passes `raw_json` to a model
  without that field, A002 `core/resilience.py` is still unused (a 12-line retry was enough),
  adapters still run DDL/`migrate` on a "read" path, A001 checkpoint can run ahead of the store.

### Open questions for the operator
1. **T03 sentinel FAIL (secrets boundary):** `HUMAN_CONFIRM_TOKEN` (`T03/core/paper/__init__.py:15`)
   trips the secrets regex; it is a public phrase, not a credential. Rename it (touches the
   order-transmission scripts) or whitelist it in `security/policies/sentinel.yaml`? Until then the
   fleet verdict is FAIL and 2 sentinel tests are red.
2. **T03 veto is on by default** (`T03_ENABLED=true`): it will now block T01 BUY entries when T03's
   SHORT majority is >= 0.75. Keep default-on, or opt-in?
3. **Real-mode enable now applies live** (no restart). That matches the documented intent; confirm.
4. **Start the supervisor?** It was not started (uses RPC quota and network).
5. Phase 1+ decisions from the audit: money gate (ADR-0002), LLM planner vs deterministic
   playbooks, bus transport (SQLite recommended).

### Next session should start at
Phase 1: the event envelope + SQLite outbox/subscription design (audit section 4), as a design
review before code. Or answer the open questions above first.


---

## 2026-10-28 (cont.) · Phase 1 design review — durable event bus (design only, nothing built)

### Goal
Design the event envelope + SQLite outbox that the audit proposed, as a reviewable document before
any code. Artifacts: `docs/superpowers/specs/2026-10-28-phase1-event-bus-design.md` (BUILD-NEW),
`docs/adr/ADR-0005-sqlite-event-bus.md` (BUILD-NEW; ADR index updated; ADR-0003 status line annotated).

### Decisions (operator, 2026-10-28)
1. Bus transport = SQLite WAL (supersedes ADR-0003's Redis line for the bus only).
2. A015 polled by the supervisor: binance, bybit, coinbase, okx, every 15 minutes.
3. Slice 2: T01 may consume A015 events at the `implemented` bar, pause-only — its read path and exact
   semantics get a separate design review (funds boundary) before any code.
4. Retention 90 days with a JSONL archive.

### Recon facts used
Redis is not installed here (no `redis-server`, no `redis` package) and needs Memurai/WSL2 on Windows
(redis.io); SQLite WAL = one writer, readers don't block, same-host only, WAL can grow with overlapping
readers (sqlite.org/wal.html); manifest check tolerates extra keys, so `produces/consumes` are additive.

### Self-critique
Design gaps found and fixed while reviewing as the builder: A015's `event_log` reports lacked the
snapshot digest/window the envelope needs (now an A015 change in the plan); no authority for
`system.*` types (platform source `SYS`); consumer retries would burn through attempts in one
supervisor tick (now `next_at` backoff); a baseline poll must not count as coverage. Everything is
untested — it is a design. No code or config changed in this entry.

### Next session should start at
Operator approves (or edits) the design document; then `superpowers:writing-plans` produces the
Slice 1 implementation plan.


---

## 2026-10-28 (cont.) · Phase 1 built — durable event bus, Slice 1 + 1b (plan: docs/superpowers/plans/2026-10-28-phase1-event-bus-slice1.md)

### Goal
Implement the approved design: A015's facts travel through a durable, evidence-labelled SQLite bus to a
persistent brain, with coverage tracking, a persisted bus trace and an approval queue. Test-first,
10 plan tasks executed inline; Slice 2 (T01 pause flag) and Slice 3 (A002 relay) deliberately not built.

### Changes (tags)
- **BUILD-NEW** `orchestrator/event_bus/envelope.py` (validator: evidence standard, maturity, UTC
  timestamps, producer authorization, size cap), `store.py` (`EventStore`: events, consume/park/backoff,
  source_health, relay_state, prune, trace, approvals), `config/events/*.yaml` (5 schemas),
  `config/bus.json`.
- **BUILD-NEW** `bootstrap/relays/a015.py`, `bootstrap/relay.py` (relay + health monitor),
  `bootstrap/consumers/librarian.py`, `bootstrap/consume.py`, `bootstrap/bus_stats.py`;
  `bootstrap/wire.py` gains `build_store`, `build_brain`, `load_bus_config`, `build_bus(store=...)`.
- **BUILD-NEW** `security/sentinel/checks/contracts.py` (+ wired in `sentinel.py`); A015 `agent.yaml`
  declares `produces`.
- **MINOR-FIX** A015: `core/poll_status.py`, enriched `event_log` reports (digest, window, markets),
  `--exchange`; `bus.py`/`trace.py`: `on_hold` hook, trace `sink`.
- **MINOR-FIX** `live/supervisor.py`: `a015` job (15 min) and `bus` job (5 min).
- **data correction** tests/test_architecture.py now covers every agent + bus-module imports;
  A015 tests auto-isolated from real `memory/`; the old supervisor script test no longer writes the real
  `live/supervisor.log`; manual, README, PROJECT_STATE, spec status.

### Verified by execution
Every task started RED, then GREEN. Final: platform (orchestrator, bootstrap, brain, security, tests,
live) 194 pass / 2 fail (the known T03 secret false-positive); A015 45, A002 64, A007 11, T01 53, T03 18;
`live/test_supervisor.py` 10. End-to-end test `tests/integration/test_event_bus_e2e.py`: fake exchange ->
`cli poll` -> relay -> bus.db -> librarian -> brain.db, rerun/replay duplicate nothing, stale monitor
fires once. Mutation check: counting a failed poll as `ok` fails 2 tests. Offline smoke of the three CLIs
against a temp database. **Not run:** a real A015 poll, the supervisor, or anything against the real
`data/` (no `data/bus` exists yet).

### Rulings
- No worktree, no commits (tree holds uncommitted work; operator has not asked).
- `build_store` lands in Task 5 (plan listed `wire.py` under Task 6) - avoids a forward dependency.
- `contracts` check carries its own tiny schema loader: `security` may not import `orchestrator`.
- `BUS_EVERY_MIN` = 5, not 1: relay+consume are two subprocesses per run and A015 only produces every 15 min.
- A bad/torn event file advances the relay mark (recorded as rejected) - a poison file must never stall it.
- Final review was a self-review (see below): the harness advises against spawning agents unprompted.

### Self-critique
- **Fragile:** one SQLite writer lock shared by relay, consumer, supervisor-launched CLIs (fine at tens of
  events/day); `EventStore()` on a brand-new DB raises `sqlite3.OperationalError`, not `StoreBusy`, if
  another process holds the write lock during schema creation; a timed-out bus handler keeps running in
  its daemon thread.
- **Assumed:** the supervisor's Python is the one that has `ccxt` (checked: 4.5.76 in the default
  interpreter); `data/` is on a local disk (not a synced folder).
- **Untested:** all live behaviour. The first real A015 poll compares against ~5-week-old snapshots, so it
  can publish a burst of events (each states its window); concurrency was tested with two processes on
  Windows, not under load.
- **Deferred minors:** `prune()` exists and is tested but nothing schedules it, so `retention_days` is
  config only; the dashboard `SentinelView` hard-codes 6 checks and does not show `contracts`; no
  dashboard page yet for events/approvals; the old `live/supervisor.log` still contains fake test lines
  written by earlier runs of the old script test.

### Open questions for the operator
1. Start the supervisor now? It will poll 4 exchanges every 15 min (network only, no keys) and start the
   bus. The first poll may publish a large burst for the gap since the snapshots were taken.
2. T03 secret false-positive (unchanged): rename `HUMAN_CONFIRM_TOKEN` or whitelist it? Fleet verdict is
   FAIL until then.
3. Slice 2 (T01 pause flag): needs its own design review (read path into T01, semantics, gate action).
4. Schedule `prune` weekly (90-day retention with archive)?

### Next session should start at
Answer the questions above; then either Slice 2's design review (T01), Slice 3 (A002 relay needs a natural
key for narratives first), or the dashboard pages for events/approvals.


---

## 2026-10-28 (cont.) · First live run of the event bus — what it found, and the fixes

The operator started the supervisor. The first real cycle (A002 -> A001 -> A015 poll -> relay -> consume)
exposed defects that no test had, all of them mine or inherited, all fixed test-first and the supervisor
restarted on the fixed code. I stopped the supervisor for the repair (killing only the processes I had
started, never `stop-026.bat`).

### What the live run showed -> what was wrong -> the fix
- **Relay timed out at 900 s having published 2285 events (~400 ms each).** `EventStore` opened and closed a
  SQLite connection per call; in WAL mode closing the last connection checkpoints and fsyncs, which is
  cheap on the C: SSD my tests used and ~400 ms on the F: drive. -> one long-lived connection per store
  (lock-guarded) + `publish_many` (one transaction per event-log file). Measured on F:: single publish
  ~390 ms -> 1 ms; 2500 events in 0.21 s. A 15-minute relay is now 1.5 s.
- **Health was recorded after the events**, so a long backlog left every source "never seen". -> health
  first.
- **The librarian delivered only 50 events per run** (2235 left pending). -> `run_once` drains batches until
  no progress (a failing handler still cannot spin the loop). Also found: a consumer that never advanced
  was invisible in `stats()`; `consume` now registers it up front.
- **Persistent brain was ~80 ms/write** (rollback journal + full fsync). -> WAL + synchronous=NORMAL for
  file-backed brains.
- **A015 detector bug (inherited from the Hermes build):** `detect_status_change` fired whenever the NEW status
  was BREAK, even if it already was (BREAK -> BREAK): 2191 of binance's 2210 STATUS_CHANGE reports were
  noise; only 19 were real TRADING -> BREAK transitions. -> detector requires a real transition; the relay
  also refuses non-transitions (so replays of the old log stay clean). `bus.db`/`brain.db` (created that
  hour by the buggy run, replayable from A015's log) were deleted and rebuilt: 452 events, 451 brain
  records, only the 19 real status changes.
- **bybit is unreachable from this network** (`NetworkError` on api.bybit.com): it correctly shows STALE.
  But one failing exchange made the whole A015 job "fail" and back off. -> `cli poll --partial-ok` (exit 0 if
  at least one exchange succeeded; each exchange's health stays in `poll_status.json`); the supervisor uses it.
- The relay printed every rejected line (2191). -> prints 5 + a count.

### Verified
Platform 206 pass / 2 known T03-secret fails; A015 49, A002 64, A007 11, T01 53, T03 18. On real data the
replay took 1.5 s (relay) + 6.7 s (consume for 2592 events before the rebuild).

### Self-critique / still open
- bybit (and any other unreachable exchange) will show STALE until it is reachable or removed from
  `config/bus.json`; that is correct behavior, not a bug — the operator decides whether to drop it.
- The first-poll burst was real data: okx 404, coinbase 24, binance 37 changes over the 5-week gap.
- `prune` still unscheduled. T03 secret false-positive still open.
- Lesson recorded: my tests ran on the C: SSD in a temp dir; the real store lives on F:. A speed
  assumption was untested on the real disk.


---

## 2026-10-28 (cont.) · Fleet teams - four-team structure, gap register, research (docs only; ADR-0006)

### Goal
The operator asked to divide the fleet into teams, with research, and to be told what is missing before
the docs were written: A-series = collect information from the internet; T-series = use that information
well; a new X-series = look after the agents (self-improvement, pipeline, orchestration, communication,
handoffs, rules design, failure handling, ...). Decided with the operator in plan mode: analysts
(A009/A010/A012/A013/A014) become a **fourth team** (series `R`); platform actors stay as they are (X =
stewards); T02/T03 stay in the Trading Desk; self-improvement runs in a "low-risk auto" lane. **No code,
registry, manifest or folder was changed.**

### Changes (tags)
- **BUILD-NEW** `docs/teams/` - `README.md` (constitution, 4-question classification, roster of all 21
  agents), `01-intelligence-team.md`, `02-analysis-bureau.md`, `03-trading-desk.md`,
  `04-control-tower.md` (X01-X07 proposed), `05-handoffs-and-contracts.md`, `06-gap-register.md` (41
  gaps, each with file:line evidence and a verified-today mark), `07-research.md` (sources with
  confidence). `docs/adr/ADR-0006-fleet-teams.md` (status **proposed**).
- **MINOR-FIX** `AGENTS.md` (new §3a "Teams" after the fleet table - no `[AT]` ID rows added, so the
  sentinel's table parser is untouched), `docs/manual/06-agents.md` (banner; T01 row and §4 corrected -
  they still said T01 had no `agent.yaml`/registry row), `docs/manual/{README,02-structure,07-glossary}.md`,
  `docs/adr/README.md`, `PROJECT_STATE.md`.
- **data correction** line endings of the touched docs normalised to CRLF (repo convention).

### Verified by execution
- `python -m security.sentinel scan`: identical before and after (fleet FAIL only from the known T03
  secrets false-positive; A001, A002, A006, A007, A015, T01, T02 PASS).
- `python -m pytest security/sentinel tests -q`: 49 pass / 2 fail before and after (the same two known
  T03-secret tests).
- One-off script (scratchpad): 158 relative links / heading anchors in the new and edited docs, 0 broken;
  all 21 agent folders appear exactly once in the `docs/teams/README.md` roster (A 13, R 5, T 3).
- Gap evidence re-checked today by grep/read: T03 `scalper.py:267,275` vs `risk.py:70`; sentinel
  `execution.py:9-10`; supervisor jobs/`_due`; `prune` has no caller; no `subscribe`/kill-switch/
  circuit-breaker/fusion in platform code; dashboard has 9 pages and no approvals/events page; `.py`
  counts per agent; 0-file platform directories.

### Findings worth the operator's attention
- **A005 Market Data (README-only) is the critical path** for R01-R05 and part of the Desk (audit "intended
  feeds"); building any R agent first would only run on synthetic data.
- **A->T hard-stop is blocked by the maturity gate:** A015's relay stamps every content event with
  `detector.maturity` from the manifest (`bootstrap/relays/a015.py:79`), all five detectors are
  `implemented`, and consumers default to `min_maturity="validated"` (the librarian opts down to
  `implemented` as a recorder). A "delisting -> pause T01" consumer would skip those events. A source-stale
  pause (`system.source.stale`, a platform event) is not blocked. I first wrote the opposite (that A015
  events were plain facts) and corrected it in `05-handoffs-and-contracts.md` after reading the relay.
- T03's scalper breakers cannot trip as written (G-T-01); T01/T03 execution is invisible to the sentinel's
  execution scan (G-T-02); T01's `self_tune` already adjusts a trading parameter on its own (G-T-10).

### Rulings
- Docs only. Renaming A009->R01 ... A014->R05, widening `security/sentinel/fleet.py:12` to `[ATRX]`, a
  `team:` registry field and any X agent are separate go-aheads.
- Series letter `R`, team names, 2-digit R/X IDs, "deterministic-first" X agents and Hinglish for
  `docs/teams/` (English for the ADR and the manual edits) are my defaults - provisional.
- Did not spawn subagents (the harness advises against it unprompted); explored inline.
- No commit (operator has not asked; the tree already holds other uncommitted work).

### Self-critique
- **Fragile:** the gap register is from reading code, not running it; "0 files" counts and line numbers are
  today's. Five rows (A-06, T-05, T-09, X-11, X-15) are only from the audit/PROJECT_STATE or unverified.
- **Assumed:** that the collector/analyst split matches the operator's intent (they chose a fourth team);
  that Team Topologies (a human-team framework) and Erlang supervision transfer to LLM agents - an analogy,
  not measured here; that seven X roles are the right size for a solo operator (hence the build order and
  the "minimal viable = X05 + X07" note).
- **Untested:** the A->R->T ownership/latency model on any live flow; nothing in the new docs has run.
- **Source limits:** the Team Topologies book, AWS BP01/BP02, Erlang "let it crash" text and the official
  OpenAI Agents SDK docs were not read; several sources are secondary (see `docs/teams/07-research.md`).

### Open questions for the operator
1. Letter `R` and the names Intelligence Team / Analysis Bureau / Trading Desk / Control Tower - OK?
2. Freed A-IDs (A009, A010, A012-A014): leave empty, or reuse later (A011 was reused)?
3. T-series trust: adopt an orthogonal `execution_tier: none|paper|testnet|real-gated`? (trust/funds boundary)
4. T01 `self_tune`: grandfather it, or move it into the propose-only lane later?
5. A->T hard-stop: validate A015's detectors by backtest, or declare exchange-metadata status transitions
   plain facts (loosens a gate)?
6. X build order (X05 Medic + X07 Registrar first) and whether seven X roles is too many.
7. Docs language for `docs/teams/` (Hinglish now) - keep, or English?

### Next session should start at
Operator reviews `docs/teams/README.md` and answers the questions above (flip ADR-0006 to accepted); then,
on separate go-aheads: (a) the R rename + sentinel `_ROW` widening + `team:` field, (b) A005 Market Data
(critical path), (c) X05/X07 first slices, (d) the T03 `RiskEngine` fix (G-T-01, test-first).


---

## 2026-10-29 · Follow-up chunks + independent review

### Chunks (each committed separately; git log has the detail)
bybit dropped from the poll list; T03 `HUMAN_CONFIRM_TOKEN` renamed (secrets false-positive, scanner left strict);
supervisor lanes + weekly prune; dashboard `contracts` column (typechecked, not seen in a browser — the pane
refused navigation); Slice 2 design doc (T01 pause flags, no code); T03 scalper risk wiring; A002 clustering
recovery; A001 per-block drain. Teams docs (another session) were committed separately (1ec1e32).

### Independent review (fresh subagent, read-only) — no Critical finding
Fixed test-first: relay crash on a malformed report (#1); transient OSError / systemic contract failures marked a
file consumed (#2, new `ContractError`); T03 breakers evaluated on the fake fallback equity (#3); `confidence` with
no `detector` bypassing ceiling+maturity gates (#6); parked events with no way back and a 25-minute park horizon (#7,
`retry_parked`, `--retry-parked`, librarian `max_attempts=20`); A002 poison item blocking clustering (#8); cursor
regression (#9); naive `record_health` time (#10); shared `state.json.tmp` (#11); fast lane hiding a dead slow lane
(#12); A015 text marked `untrusted` (#15); stale docstring (#17).

### Rulings
- #4 (T03 keeps its open position after a risk halt) and #5 (size now reaches the leverage cap, no stop order is
  placed) are **not** fixed: both are trading decisions on an execution path (testnet) — left to the operator.
- #13/#14 (T01 executor leak on a hung T03 call; disable() leaves open real positions unmanaged) — T01 is the
  real-money agent: recorded, not changed. #16, #18, #19 (prune/new consumers, `blocks<=0`, A007 id change) — minor, deferred.

### Self-critique / open
- A001 `coverage` is `contiguous: False` (798 of 844 heights): gaps predate the drain fix; repair = a backfill run
  (RPC calls) — operator's call.
- Not run end-to-end: the T03 `step()` dry-run (needs a ~190k-bar download), the dashboard in a browser.
- The first A002 scan after the recovery change may re-cluster old orphan items from the last window.
- Next: operator decisions on #4/#5, Slice 2 approval, Phase 2/3 design (orchestrator planner/router, entity ledger,
  fusion, execution gate).


---

## 2026-10-29 (cont.) · T03 scalper: flatten on risk halt + protective stop (operator: "Haan, flatten + stop")

Review items #4/#5 (T03 kept its open position after a risk halt; size reached the leverage cap with no stop) were
trading decisions, so they waited for the operator, who approved both. **Testnet only**; every transmission still
needs `armed` + the human-confirm phrase (`submit_order` / `submit_stop` / `cancel_open_orders` all call
`require_confirmation`).
- **Flatten:** when `can_trade` is False and a position is open, the step builds a reduce-only market order that
  closes it (bypassing `stand_aside`); new exposure stays blocked. Flipping the sign is not a flatten.
- **Stop:** after any order, stale orders are cancelled and a reduce-only STOP_MARKET is placed one ATR away
  (the distance `size_units` risks 1% on). If the stop is rejected the position is closed (`STOP FAILED ... flattened`).
- Tests (12, pure + fake broker): `tests/test_scalper_exits.py`. T03: 39 pass, foundation 40/40.
- **Untested:** the real testnet (no keys here) and `step()` end to end (190k-bar download). First armed run should be
  watched: exchange rounding/min-notional of the stop, and `cancel_all_orders` also cancels any non-stop order.
- Ruling: cancel is "all open orders for the symbol" (the scalper owns the symbol on that account).


---

## 2026-10-29 (cont.) · Slice 2a: risk flagger + pause-flags file (operator: "Approve S2a")

Platform side of the Slice 2 design (`docs/superpowers/specs/2026-10-29-slice2-t01-pause-flags-design.md`). **T01 not touched.**
- `bootstrap/consumers/risk_flagger.py` (consumer `risk_flagger`, `min_maturity="implemented"`, idempotent by event_id), wired
  into `bootstrap.consume` after the librarian (`--flags` overrides the path); `bootstrap/risk_flags.py` (atomic versioned
  file, `active_flags`, audit-event builder); `bootstrap/flags.py` operator CLI; schemas `system.risk.flag_set/flag_cleared`.
- Rules: Binance only; `a015.listing.delisted` -> no-expiry flag; `status_changed` -> BREAK/HALT 24 h flag (never shortens a
  no-expiry flag); TRADING / `a015.listing.new` clears. The audit event is published BEFORE the file write (idempotent id), so a
  crash/failed write is repaired by redelivery without a duplicate audit.
- Tests (15, `bootstrap/tests/test_risk_flagger.py`): rules, redelivery, failed write retried, atomic write, torn file, expiry,
  CLI roundtrip + audit, consume wiring, live-file isolation regression.
- **Defect found by the live run (mine):** wiring the flagger into `consume.main` made the older consume CLI tests write the REAL
  `data/risk/pause_flags.json` (a fake `T1/USDT` delisting flag appeared). Fixed with `bootstrap/tests/conftest.py` (autouse
  redirect of `FLAGS_FILE`) + a regression test; the junk row was removed from the live file.
- Live: first supervisor cycle delivered 162 events to `risk_flagger` (0 failed/parked) and set 19 real BREAK flags (24 h).
- **Open / fragile:** flags expire silently (no `flag_cleared` audit on expiry); the file is read by nobody until S2b; BREAK on
  USDC/FDUSD pairs is common noise - S2b should decide whether T01 cares only about its own quote asset.
- **Not green, not mine:** A001 ingest has timed out (900 s) 3x in a row on the live supervisor and holds `a001.db`, so
  `test_a001_metrics_db_query_through_bus` fails even alone right now (it passed alone earlier). Needs a look (RPC health).
- Next: watch flags on live events; operator sign-off for S2b (T01 `pause_flags.py` + one BUY-only condition in `bot._cycle`).


---

## 2026-10-29 (cont.) · A001 ingest timeouts: root cause = the F: drive (investigation, no fix applied)

- Symptom: supervisor `A001 ingest` hit the 900 s timeout 3x in a row (60 blocks used to take 5-15 min, so it sat on the edge).
- Not RPC: a fresh DB ingests 3 blocks in 6 s (0.47 s/call). Not corruption: `PRAGMA quick_check` on `a001.db` = ok (84,828 pages).
- Cause: **F: is a 5400 rpm laptop HDD** (Toshiba MQ04ABF100, RAID bus); C: is NVMe. Measured: F: read 54 MB/s, F: write+fsync
  19 MB/s vs C: 150 MB/s. `quick_check` took 17.5 min with ~1.4 s CPU. A001 stores ~0.70 MB/block with indexes on a 340 MB DB
  (random I/O), so each run gets slower as the DB grows; a 65 MB WAL had also accumulated.
- Options (operator's call, none applied): (a) move `a001.db` + `data/bus` + `data/brain` to C: (biggest win); (b) run ingest with
  `--selective` (kilobytes per block instead of 0.70 MB); (c) fewer blocks per run / larger `RUN_TIMEOUT_SEC`.
- Also this session: `agents/T03.../core/data/` (5 source files) was hidden by the blanket `data/` ignore and never committed;
  now tracked (35c2752), fresh-clone import of 13 key modules verified.


---

## 2026-11-03 · Desktop app: Electron shell for the dashboard (BUILD-NEW `desktop/`)

- Goal: run 026 like a normal laptop app. Built `desktop/main.js` (+ `package.json`, `icon.png/.ico`, `install-shortcut.ps1`); `.gitignore` gets `desktop/node_modules/` (MINOR-FIX).
- Behaviour: starts supervisor + T01 + dashboard hidden, waits for :3000, opens a window; close hides to tray, tray Quit kills the process trees it started (`taskkill /T`). Anything already listening on 3000/8000 is reused, not restarted. No change to T01/gate logic; the shell only launches what `start-026.vbs` already launched.
- Dashboard now runs `next start` (production). **After any dashboard code change run `npm run build` in `desktop/`** or the window shows the old build. `next build` took ~2 min on F:.
- Defect found by the smoke run (mine): a second launch kept running after `app.quit()` and started a second set of services (T01 port-bind error, orphan uvicorn). Fixed: `app.exit()` + guard in `whenReady`; in SMOKE mode a second instance exits 2 so it cannot report a false pass.
- Environment finding: `npm install electron` (v45) does not download/extract the binary, and its native extractor fails because this PC has no Visual C++ runtime (`vcruntime140.dll`/`msvcp140.dll` missing). Worked around by extracting the cached zip with `tar` into `node_modules/electron/dist` and writing `path.txt`. A fresh `npm install` in `desktop/` needs the same step (or install the VC++ Redistributable).
- Verified by execution: `SMOKE=1 electron .` exit 0 (113 s), afterwards ports 3000/8000 free and 0 leftover electron/python/node processes. NOT verified: tray menu and window by eye, auto-start on login, behaviour with a supervisor already running from the Startup folder.
- Fragile / assumed: the app depends on repo staying at `F:\026` and Python/Node on PATH; killing the supervisor on Quit interrupts an in-flight cycle (same as `stop-026.bat`); the 90 s dashboard wait may be short on a cold HDD boot (it took 113 s total including supervisor start).
- Open for operator: should the app also auto-start on Windows login (replaces the Startup-folder VBS)? Packaged installer (electron-builder) not built - it would still need the repo + Python on this PC.
- Next: open the app by eye, then decide auto-start.


---

## 2026-11-03 (cont.) · Desktop app speed: staggered start + /onchain moved off the web server

- **Measured first** (app running): `/onchain` 22 s to 120 s+, `/orchestrator` ~100 s (only because it queued behind /onchain), every other route < 1 s. Cause: `lib/onchain.ts` scanned the 350 MB `a001.db` with synchronous `node:sqlite` inside the Next server (blocks the whole event loop) and its mtime cache was invalidated by every A001 ingest. The same page also awaited a Python snapshot of A001's intelligence ops with a 60 s timeout.
- Machine finding: 3.9 GB RAM, i3-8130U, F: = 5400 rpm HDD, C: = SSD (160 GB free). With Chrome/Brave/Claude + the app, free RAM fell to ~250 MB and F: sat at ~400 % disk time; one snapshot run starved for 50 min. Closing the app + the fix below made it finish.
- **BUILD-NEW** `dashboard/backend/onchain_cache.py` (+ `test_onchain_cache.py`, 3 tests): builds `data/dashboard/onchain.json` = A001 service snapshot + chain records (Python port of the old TS scan: exact int wei sums, bounded top lists, constant memory). Atomic write, single-flight lock, skips if the file is < 1 h old (`--force` overrides). Query uses `NOT INDEXED` because the planner walked `idx_tx_value` with random row fetches (~1 MB/s on this disk). Real build here: records 170 s + service 582 s (the A001 ops dominate; not mine to change).
- **REFACTOR** `lib/onchain.ts` (reads the JSON, async, mtime-cached; EMPTY records + an error banner if absent), `app/onchain/page.tsx` (awaits both, shows "snapshot <time>"), `onchain_snapshot.py` (`snapshot()` extracted). **MINOR-FIX** `live/supervisor.py`: `a001_ingest` ends by firing `refresh_onchain_cache()` (detached, below-normal priority, log in `data/dashboard/onchain_cache.log`) so a ~13 min build never blocks a lane; +1 test.
- **MINOR-FIX** `dashboard/frontend/next.config.ts` -> `.mjs` (config compile was 3-17 s cold, now 36 ms; needs `npm run build`). `desktop/main.js`: dashboard starts alone, T01 + supervisor start after the window shows.
- Result: dashboard answers in ~5 s, `/onchain` 0.39 s first / 0.10 s next, other routes < 0.15 s; Electron smoke 113 s -> 48 s, exit 0, no process/port left. Tests: onchain 3, supervisor 26 pass.
- **Defect found by the smoke run (mine):** an Edit swallowed a newline into a `//` comment -> `main.js` SyntaxError -> Electron sat on an error dialog (smoke hung > 400 s). Fixed; smoke now has a timeout and `node --check desktop/main.js` is part of the check.
- **Fragile / assumed:** /onchain data is up to ~1 h + build time old (page shows the snapshot time); the first-ever snapshot only appears after the first ingest if the file is deleted (run `python -m dashboard.backend.onchain_cache --force`); a snapshot build competes with ingest for the HDD. Tray/window not checked by eye.
- **Open for operator:** move `a001.db` + `data/` + the repo to C: (the real fix for everything on this disk); RAM upgrade; A001 `--selective` ingest; auto-start at login; VC++ **x64** redistributable (only x86 is installed, so a fresh `npm install` in `desktop/` still needs the manual Electron extract).

---

## 2026-11-04 · Trading desk: live bot, real 2D chart, live order book

- Operator report: the desk "was not live", the candles floated/rotated, and they want everything real, T01 running the moment the app opens, a TradingView-style chart, a live order book, no stored copies of market data.
- **Findings (by execution):** T01 was up but `running:false` (persisted from an earlier Stop), so `last_price`/`last_signal` were null and nothing scanned; a paper position (#25) sat 0.6 % past its take-profit, unmanaged, because only the bot loop checks exits. The "floating" was `SpinRig` auto-spin (`Spin.tsx`, after 4 s idle) on a 3D scene; the price scale also re-fit on every poll. Market data was never faked: candles/book came live from Binance via ccxt, but polled every 15 s. `.mcp.json` has only `luxalgo` - **no Binance MCP is wired anywhere in the repo**; the desk uses Binance public REST/WS.
- **BUILD-NEW** `dashboard/frontend/components/TradeChart.tsx`, `lib/binance.ts`, `lib/indicators.ts`, `lib/indicators.check.ts`. **REFACTOR** `DeskView.tsx` (live ticker + 12-level book over WS, batched to 4/s; bot-feed staleness; memoised markers/levels), `lib/t01.ts` (+`/api/health` in the snapshot), `app/desk/t01/route.ts` (dead `market` op removed), `app/desk/page.tsx` (copy), `tsconfig.json` (exclude the node check). **Deleted** `CandleScape.tsx` (`Spin.tsx` stays: six other scenes use it). **MINOR-FIX** `desktop/main.js` (T01 first). **BUILD-NEW** dependency `lightweight-charts@5.2.1` (TradingView, Apache-2.0, pinned; not run through an Endor dependency review).
- **T01** (`backend/config.py`, `main.py`, `bot.py`, `.env.example`, tests): `AUTO_START` (default on) starts the loop on launch unless an emergency stop is set; the stale-feed auto-pause now retries and resumes by itself (`auto_paused`), operator Stop wins. 4 new tests (auto-start, emergency stop wins, auto-resume, operator stop not undone); T01 suite 57 pass.
- **Verified by execution:** restarted T01 -> `running:true` within seconds, "Auto-start on launch" in the activity log, cycles every ~12 s with a real signal (HOLD, RSI 63, ADX 68), `feed_stale:false`; the stranded position closed at take_profit +2.60 on the first cycle. In the browser (dev server): LIVE badge, live price/24h change, live order book, EMA/RSI/MACD panes, 15m switch, scroll-back to Oct 7 (history paging works), no console errors. Indicators vs T01 Python on 1000 real BTCUSDT bars: RSI, EMA50, MACD identical; EMA200 differs 0.007 (seeding); **Bollinger differs ~1.3 %** (T01 uses the sample stdev, the chart the population stdev like TradingView) - a real inconsistency, not fixed.
- **Fragile / assumed:** the browser needs direct access to api.binance.com / stream.binance.com (true here; behind a block the chart says "No chart data" / OFFLINE rather than showing anything else); T01's own feed (ccxt) can still silently fall back to Kraken on HTTP 451 and the desk does not show which venue the *bot* priced from (the chart is always Binance); lightweight-charts has no drawing tools; T01 + dashboard now start together on a 3.9 GB RAM / HDD machine - first-launch time not re-measured; the chart's HTTP/WS code is not unit-tested (checked by eye in the browser only).
- **"Training":** T01 does not train a model. It self-tunes thresholds/stops from its own closed paper trades (`engine.self_tune`, `reflection`) on real prices - that continues, and now runs whenever the app is open. Paper fills are simulated against a virtual 1000 USDT wallet at real prices; that is simulation, not fake market data.
- **Open for operator:** (1) Binance MCP - supply it if wanted; REST/WS already cover market data, an API key would only be needed for account/real orders. (2) Restarting T01 with a persisted `real_enabled=true` would trade real once the gate is open - should real mode require re-enabling after every restart? (3) Bollinger definition: align T01 to the chart or the chart to T01. (4) The sample round on `/trace` and A007's mock-only ingestion are still dummy-data paths.
- Next: watch it for a session of live use, then take the operator's next defect list.

---

## 2026-11-04 (cont.) · App found not running: dashboard dead, nothing restarted it (MINOR-FIX `desktop/main.js`)

- Operator report: the app was not running properly. **Found:** port 3000 had nothing listening (dashboard gone), T01 :8000 up, Electron window still open on a dead page. The dashboard I had restarted by hand after the 2026-11-04 build died silently: exit without any line in `start.err.log`, last log line "Ready". **Root cause not proven**; it was started outside the app (no owner, no restart) on a 3.9 GB RAM box, so an external kill (memory pressure / the tool session ending) is the likely cause. The real defect either way: `desktop/main.js` started each service once and never noticed it die.
- **Fix:** each service the app starts now has an `exit` handler: it restarts after 5 s (back-off doubling to 60 s if it dies within 60 s of starting), reloads the window once the dashboard is back, and drops the dead pid from the quit-cleanup list (a reused pid must never be `taskkill`ed).
- **Verified by execution:** all stray processes stopped; `SMOKE=1` run (the first with T01-first start order, which was never smoke-tested before) exit 0 in 82 s, no port/process left; real launch: T01 `running:true` + dashboard 200 in 18 s; killed T01 and dashboard on purpose: both back in 11 s, bot running again.
- **Not verified:** that the window itself reloaded after the dashboard came back (not visible from here); the original cause of the silent death; processes the app did not start (e.g. via `start-026.vbs`) are still not supervised. Work is NOT committed.

---

## 2026-11-04 (cont.) - A005 live market feed + T01 wired into 026 (BUILD-NEW / REFACTOR)

Branch `feat/a005-market-feed` (worktree `.claude/worktrees/a005-market-feed`, base main e7c6f97, **not pushed, not merged**). Spec `docs/superpowers/specs/2026-11-04-a005-market-feed-and-t01-wiring-design.md`, plan in `docs/superpowers/plans/`. Built task by task with a review after each; this entry is the summary an operator needs.

**What was touched (tags):**
- `agents/A005_Market_Data_Intelligence/` - BUILD-NEW (replaces the empty scaffold): Binance public WebSocket feed (Top-20 USDT by 24 h volume + `data/market/watchlist.json`; `kline_1s`, `depth20@1000ms`), per-symbol state + features (order-book imbalance, spread and its 15 min median, realized vol, taker flow, volume z-score), snapshot `data/market/live.json` overwritten each second, two detectors (`DET-MKT-BURST-01`, `DET-MKT-THIN-01`, both `implemented`/unmeasured), single-instance OS lock, CLI `run`/`doctor`/`snapshot`, `agent.yaml` (trust 1, read-only), `config/a005.yaml`, architecture test (no order/sign/wallet/ccxt anywhere in A005). `core/lock.py` uses `os.fdopen(os.open(...))` instead of `open(path, "a+")` because the architecture test (rightly) flagged an append-open.
- `agents/T01_Smart_Binance_Intelligence/` - BUILD-NEW + REFACTOR of `backend/bot.py`: `backend/data/market_source.py` (price + book from A005's snapshot when fresh (5 s), else REST; it carries its own snapshot reader on purpose - T01 must not import A005), the cycle prices from it, `/api/status.price_source` (`a005` / `rest-fallback` / null), `trades.entry_context` column (nullable; old rows fine), per-second paper exit loop (`_exit_tick` / `exit_watch_forever`, `EXIT_CHECK_S` floor 0.2 s), `_trade_lock` + `_learn_lock`, watchlist publisher (active symbol + open positions). `backend/trading/real_engine.py` NOT touched. `tests/conftest.py` (autouse) redirects the watchlist path to tmp so a test can never overwrite the operator's real file. `agent.yaml` gained `produces`, memory namespace `trading`, `reads_files`.
- `bootstrap/` - BUILD-NEW `relays/a005.py`, `relays/t01.py`; MINOR-FIX `relay.py`, `consumers/librarian.py`, `wire.py`, `tests/conftest.py` (hermetic relay sources). `config/events/{a005.market.volatility_burst,a005.market.liquidity_thin,t01.decision.entry,t01.decision.exit}.v1.yaml` (BUILD-NEW), `config/bus.json` `a005_stale_s: 600`, `config/agents/registry.yaml` (A005 row; T01 `kernel_wired: true`), `AGENTS.md` (A005 row, T01 paragraph - targeted edits only).
- `desktop/main.js` - MINOR-FIX: A005 added to `SERVICES`, started right after T01; the restart rule moved to `desktop/restart-policy.js` (BUILD-NEW, pure function) with `desktop/restart-policy.check.js`: **exit code 0 is no longer restarted** (an "already running" duplicate or a finished job would otherwise respawn forever); non-zero (crash, taskkill = 4294967295) restarts with the existing 5 s -> 60 s back-off. This changes the behaviour added earlier today (that handler restarted any exit).
- `dashboard/frontend/components/DeskView.tsx` - MINOR-FIX: `status.price_source` in the `Snap` type; the Instrument cell note shows `bot price: A005 live (1 s)` or `bot price: REST fallback (A005 stale/down)`, nothing when null.
- Docs: `PROJECT_STATE.md`, this file, `docs/manual/02-structure.md`, `docs/manual/06-agents.md` (A005/T01 rows; A005 no longer "reserved").

**Tests (final full run, 348 passed):** A005 80 (new), T01 57 -> 95, bootstrap 82 -> 124, security 44, `tests/test_architecture.py` 5. Command: `python -m pytest bootstrap security tests/test_architecture.py agents/A005_Market_Data_Intelligence agents/T01_Smart_Binance_Intelligence/tests -q`. Also `node --check desktop/main.js`, `node desktop/restart-policy.check.js` -> `restart policy OK`, and `npx tsc --noEmit -p dashboard/frontend`: one error, `app/layout.tsx` `LayoutProps` not found (a Next-generated global type missing in a fresh worktree without `.next/types`; untouched file, not caused by this change). Sentinel unchanged: fleet HOLD (single pre-existing cause, T03), A005 PASS trust 1, T01 PASS trust 2.

**Rulings that matter to the operator:**
- Commits stay local on the branch; `main` untouched (squash or discard freely).
- Spec section 6 gained the additive snapshot field `spread_bps_median_15m` (the thin-liquidity detector needs it).
- T01 reads A005 through the **file**, not bus events, so T01's manifest does not claim `consumes: a005.market.*`; the snapshot is declared as a read surface in a descriptive `reads_files` list (nothing enforces it yet).
- Top-20 rule: the leveraged-token suffix filter was dropped (it excluded real pairs such as JUP and SYRUP); pegged assets are excluded by an explicit set plus a 24 h-band < 0.5 % rule. XAUT and PAXG stay.
- `_trade_lock` is NOT held across the T03 veto wait (up to 20 s) - it would block the 1 s exit loop; it is taken around `check_exits` and around the order section only.
- The Electron smoke test and `next build` were NOT run from the worktree: the operator's real app (ports 3000/8000, single-instance lock) was running from `F:\026`.

**Self-critique.**
- *Fragile:* A005's real WebSocket was only smoke-tested ~20 s (20/20 symbols, snapshot age 0.6 s, worst `stale_ms` 915); reconnect/back-off is covered by fake-socket tests, not by days of real running. `append_events` and the lock assume a single writer. The T01 relay cursor is `>` on a timestamp, so a same-stamp or late-committed row can be skipped (documented `ponytail:`); lock detection in the relay reads the error text.
- *Assumed:* Binance public streams stay reachable from this machine (HTTP 451 was seen elsewhere); one asyncio loop owns feed + writer; the `live.json` replace is atomic enough on Windows (the writer retries 5 PermissionErrors, then gives up silently); PyYAML is imported by A005 `events.py` but only listed as a comment in the root `requirements.txt` (installed here, **not declared**); `price_source` is briefly null while a cycle is mid-fetch, so `/api/status` can flicker.
- *Untested:* the launcher with A005 (only `node --check` + the policy check); the DeskView label in a browser (only `tsc`); a real day of trades through the relay (tests use a hand-made `live.json` and hand-fed event ids - relay vs real daemon output not compared); the real-mode path (deliberately untouched).
- *Order-dependent suite:* running T01's tests BEFORE `bootstrap` in one pytest process (`agents/A005... agents/T01.../tests bootstrap security ...`) gave 5 failures (3 in `bootstrap/tests/test_adapters.py`, 2 in `test_wire_fleet.py`, all A001 adapter tests; they pass alone and in the order given above). Probable cause: T01's `backend` package stays in `sys.modules` and shadows A001's. Not investigated further, not caused by a change in this task; run the suites in the order shown above.
- *Known/deferred reviewer minors:* `realized_vol` returns a value for a partly observed window; `rel_strength_vs_btc_1m` ignores BTC staleness; `volume_burst_z` on near-constant history; `log_once` never pruned; `doctor` exit stays 0 on a stale `live.json`; Ctrl-C during a REST refresh holds the lock up to 15 s; `/api/reset-paper` mutates the paper account outside `_trade_lock` (pre-existing race, now one more writer); tick exits reach the dashboard only on the next 12 s cycle; the legacy standalone T01 UI 24h-change chip shows a dash; commit `3bafe20` (gate check only with open paper positions) was covered by the whole-branch review rather than its own.

**Open questions for the operator.** (1) The spec section 10 items stand as written there. (2) The Top-20 contains tokenized-equity pairs (SNDKB, SOXLB, SPCXB) and XAUT - exclude them? (3) `reads_files` in `agent.yaml` is a convention only: promote it to a typed tool/registry field, or drop it? (4) `/api/reset-paper` races the new per-second exits - fix now or accept for paper? (5) A *stopped* bot gets no per-second exits (the exit loop runs only while the bot runs): should an operator Stop still manage open paper positions? (6) Should real mode need to be re-enabled after every restart (carried over from earlier today; still open, still untouched)? (7) Declare PyYAML in `requirements.txt`? (8) Deploy is your step: merge, `npm run build` in `desktop/`, relaunch - I did not touch the running app.

**Where the next session starts.** First verify live (merge or run from the branch, launch the app, confirm A005 in `desktop/desktop.log`, `price_source` turning `a005` on `/desk`, kill A005 and see it back in ~10 s, a second `cli run` printing "already running" and not being respawned). Then sub-project 2: the idea lab (consumes `t01.decision.*` + `entry_context`; the sentinel money-gate and the learning loop come later).


---

## 2026-11-05 · A005 + T01 measured verification

**Scope.** Task 13 of the A005/T01 plan: end-to-end numbers on this one machine (i3-8130U, 3.9 GB RAM, F: on a 5400 rpm HDD), run from the worktree `a005-market-feed` with its own `data/` and a fresh T01 `trades.db` on port 8001. Nothing of the operator's running app (:3000/:8000, main-checkout files) was touched. Tags: `MINOR-FIX` desktop/main.js + desktop/restart-policy.check.js (a clean exit no longer counts as a crash; checks for crashes=0 -> 5000 and the 4th quick crash -> 40000), `data correction` BUILD_LOG/PROJECT_STATE ("T01 56 -> 95" now reads 57 -> 95), docs/manual/06-agents.md (A005 is trust 1, not the layer's "2").

**Live run (A005 + T01 up, 600 s sampled at 1 Hz from `data/market/live.json`; 600 samples, 0 read errors, no sampler gaps).**

| Target (spec section 8) | Measured | Verdict |
|---|---|---|
| live.json updates >= 0.9/s (p95) | fraction of seconds with a new `as_of`: 0.938; mean rate 0.939/s; but the interval between distinct `as_of` values was p50 1.056 s, p95 1.133 s (= 0.883/s), p99 1.178 s, max 1.447 s | PASS on mean rate, **MISS on the strict p95-interval reading (0.883 < 0.9)**. The tick is `work + 1 s sleep`, not a fixed schedule, and it slowed during the run: mean interval 1.03 s in the first 200 s, 1.09 s after 300 s (buffers / 15-minute windows filling). Not investigated further. |
| `as_of` age < 2.5 s (p99) | p50 0.616 s, p95 1.098 s, p99 1.173 s, max 1.242 s | PASS |
| symbols fresh (`stale_ms <= 5000`) | 20 of 20 in every sample; worst `stale_ms` 1668 ms (p99 1157 ms); feed state `live` in all 600 samples | PASS |
| RSS < 150 MB | working set mean 14.7 MB, max 22.3 MB, peak 43.5 MB; private bytes max 31.2 MB (Windows trims the working set under memory pressure; the private figure is the sturdier one) | PASS |
| CPU < 25 % of one core | 6.2 % (37.1 CPU-s over 595 s, first to last sample) | PASS |
| T01 `/api/status` every 30 s | 20 samples: `price_source: "a005"`, running true, a last_price each time | PASS |

Process note: on this machine `python` resolves to a WindowsApps launcher stub that spawns the real interpreter; the figures are for the real child process.

**Resilience (own processes only).** (a) Killing A005: `/api/status` showed `rest-fallback` at **+17.95 s** (it still said `a005` until +16.3 s, then `null` for ~1.6 s). Target was ~5 s: **MISS** for the label. Probable cause (read from the numbers, not changed): `price_source` is set once per bot cycle (12 s) after the 5 s staleness threshold, so the label can lag by up to ~17 s; the per-second exit loop applies the staleness rule on its own. Restart: back to `a005` at +9.4 s (Python start-up plus one cycle). (b) A second `cli run` while one was running printed "[A005] already running (lock held) - not starting a second daemon", exit code 0: PASS. An A005 started outside the launcher is not supervised by the launcher: a duplicate exits 0, and the launcher, which restarts only non-zero exits, does not adopt it. (c) The bot opened no paper position during the run, so the 1 s exit path was **not exercised live** (the unit tests cover it). No network cut was done.

**Bus and brain.** `python -m bootstrap.relay --once` accepted the real daemon output: 6 real A005 event files -> 6 envelopes, 0 rejected, plus health for `A005:feed` = ok ("live, snapshot 1 s old"); a second pass published 0 (idempotent). `python -m bootstrap.consume --once`: librarian delivered 6 (6 `markets` records `event:<id>`), skipped 3 (the `system.source.stale` events for A015 sources that have no data in a fresh DB), 0 failed, 0 parked. Real shapes (live.json, event files, event ids) pass the relay: the Task 7 hand-made-shape carry-over is closed. T01 published no `t01.decision.*` events and the `trading` namespace is empty because no paper trade happened ("not exercised live"). Event count: 6 in about 12.4 min of daemon uptime (2 `volatility_burst`, 4 `liquidity_thin`, none duplicated); **extrapolated** about 29 per hour, one sample, strongly market-dependent. `bus.db`: 86,016 bytes after 9 events (avg envelope 748 bytes), so at that extrapolated rate roughly 0.5 MB per day of payload. Observation: 4 of 6 events were `liquidity_thin`, including BTC/USDT (spread 0.004 bps vs a 15-minute median 0.0013 bps, a few ticks); the detector is `implemented` and unmeasured, so this is a quality question for the idea-lab session, not an alert.

**Suites.** Order that works: `pytest agents/A005... bootstrap security tests/test_architecture.py agents/T01.../tests` = **348 passed** (A005 80, bootstrap 124, security 44, architecture 5, T01 95). `python -m security.sentinel scan`: fleet HOLD, single cause T03 (no `evidence.detectors`, pre-existing); A005 PASS trust=1, T01 PASS trust=2.

**Order-dependent failure (T01 tests before bootstrap in one pytest process): introduced by this branch, not pre-existing.** At base `e7c6f97`, `pytest agents/T01.../tests bootstrap` and the reverse order both gave 139 passed. On this branch the first order gives 5 failures (3 in `bootstrap/tests/test_adapters.py`, 2 in `test_wire_fleet.py`; "No module named 'core.blockchain_agent'"). Cause: `test_t01_context.py` (new in Task 9, commit 799fc63) runs bot cycles, and the unchanged production function `backend/strategy/engine.py::_t03_consensus` inserts T03's directory into `sys.path` and imports T03's `core` package, which stays in `sys.modules` and shadows A001's `core`. Only that file triggers it (each other T01 test file plus `test_adapters.py` passes). Not fixed (needs a decision: disable `T03_ENABLED` in a T01 conftest fixture, or purge `core*`/`bridge` from `sys.modules` after each test). The plan's literal command order therefore fails; use the order above.

**Leak audit (T01 tests writing to the default `agents/T01.../data/trades.db`).** Per-file runs and a spy on `sqlite3.connect` over the whole T01 suite and over A005 + bootstrap + security + architecture: the only default-path access is at import time, `test_t01_context.py` line 15 `from backend.bot import TradingBot` -> `backend/bot.py:431` module-level `bot = TradingBot()` (already at base, line 359), which creates the schema and `paper_balance=1000`. Per-file runs left that empty DB for `context`, `exit_watch`, `foundation`, `market_source`, `wiring` (any file that imports `backend.bot`/`backend.main`) and none for `merge`, `reflection`. No test writes trade rows to the default path in the current tree. The earlier leaked rows (`f2-test` closed trade, an open `test` trade, `emergency_stop=true`; file mtime 2026-11-04 20:28 local, between commits 3bafe20 and a682af3, i.e. during Task 11) could **not** be reproduced; their origin is unexplained (a transient test version or a manual run). The `f2-test` literal exists only in `test_t01_foundation.py` (pre-existing, uses `temp_db`). Honest slip: the leaked file was first moved aside, then deleted by mistake with an `rm trades.db*` glob; its content had been recorded beforehand and it was gitignored test debris.

**Fragile / assumed / untested.** One 10-minute run on one machine; no network cut or WS drop test; no live Electron launch and no production `next build` (operator's post-merge step); the 1 s exit path and the T01 relay events were not exercised live; the update rate depends on the `work + sleep` tick (the p95 interval misses 0.9/s); the `price_source` label lags the actual fallback by up to a cycle.

**Registry.** A005 `runtime_verified` stays **false**: the p95-interval update rate (0.883/s) and the 5 s fallback label (17.95 s) missed their targets, and part of the resilience set (network cut, live exit) was not run.

**Where the next session starts.** Decide the two misses (fixed-rate daemon tick `next_tick += 1`; set `price_source` from the exit loop or shorten the label lag), fix the T01 test `sys.modules` pollution, then re-run this measurement; after that the operator launches the app once and the idea-lab sub-project can start.

**Re-measure after the tick-drift fix (180 s, 2026-11-06).** Daemon ticks now run on absolute monotonic deadlines (`start + n*interval`, overrun deadlines skipped and counted as `ticks_skipped`, `as_of` still wall clock). Live 180 s, 100 ms sampler: 181 distinct `as_of`, new `as_of` in 100 % of wall-clock seconds (1.000/s), interval mean 1.000 s / p95 1.010 / p99 1.013 / max 1.015, first-minute mean 1.0002 s vs last-minute 1.0000 s (drift gone; before: p95 1.133 s, 0.883/s, mean 1.03 to 1.09 s), `as_of` age p50 520 ms / p99 1001 ms, worst `stale_ms` 873 (BTC/USDT). An earlier 180 s run of the same build showed worst `stale_ms` 2961 and my first "0.82" fraction was a metric artifact (seconds aligned to tick phase), not a miss; one 3-minute run on one machine, the 600 s re-run is still open.

## 2026-11-06 · Final review corrections (A005 live market feed + T01 wiring)

Fix wave after the final whole-branch review of `feat/a005-market-feed`. Code fixes are in the commit "Final-review fixes" (MINOR-FIX); this section records the corrections to earlier statements and the disclosures the review asked for.

**Corrections to earlier entries.**
- The order-dependent test failure recorded in 2026-11-05 as "Not fixed" (T01 tests before `bootstrap` in one pytest process; `sys.modules` pollution by T03's `core` package) **was fixed** by commit 03f086b (an autouse fixture keeps T03 and its `core` package out of the process, plus a regression test). The "next session starts with fixing the `sys.modules` pollution" item is closed. Production `_t03_consensus` still mutates `sys.path`; that is harmless in T01's own process.
- AGENTS.md section 3, A005 row: it said "OHLCV / quotes / orderbook across crypto, equities, FX". What exists is the Binance crypto spot feed only (1 s snapshot, order book, two derived events); the row text was corrected (targeted one-line replacement).

**Measurement follow-up.** Tick-drift fix 36e720e and its 180 s re-measure: 1.000 new `as_of` per second, interval mean 1.000 s / p95 1.010 / p99 1.013, `as_of` age p50 520 ms / p99 1001 ms, worst `stale_ms` 873. An earlier 180 s run of the same build showed worst `stale_ms` 2961; that was not reproduced. The **600 s re-run is still OPEN**. The `price_source` label lag (17.95 s measured against a ~5 s target) is by design: the label is set once per 12 s cycle while the data path falls back per call. It stays a documented miss. A005 `runtime_verified` stays **false** (also: no network-cut test, no live exit).

**Disclosures.**
- *Paper results feeding the real-money gate.* Per-second PAPER exits (stops, targets, trailing ratchet judged on the 1 s last-trade snapshot price instead of the 12 s cycle) change the paper results that feed the real-trading accuracy gate (>= 70 % over >= 50 paper trades). The gate's history now mixes both exit regimes. **Operator question:** should the gate count restart from the deploy of this change?
- *Real-mode price source.* In real mode the cycle's price (used for sizing and the real stop/target checks) now comes from A005's snapshot when it is fresh (Binance data, fresh within 5 s; the age and the symbol's `stale_ms` are now summed against `MARKET_STALE_S`). `real_engine.py` is unchanged.
- *Launcher exit-code rule.* "Exit code 0 is not restarted" applies to **every** service (T01 uvicorn, dashboard, supervisor), not only A005: a gracefully stopped service stays down until the app is relaunched.

**Fixes (tests first, RED then GREEN).**
- Undeclared dependencies: `websockets>=12.0` and `PyYAML>=6.0` are now in the root `requirements.txt`; `test_requirements_a005.py` scans A005's non-test imports against it.
- T01 relay event id now includes `opened_at` (`make_event_id("t01", mode, id, opened_at, kind)`): trade ids restart at 1 in a recreated `trades.db`, so new trades used to hash to ids already on the bus and were silently counted as duplicates. Entry and exit of one trade share the same `opened_at`. Nothing had been published to a real bus, so no migration.
- `snapshot_view` rejects when file age + `stale_ms` exceeds `MARKET_STALE_S` (it accepted ~10 s old data against a documented 5 s).
- `bootstrap/relay.py::main` isolates a crash inside the A005 or T01 relay as a rejection (`"<name> relay failed: <Type>: <msg>"`, exit 1) so the A015 stale monitor still runs; `StoreBusy` still aborts as before.
- A005 `load_config` raises if `cooldown_s` is below the 300 s event-id bucket.

**Deferred (not fixed on purpose):** the reset-paper lock, `bot.py` size, relay cursor-loop duplication, other minors.

## 2026-11-07 · Idea Lab (sub-project 2): built and first real run (BUILD-NEW `agents/T03_Strategy_Intelligence_Hub/core/lab/`, `scripts/lab.py`, `tests/test_lab_*.py`; docs: MINOR-FIX README, PROJECT_STATE, `docs/manual/06-agents.md`)

**Goal.** Answer "does any idea have an edge on unseen data after fees, given that thousands were tried?" before any learning loop learns from a selection-biased winner. Spec `docs/superpowers/specs/2026-11-06-idea-lab-design.md`. The lab recommends and trades nothing; T03's `agent.yaml` is unchanged (trust 1, sentinel HOLD for the old reason: no `evidence.detectors`).

**What exists (tags).** BUILD-NEW: `core/lab/{data,ideas,engine,stats,select,null,report,runner}.py` + `lab.yaml` (thresholds and costs, recorded in every manifest) and `scripts/lab.py` (`doctor`, `fetch`, `run`, `null`, `report`). 19 templates, 2520 ideas (`generate({})`). Tests: T03 39 -> 209 passing (`python -m pytest agents/T03_Strategy_Intelligence_Hub/tests -q`, run alone because T03's `core` shadows A001's). The first real execution of the default loader, `top20` and the CLI needed no code fix; this task changed docs only.

**Rulings that matter.** The lab lives inside T03 (reuses its backtester; agents do not import each other; not an R-series agent, ADR-0006 is proposed). Two-phase funnel: `evaluate` = stages 1-2, `finalize` = stage 3 (deflated Sharpe, `n_trials` = ideas screened) + stage 4 (holdout, once). Deep-pass variance is carried from the screen over all ideas screened (an undefined variance fails stage 3). Null calibration (random entries, block-shuffled frames) with a Wilson upper bound and template clusters in the verdict. T03-strategy wrappers `$003` / `$007` are excluded as non-causal (listed with the reason; the test was not loosened). One run = one `timeframes` list (1m is a separate run). Token-saving process change: long jobs in the background, output to files, short reports.

**First real run** (Binance public klines through the lab's own `fetch` / `run`, no keys; thresholds from `lab.yaml`, not tuned after seeing results).
- Download. Frozen Top-20 USDT from `top_symbols(20)` on 2026-11-07: BTC ETH ZEC XRP SOL SNDKB NEAR PEPE BNB SPCXB SOXLB HYPE ONE UNI SUI TRX DOGE ENA XAUT NVDAB (SNDKB, SPCXB, SOXLB and NVDAB look like tokenized stocks, XAUT is gold). 1h: 20 files, 4.72 MB, 265,325 rows, 192 s. 15m: 20 files, 17.42 MB, 1,061,298 rows, 622 s (a probe ran partly in parallel). 1m (BTC ETH BNB SOL XRP, 2026-08-08..2026-11-06): 5 files, 9.68 MB, 655,200 rows, 419 s (overlapped with probes). 0 missing bars in all 45 files (continuity checked per file). Six symbols have under one year: HYPE (1045 1h bars, from 2026-09-24), SOXLB (2939, 2026-07-07), NVDAB and SNDKB (3558, 2026-06-11), SPCXB (3535, 2026-06-12), XAUT (5410, 2026-03-26); the other 14 have the full 2024-11-07..2026-11-06.
- Timing probes before the real runs: 1h 200 ideas x 3 symbols + 40 null ideas = 43 s; 15m 200 x 3 = 111 s; 1m 200 x 3 = 172 s (66 s of it startup).
- Planning mistakes, recorded. The first full run was aborted after its first chunk (675 s) because I projected more than 90 min from it; that figure was dominated by startup (every run re-checks each klines file against the network, about 5-6 min for 40 files) and by parallel downloads. A second attempt capped at `max_ideas: 1200` was aborted at chunk 4/6 once the real chunk time (about 90 s per 200 ideas x 20 symbols) showed the cap was unnecessary. Neither reached stage 3 or the holdout and no result of either was used; both directories were moved out of `runs/` so the holdout is not counted as reused. The third attempt is run A below, the full 2520 ideas.
- **Run A** `run-c894c38dd2` (1h screen + 15m deep pass, 20 symbols, 2024-11-07..2026-11-06, seed 0, `null_samples` 200 per kind): 1237 s in total = about 350 s startup + 11 chunks of 250 ideas at about 74 s (685 s) + null calibration, finalize and write 126 s. Funnel, 1h: evaluated 2520, stage 1 1645, stage 2 0, stage 3 0, stage 4 0; 15m: evaluated 0 (the deep pass had nothing to run because no idea passed stage 2, so the 15m path was not exercised on real data). Verdict verbatim from `report.md`: `**Verdict: NO EDGE FOUND (observed: 20 symbols, 1061298 bars, 2024-11-07 to 2026-11-06)**`. Null pass rates pooled over 400 null ideas: stage 1 0.0125 (5 of 400; block_shuffle 0.025, random_entry 0.0), stage 2 0.0, stage 3 0.0. Candidates: none. Rejections: 875 ideas failed stage 1 (no symbol with train net return > 0 and >= 30 trades); the other 1645 failed stage 2 with "validation positive on k/20 symbols (< 60 %)", k at most 9. Context: BTC 1h buy-and-hold by segment was train +24.3 % (2024-11..2026-01), validation -30.5 % (2026-01..2026-06), holdout +17.5 % (2026-06..2026-11); a long-only funnel facing a falling validation segment is expected to reject nearly everything.
- **Run B** `run-c5c61cbaa4` (1m, BTC ETH BNB SOL XRP, 2026-08-08..2026-11-06, seed 0, `null_samples` 200): 1491 s = about 200 s startup + 11 chunks at about 112 s + null/finalize 181 s. Funnel: evaluated 2520, stage 1 21, stage 2 0, stage 3 0, stage 4 0. Verdict verbatim: `**Verdict: NO EDGE FOUND (observed: 5 symbols, 655200 bars, 2026-08-08 to 2026-11-06)**`. Null pass rates: 0.0 / 0.0 / 0.0 (0 of 400 at every stage). Candidates: none. BTC 1m buy-and-hold by segment: train +29.3 %, validation -2.6 %, holdout -7.4 %.
- Resources (worker working set sampled every 30 s, plus `PeakWorkingSet64`): run A peak 385 MB, run B peak 375 MB (machine: i3, 3.9 GB, HDD). Disk: A `evals.jsonl` 19.5 MB and `results.csv` 24.4 MB; B 5.8 MB and 6.4 MB; klines cache 31 MB. Run configs are in `agents/T03_Strategy_Intelligence_Hub/data/research/configs/` (git-ignored runtime): `run_a_top20_1h_15m.yaml` (frozen symbol list inside), `run_b_1m_5sym.yaml`, and three probe configs.

**What this does and does not say.** Among the 2520 ideas of these 19 templates (long-only, 0.15 % per side, position-based exits), none cleared the validation stage on these data. That is the lab's output, not a statement about markets in general and not trading advice. Limits: about two years of one regime for A and 90 days for B; long-only; no ATR stops or targets (T01's exit logic is not modelled); the Top-20 was chosen with hindsight from current volume (survivorship) and includes tokenized stocks and gold with under a year of history; the symbols are highly correlated, so the 60 %-of-symbols test is closer to one test than twenty; `holdout_prior_runs` is 0 for both runs and the holdout was never evaluated (no survivors).

**Self-critique.** Fragile: run time is dominated by a startup that re-checks every klines file over the network (about 5 min for 40 files); `run` does not write `report.md` (the separate `report` command does); the report's "Data gaps" prints one line per file even when nothing is missing. Assumed: the thresholds (60 %, 30 trades, 0.95, 60/20/20) are starting values with no measured error rate; zero survivors may partly reflect the strict stage 2 in a falling validation segment rather than the absence of any edge (the funnel was not changed after seeing it, by ruling). Untested: stage 3, stage 4 and the 15m deep pass on real data (no idea reached them; they are covered only by the synthetic planted-edge tests); wrappers other than `$003` / `$007`; `fetch` resume after a mid-download crash on real data.

**Open questions for the operator** (spec section 7). (1) Coins: the Top-20 by volume at run time is what ran (default yes); add the coins the bot trades, and drop tokenized stocks and gold from the list? (2) With "no edge" on both runs, the proposed next step is the learning loop on a smaller, honest target (cost-aware exits, filters on the existing T01 signal) rather than new strategies: confirm that direction. (3) Different thresholds would be a new, separately recorded run, not an edit of these two: do you want one (for example a relaxed stage 2) and on which data?

**Next session starts at** sub-project 3, the learning loop, using the lab as its validator (every change it proposes must pass the funnel and null calibration before it may touch anything). Nothing links the lab to the money-gate and nothing in this work trades.

## 2026-11-07 · A003 DeFi Flow Intelligence: docs-first design (BUILD-NEW agents/A003_*/{agent.yaml,README.md,config/*,docs/*,BUILD_LOG.md}, config/sources/a003.yaml; MINOR-FIX config/agents/registry.yaml, AGENTS.md fleet row)

**Goal.** Reviewed design before code. Research report `reports/A003 DeFi flow design review.md`; operator's 145-source registry kept as roadmap (`docs/source-registry-D001-D145.md`), ~12 sources in Phase 1.
**Decisions.** maturity `implemented` (not `planned`), confidence withheld (0.60 policy cap), FLOW-01 quantity-based (dTVL = P+F+C), v1 detectors FLOW-01/DRAIN-02/STABLE-05, tier none, trust 1, ns `defi`. AGENTS.md row: "(reserved)" removed so the sentinel parser sees it; status `scaffold` in manifest, registry and table.
**Not done.** No code/tests/adapter; `sources/README.md` S135+ merge and A001 ownership of S075/S102/S103/S104 untouched (operator call); docs/manual not yet updated beyond what is listed in PROJECT_STATE.
**Self-critique.** All source limits unverified; formula and history rules are our derivations; sentinel acceptance of `secrets`/`budget` keys depends on the run below.
**Next session starts at** A003 BUILD_LOG step 2 (rate-limit probe), then fixtures + first test.

## 2026-11-08 · A003 DeFi Flow Intelligence: offline build + kernel wiring (BUILD-NEW agents/A003_*/{core,sensors,ingestion,validation,normalization,store,detectors,tests,cli.py}, bootstrap/adapters/a003.py, bootstrap/tests/test_a003_adapter.py; MINOR-FIX bootstrap/wire.py, bootstrap/tests/test_wire_fleet.py, config/agents/registry.yaml, AGENTS.md row, .gitignore)

**Goal.** Build A003 from docs to a tested offline agent on the kernel. **Result.** status `partial` (manifest, registry, AGENTS.md row all match), `kernel_wired: true`, `runtime_verified: false`. 3 muted v1 detectors; 24 new tests; sentinel PASS; 205 passed in agent+bootstrap+security+tests suites. **Not done:** live poll, backtest, bus events/relay, MIGRATE-03/UTIL-04, ex_looped, seasonality. Details and self-critique in `agents/A003_DeFi_Flow_Intelligence/BUILD_LOG.md`. **Next:** first live poll to verify DeFiLlama payload shape.

## 2026-11-08 (later) · A003 real-data run, hardening, calibration (see agents/A003_DeFi_Flow_Intelligence/BUILD_LOG.md)

Live-probed DeFiLlama/DexScreener/yields; fixed 8 gaps found (negative balances, 31 MB payloads, paid bridges, no DexScreener history, spoofed stablecoin symbols, partial-day tail, whole-history baseline, noisy CLI); hardened sensors; calibrated FLOW-01 on 249 real protocols (test false-alert 0.35%/protocol-day, recall 51% of hacks, not better than naive USD-TVL rule). Detectors stay `implemented`/muted; promotion is the operator's call. `runtime_verified: true` for A003. Tests: 52 agent + 4 adapter.

## 2026-11-28 - A003 check-up (MINOR-FIX live/supervisor.py + tests, agents/A003_*/{agent.yaml,config/detectors.yaml}; data correction docs)
- A003 had no scheduler after reboot (detached `cli watch` gone, shadow ledger 0 rows): added job `a003` (hourly, slow lane) to the supervisor.
- Manifest claimed MIGRATE-03 / UTIL-04 `implemented` with no code: removed from `evidence.detectors`; config marks them `planned`.
- Docs synced (README, detectors, data-contract, AGENTS row, PROJECT_STATE, manual, teams, sources).
- Fragile: the supervisor itself must be running (it was not: last heartbeat 2026-11-09); one failed source retries the whole poll. Untested: long-run behaviour of the hourly job.
- Open: widen beyond 15 protocols (30 labels would otherwise take about 1.5 years, estimate); A001 source ownership.
- Next: label shadow outcomes (`cli shadow --label`).
- MINOR-FIX (store/db.py + regression test): each poll left its partial-day row behind, so FLOW-01 said cannot_be_determined for 14/15 protocols. A new batch now supersedes rows from its first ts. Live re-poll: FLOW 14 none_observed (was 1), DRAIN 34 (was 6). 99 tests (A003 + adapter + relay + live) pass; sentinel A003 PASS (fleet HOLD is T03, not from this change). Shadow results from 2026-11-27/28 polls before the fix are unreliable.

## 2026-11-29 - A003 live check (MINOR-FIX agents/A003_*)
doctor FAIL and permanently-stale pools fixed; supervisor was not running, started by hand (no autostart). Details: agents/A003_DeFi_Flow_Intelligence/BUILD_LOG.md.


---

## 2026-11-29 - A005 v2: two tiers, spot + USDT perpetuals, /market page (BUILD-NEW / REFACTOR / MINOR-FIX)

Branch `feat/a005-v2` (worktree `.claude/worktrees/a005-v2`). Audit: `docs/superpowers/specs/2026-11-29-a005-hardening-design.md`; approved plan: `docs/superpowers/plans/2026-11-29-a005-v2-two-tier-spot-futures.md`.

**What changed.**
- A005 `core/` REFACTOR: Top-50 light (price, 1 min / 24 h change) + full data only for BTC, the selected coin and T01's coins (cap 5 besides BTC); live SUBSCRIBE/UNSUBSCRIBE on one socket. BUILD-NEW `core/futures.py` (mark, index, funding; full: book, liquidations, open interest, long/short).
- MINOR-FIX connectivity: `data-stream.binance.vision` first, `stream.binance.com:443` fallback, 20 s handshake timeout (`:9443` failed and a 13 s handshake was measured from this network, one try each).
- MINOR-FIX truth: a gap over 5 s no longer becomes flat zero-volume bars (a probe showed that alone gave volume z 6.47, a false burst); klines and book go stale separately; `realized_vol` needs the whole window; relative strength is unknown when BTC is stale.
- Events: `a005.market.volume_burst` replaces the misnamed `volatility_burst` (old files still relay under the old type); events carry their inputs and `observed_window_s`; relay `coverage.complete` is true only for a fully observed window; thin liquidity needs spread >= 1 bps.
- `doctor` checks each stream endpoint; `--require-live` fails on a stale snapshot. `bootstrap/prune.py` deletes relayed A005 event files older than 14 days.
- BUILD-NEW dashboard `/market` (`app/market/`, `components/MarketView.tsx`; reuses `TradeChart`).
- Docs: A005 README / agent.yaml 0.2.0, registry domain, AGENTS.md A005 row, manual 02 and 06, sources S002, teams docs.

**Measured (one run, 600 s, this laptop).** First live 2.9 s; snapshot interval mean 1.000 s, p99 1.012, max 1.014; age p99 0.99 s; daemon CPU 1.7 % of one core; working set max 42 MB, private 32 MB; spot, futures market and futures public live in 52/52 samples; priced light coins min 47 / mean 49.7 of 50; 44 of 44 perpetuals marked; full data after a selection 1.9-3.9 s (3 switches); no connection or parse warnings. `live.json` 22.6 KB.
`/market` was checked in the browser (click to select, desktop and 375 px, no overflow); two 500s during a dev-server recompile did not recur in 150 requests.
Tests: 511 passed (A005, bootstrap, security, architecture, T01, orchestrator, live). Sentinel: A005 PASS trust 1; fleet HOLD for T03 only (unchanged).

**Self-critique.**
- *Not verified:* network cut and recovery on the real feed (needs the adapter disabled); the desktop app running this code; `next build`; T01 running against the new snapshot (unit tests only); a `volume_burst` from the live daemon (checked end to end with synthetic bars; the 10 minute run produced no events); a non-zero liquidation (all observed windows read 0).
- *Assumed:* the 60 s light-silence limit rests on one 90 s sample (max gap 43 s); 5 s gap, 1 bps floor and 14 days are chosen, not measured.
- *Fragile:* the slow disk made the first dev compile 54 s; the `/market` chart connects from the browser to `stream.binance.com:9443` (`lib/binance.ts`, unchanged), which failed once from Python today.
- *Process:* the futures tests were written together with `futures.py`, so they were never seen failing; the live run is their independent check.
- *Behaviour changes:* detectors now watch only full-tier coins (far fewer events); T01's coins are cut from the full tier if more than 5 are wanted (it then uses its REST fallback).
- `runtime_verified` stays **false**.

**Open for the operator.** Autostart without the desktop app (task scheduler = system setting, not done); detector backtest on `data.binance.vision` 1 s klines (needs a download go-ahead); add-ons E1-E8.


## 2026-11-29 (cont.) - A005: add-ons E2-E4, remaining verification, replay tool (BUILD-NEW / MINOR-FIX)

**Built.** `flow` (buy minus sell from `aggTrade`, restarts on a missing trade id; $100k+ orders), `core/depth.py` (largest resting orders and USD within 0.2 % / 1 % from a 1000-level book every 20 s; a band the book does not reach is null: BTC's 1000 levels reach about 0.5 %), `overview` (Top-50 breadth and movers), `cli snapshot` shows all tiers, `core/replay.py` + `cli replay` (measures the burst detector: mean/stdev z against median/MAD z, label fixed in the module, threshold chosen on earlier days and judged on later ones). `/market` shows all of it. MINOR-FIX `dashboard/frontend/lib/binance.ts`: market-data host first, `:443` fallback (affects `/desk` too). E1 (timeframes, EMA/RSI/VWAP) was already in the chart `/market` reuses.

**Measured / verified live.**
- Outage (injected: real sockets closed and refused for 36 s; the network adapter was not touched): within 7 s every value was null; data back 15.4 s after reconnecting was allowed; no event was produced by the outage.
- 29 min run, 5 full coins: no connection, silence, parse or REST warnings; flow observed 900 s without a missed trade; liquidations seen on all five; 8 `volume_burst` events, all relayed with `coverage.complete` true; CPU 5.0 % of one core, private memory 33 MB.
- T01 (test instance from the worktree, paper, port 8001, no keys): `price_source` a005; switching its coin to DOGE gave DOGE full data and kept `price_source` a005.
- `next build --webpack` passes with `/market` and `/market/data`. Turbopack refused the worktree's linked `node_modules`, so the default build is still unrun.
- `/market` in the browser: desktop and 375 px, no overflow or cut text.

**Self-critique.** `replay.py` and `futures.py` were written together with their tests, so those tests were never seen failing (the rolling z is checked against the live feature, which is independent). Flow, depth and overview tests were seen failing first. The depth poll adds about 64 KB per full coin per 20 s on a slow link. Some live bursts rest on tiny volume (BTC z 5.4 on 1.8 against a 0.11 baseline): the detector is noisy and stays `implemented`.

**Not done, and why.** Replay on real history: needs a download go-ahead (150 files, 261 MB: BTC ETH SOL XRP DOGE, 2026-10-29..11-27, data.binance.vision). Desktop app run and default `next build`: need the merge. Autostart outside the app: a Windows setting. A cut of the actual adapter. A paper exit firing on a live position (no position opened). Add-ons E6-E8 (price alerts, history store, other exchanges) were planned as later / not now.
Tests: 531 passed (A005, bootstrap, security, architecture, T01, orchestrator, live). Sentinel: A005 PASS, fleet HOLD for T03 only.


## 2026-12-02 - Research: boom study on ETH (1 yr), BTC (2020-2026), top-5 coins (5 yr) (BUILD-NEW research/, no agent changed)

Offline research, nothing alerts or trades; A005 untouched by it. Folders: `research/boom` (15-coin study), `research/eth`, `research/btc` (whales, smart money, record-only `watch.py`), `research/master` (top 5, 5 years). Entry point: `research/master/MASTER_REPORT.md`.

**Bugs found and fixed (each with a test written first):** joined events showed a small member's time beside a big member's move (8% of events); booms below their own minimum (3%); prices rounded to 2 decimals (cheap coins); moves across data holes counted; hindsight thresholds in the whale study; a trimmed boom's footprint blocking a neighbouring boom (SOL 2023-06-10); crash when a year had no alerts; empty Coinbase XRP candles read as "0 % move".
**Corrections to what I told the operator earlier:** "43 % of booms follow within 24 h" lacked its baseline (34 % by chance); "11 Sep move began before CPI" was wrong; the "5 Feb exchange gap" was bug #1; two whale results and the "74 % up" signal were hindsight artefacts; the ETH early-warning figures fell after the fixes (3.4x to 2.7x, calm hours not significant).
**Holdout use:** top-5 pooled test opened once; BTC-only detector test opened twice (first on buggy labels); ETH early warning once. 2025-26 BTC and 2025-12..2026-11 ETH were seen before, BNB/XRP/SOL are the clean coins.
**Result:** 33,951 booms and 12,800 joined events checked against raw candles (0 mismatches), 5 coins agree with another exchange. Pooled 4 h warning on 2025-26: 24.2 % vs 4.1 % base, but a plain "widest 24 h range" rule gets 25.7 %; direction 55.9 % pooled (3 of 5 coins pass); smart money and whales do not help. Not verified: money after costs on these runs, US-release effect beyond ETH's one year.
**Open for the operator:** whether to keep `research/btc/watch.py` running hourly (record-only forward test); nothing is committed or merged.


## 2026-12-02 (cont.) - Research: improvement experiments on the early warning (BUILD-NEW research/improve, MINOR-FIX research/btc/watch.py)

107 experiments on 2023-2024 (`research/improve/PLAN.md`, `REPORT.md`): no feature group (including Deribit implied volatility) beat the 24 h-range rule on the 3 %+ warning. Two candidates passed on development years (volatility-adjusted 4 h warning; 4 h direction with futures positioning). 2025-26 was opened once for them (`holdout_log.jsonl`): **both failed the pre-written rule**, the direction one narrowly (CI low 51.3 % vs rule 51.6 %). Neither is adopted. Both run record-only in `research/improve/shadow.py` (not scheduled).
**MINOR-FIX.** `watch.py` judged an hour 5 h later although a 1 h-timeframe boom needs up to 12 h; outcomes could be written as "no boom" too early. No row had been judged yet.
Self-critique: 2 winners in 107 tries can be chance; E10 and the E8 rival rule were added after seeing earlier results (recorded in PLAN.md); no money test.
Tests: research/improve 9 passed, research/btc 10 passed.

## 2026-12-02 (cont.) - Research: five never-seen coins (BUILD-NEW research/improve/{unseen.py,tune.py,test_unseen.py}; MINOR-FIX unseen.py)
- Operator: "download, test, tune, tell me the state". ADA, LINK, AVAX, LTC, DOT from data.binance.vision: 12,095 files, 0 checksum failures, 740 MB (git-ignored). 38,469 booms, 0 mismatches against raw candles, 0 missed.
- Tuned on the five old coins, 2023-24 only: W2 (base+HAR trees) AP .168 -> .180; D2 (C=0.003) 55.5 -> 56.05 %. Rules written in PLAN.md before any model ran on the new coins; opened once (holdout_log.jsonl).
- Fixed before opening: the direction competitor in unseen.py lacked the preregistered "training majority" (test written first). Rehearsal on old coins reproduced all four dev numbers exactly.
- Result 2025-26: all four FAIL. Warning W 22.1 % / W2 24.4 % right against a plain rule's 20.9 % (gain CI includes 0; any hour 3.7 %). Direction D 50.8 % / D2 50.9 % against 51.6 %. The 2023-24 direction edge (56 %) held on new coins but not in the new period. The earlier "sure 30 %" hint did not replicate.
- Self-critique: same period and market as the earlier study, only the coins are new; positioning data is thin in 2022 for old and new coins alike; AP was above the rule in all four years, which is a hint and not a pass; fees and money were never tested.
- Open for the operator: whether to build a plain "chance of turbulence" meter (no direction claim); whether to commit. shadow.py unchanged and not scheduled; no tuned model added.
- Next session starts at research/improve/REPORT.md.

## 2026-12-03 - A005: turbulence meter (BUILD-NEW core/meter.py, tests/test_meter.py, research/improve/meter_check.py; MINOR-FIX daemon, state, snapshot, cli, config, MarketView.tsx)
- Operator: list what A005 does and build the meter offered on 2026-12-02. Size of movement only, no direction.
- Definition and pass rules written in research/improve/PLAN.md before measuring. Test first (8 meter tests, 2 daemon/CLI tests).
- Checked: levels rise every year 2023-2026 on 10 coins; high+ beat calm in 40/40 coin-years; two coin-years recomputed with pandas, identical. Live run: 5 full coins got a meter; BTC 24 h range matched an independent fetch.
- Self-critique: the stated frequency drifts between years (very high said 75.7 %, 53.5 % happened in 2023); the history it was checked on was seen before; only 10 large coins were checked, the meter also runs on any selected coin; it fetches about 18 pages of candles each time a coin is newly selected; it is the old simple rule, not a new prediction.
- Not done: no event or alert, no meter for the light Top-50, nothing committed.
- Next session starts at agents/A005_Market_Data_Intelligence/README.md.

## 2026-12-03 (cont.) - Research: order book / liquidation recorder (BUILD-NEW research/improve/{record.py,test_record.py})
- Operator: "yes, build it". Evaluation rules written in research/improve/PLAN.md before any data.
- Runs A005's own daemon on five fixed coins with separate files, writes one row per coin per minute. A005 itself unchanged; no raw ticks kept.
- Verified: 4 tests; 3.5 min live, 60 observed seconds per full minute, ranges inside Binance 1 m candles.
- Self-critique: collects only while running (nothing restarts it); the snapshot lists only 10 large orders per second; spot order-book history cannot be back-filled; nothing may come of this data.
- Not done: not scheduled, not started for the operator, nothing committed.

## 2026-12-03 (cont.) - A005: onset study, practical investigation, two fixes (BUILD-NEW research/improve/onset.py; MINOR-FIX core/futures.py, cli.py)
- Operator: finish what is pending, investigate A005 hard, fix, commit and push.
- Minute-ahead warning (recipe registered 2026-11-30, unchanged, 10 coins, test 2025-26): boom 4-6x more likely after an alert, direction right 62-67 % among booms, but 81-90 % of alerts have no boom and the move toward the alerted side is about zero even before cost. Just-started trigger (1 % / 2 % in 5 min): continued 51-52 %, -0.30 % to -0.39 % after cost. 400 BTC trigger rows recomputed from candles: 0 disagreements.
- Found live and fixed (test first): 1000x perpetuals showed bid/ask/book/open interest 1000 times off the coin's mark price (PEPE). `doctor` said OK without checking either futures stream.
- Live cross-check against Binance REST (70+ checks): prices, 1 m volatility, volume baseline, 1 m trade flow, large trades, futures mark/funding/open interest/long-short, meter range all agree. The differences seen were timing, and the 24 h open differing between Binance's own socket and REST. The run ended early on a DNS failure; light tier and marks were re-checked afterwards.
- Self-critique: investigated on one evening's market; liquidations, THIN and a real adapter cut were not re-tested; the 1000x bug had passed every earlier check because no 1000x coin was ever selected.
- Open for the operator: burst replay on history (download needed), merge into main for the desktop app, autostart.

## 2026-12-04 - A005: burst detector replayed on real history (data download approved by the operator; MINOR-FIX docs, comments, manifest note)
- Download: 150 files, 261.3 MB, data.binance.vision spot 1 s klines (BTC ETH SOL XRP DOGE, 2026-10-29..11-27), all checksums matched, every day 86,400 rows. Git-ignored.
- `cli replay` (label fixed in replay.py beforehand): held-out 9 days, z>=5 (live) 15.0 % hits of 3,693 events; z>=20 (chosen on train) 22.6 % of 469; base 6.2 %. Median/MAD worse. Recounted with separate pandas code for XRP and BTC: identical.
- Decision not taken here: DET-MKT-BURST-01 stays `implemented` and `burst_z` stays 5. Promoting or retuning it is the operator's call; 77-85 % false and no comparison with a plain volatility rule.
- Process: the first run was killed by a sleep and a restart; the run script (outside the repo) now saves each coin as it finishes.
- Next: merge into main.

## 2026-12-04 - A015 v2: early warning + measured outcomes (branch feat/a015-v2, uncommitted)
- Operator: build all proposed ideas and the pending work, in chunks, researched, tested, documented. Design and chunk plan in one file: docs/superpowers/specs/2026-12-04-a015-v2-design.md (approach chosen by the builder).
- BUILD-NEW: core/{watcher,outcomes,coin_map,watch_plan}.py, detectors/{signals,derivatives}.py, tools/{http,prices,watch_sources}.py, tools/sources/exchange_state.py, config/watch.yaml, 7 event schemas, bootstrap/crosscheck.py, tests.
- REFACTOR: tools/text_feeds/announcements.py, detectors/status_change.py. MINOR-FIX: ccxt_market_poller (perpetuals), cli, event_log, pending_listing, relay + relays/a015, risk_flagger, supervisor (2 jobs). data correction: agent.yaml 0.2.0, registry, AGENTS.md A015 row, docs.
- Defects found and fixed: halts on OKX/Gate/Coinbase/Bitget never seen (gated on the system-status flag, read only `status`); Binance announcement URL returned 400 and looked like "nothing"; `pending` listed futures/stock notices and words like IPO as coins (23 -> 0); unicode titles crashed a cp1252 console; an event id repeated when the same market list recurred; ticker case (xANT/XANT). Found in own review: a slow watch could name its event file before a newer one and be skipped by the relay for ever; a failing outcome sample could starve the rest.
- Changed on purpose, tests updated with it: STATUS_CHANGE no longer depends on has_fetch_status; A015 produces 11 event types.
- Verified live (worktree memory only): doctor --live 16/17 exchanges (Bitstamp failed; Bybit answered this time), watch 17/17, 50 scheduled removals, relay 50 -> librarian 50, sentinel A015 PASS. Backfill: 54 coins / 13 announcements, median 24 h -20.5 % (-21.8 % vs BTC); one sample (QUICK) checked against raw candles.
- Self-critique. Fragile: title parsing; three undocumented Binance web endpoints (announcements, product tags, coin list) can change without notice. Assumed: a USDT market is the one to flag for an asset-level delisting. Untested: no new announcement, tag or wallet change has yet occurred live (only baselines and synthetic transitions); the supervisor has not run these jobs; wallet events may be noisy (unknown volume); risk flags from a real Binance announcement not seen. Outcomes: delisted markets may lack late candles (survivor bias, shown as "no data"); same-announcement coins are not independent.
- Not built: T01 reading pause flags (funds boundary), A001 on-chain check (coverage too sparse), Telegram/Gate WebSocket (REST chosen), pushed alerts (maturity gate), dashboard page.
- Open for the operator: commit and merge? (the running supervisor uses main); may T01 read pause flags?; add bybit back to config/bus.json after it stays reachable?
- Next session starts at agents/A015_Exchange_Listing_Delisting_Intelligence/README.md.

## 2026-12-05 - A015: events everywhere, live feed, weaknesses, T01 pause flags, gated alerts (branch feat/a015-v2, uncommitted)
- Operator: build the four items left out, fix the three weaknesses, report ongoing and upcoming events on any exchange. T01 pause flags: operator's yes to the 2026-10-29 S2b design.
- BUILD-NEW: core/{calendar,evaluate}.py, tools/listener.py, consumers/alerter.py, T01 backend/safety/pause_flags.py, 2 event schemas (listing.scheduled, exchange.maintenance), CLI events/listen/evaluate. MINOR-FIX: article-body reading, Binance second list path + field canaries, stale-snapshot re-baseline (7 days), crosscheck --onchain, relay per-exchange maturity, supervisor (listener keep-alive), T01 bot entry condition, config/bus.json 16 exchanges.
- Found in own testing and fixed: Binance 429 was followed by a second request and, on a first read, would have marked unread notices as seen for ever; evaluate's first version counted "not trading" as proof even for pairs that never existed, and dropped unreadable or undated claims silently.
- Verified: platform + A015 466 pass before the last fix (A015 144 + bootstrap pass after), T01 107, sentinel A015 and T01 PASS. Live: events calendar, 8 real wallet changes, Gate WebSocket (4 messages), supervisor keep-alive, drill with real current notices (19 announced delistings, relay 104 -> librarian 104, alerter 0). evaluate: 253 of 253 Binance claims confirmed (partial history, rate limit).
- Self-critique. Fragile: three undocumented Binance web endpoints; article layouts of KuCoin/Bitget/OKX; listener and poller both write event files (a tiny window where the relay could pass one by). Assumed: a USDT market is the one T01 trades. Untested: a real Binance announcement reaching a flag live (unit-tested only); a new Gate notice arriving while listening; the supervisor running all jobs together; the Windows notification (nothing is promoted). Accuracy says nothing about missed delistings.
- Not built: Telegram (t.me unreachable here), dashboard page. A001 check built but has no data to work with.
- Open for the operator: commit and merge? promote DELISTING_ANNOUNCED for Binance? A001 ingest times out every run - separate task.
- Next session starts at agents/A015_Exchange_Listing_Delisting_Intelligence/README.md.

## 2026-12-05/06 - A015: review of the whole diff, defects fixed (MINOR-FIX)
- Operator: "fix bugs, catch its mistakes"; ran `events` themself. Inline review (code-review, medium), each finding reproduced, test first.
- Fixed: delisting time shown as 00:00 although the article states 08:00/10:00; a withdrawal deadline (or margin close) taken as the delisting time; OKX table and single-pair layouts unread; "(UTC)" parsed as a coin; refused Gate subscription reported healthy; first-read article failure never retried; events: ongoing listed as upcoming, rows wrapping, no stale-data warning; torn alert line crash.
- Verified live: KuCoin, Bitget, OKX current notices give the stated times; 321 platform+A015 tests.
- Self-critique: time parsing is a set of patterns for today's layouts; the two earlier "events" outputs the operator saw held the wrong hours.

## 2026-12-06 - A015: DELISTING_ANNOUNCED promoted for Binance (data correction: agent.yaml; tests updated with it)
- Operator said "ok" to promoting it for Binance only, offered on 2026-12-05 with partial evidence. Re-measured on the full run before acting: 160 announcements, 583 claims (54 assets, 529 pairs), 583 confirmed, 0 wrong, 0 unverifiable.
- Effect: such events carry maturity validated, so consumers/alerter.py delivers them (alerts.jsonl + Windows notification). Other exchanges and detectors unchanged.
- Verified: 484 platform+A015 tests, sentinel A015/T01 PASS, notification script run once with a TEST text (exit 0, no error; its appearance on screen not observed). Live refresh: 43 sources read, bybit failed; KuCoin hours correct.
- Self-critique: precision only. Recall, the stated hour, and calibration (no confidence score) are not measured; AGENTS.md section 10 asks for calibration, which does not apply without a score. The labels come from the exchange's present market list.

## 2026-12-06 - A015: seven ideas built one by one, each fact-checked at once (BUILD-NEW, MINOR-FIX)
- Operator: build all seven ideas in chunks, research each, check each immediately. Design: addendum "Round 3" in docs/superpowers/specs/2026-12-04-a015-v2-design.md.
- BUILD-NEW: core/{annotation,board,canary,followers,mine,filelock}.py, tools/history.py, config/golden.yaml, CLI fast/board/follow/events --mine/outcomes liquidity, supervisor lane `quick` + job a015fast. MINOR-FIX: watcher/poll_status locking, outcomes (volume, listing anchored at the open), detectors take own evidence, relay carries `own_evidence`.
- Defects found by checking each result against real data, then fixed with a test first: (1) liquidity volume included the announcement hour, which produced a false "significant, reversed" result; (2) the board counted one delisting's side effects as separate signs, counted removed Binance pairs as trading, and counted a sign that is common (Gate wallets) as information; (3) the parser watchdog never fired on a reworded layout; (4) a coin named FOR cut the coin list of 6 Binance notices; (5) concurrent status writes lost ~90 of 120 entries; (6) three of my own checks were wrong (an `or True` assertion, hand counts, a hand filter) and were redone.
- Measured (descriptive): see README "What A015 has measured about itself". Headline: Binance spot listings from the first tradable price median -7.2 % at 24 h (34 coins) while the first 5-minute candle is +30.7 %; delisting size is not explained by liquidity (p 0.12); no tight spread of delistings between Binance and OKX (30 shared, 5 within 30 days).
- Verified: 222 A015 tests, 548 platform+A015, T01 107, sentinel A015/T01 PASS; fast path 15 s to detect + 1.7 s to the brain on real notices; board's two coins re-fetched from the exchanges; follow dates matched raw titles.
- Self-critique. Fragile: Binance listing/ delisting stats come from one exchange and ~13-32 occasions; the board's "independent kinds" are my grouping; golden articles will rot when an exchange removes them (then the source goes red, by design). Assumed: a 2-minute poll stays under Binance's limit (48 requests at 3/min were fine). Untested: the quick lane running beside the other lanes in the live supervisor; `board --check` (no history yet); listings on exchanges other than Binance; KuCoin history.
- Not done: nothing is committed or merged; the running supervisor still uses main.

## 2026-12-06 - A015: final audit of everything built (test, tune, investigate) (MINOR-FIX)
- Operator: "test and tune, fix errors, final checkout, investigate everything".
- Static: ruff on all changed files (3 unused imports fixed, 1 pre-existing left), compileall, architecture tests, no upward or cross-agent imports, every documented command exists and answers --help.
- Real concurrent run of the supervisor lanes (fast + quick in two threads, real subprocesses and network, two real notices made new): all 10 jobs ok, fast check relayed 16 reports in 26 s, no lost status entries, locks cleaned, listener started and stopped.
- Tuning from measurement: the 5-minute `watch` and 243 s `poll` were network time, mostly one Gate endpoint (93 s) and 3,832 option markets; Gate now spot only, OKX spot+swap (poll 243 -> 56 s, all three jobs together 61 s). Per-source seconds are now printed by `watch`.
- Found by reading cli.py: `doctor --live` called the golden articles "unreachable" (KeyError); `pending` counted Binance's removed (BREAK) pairs as listed. Fixed with tests first.
- Re-run after the parser changes: DELISTING_ANNOUNCED on Binance still 160 notices, 583 claims, 583 confirmed, 0 wrong; the promotion stands. End to end after promotion on real Binance notices: 17 validated alerts, 133 events correctly held back, 17 pause flags.
- Verified: 226 A015 tests, platform+A015 run again below, T01 107, sentinel A015/T01 PASS.
- Self-critique: the supervisor itself (not its lanes) was not run for hours; the Windows notification was exercised only with a TEST text; Gate perpetual listings are now unwatched by choice; the board and `follow` rest on one or two exchanges' history.

## 2026-12-06 - A015 v2 merged into main
- Operator: "yes, merge". Three commits (T01 pause flags; A015 agent; platform + docs) on feat/a015-v2, merged into main with a merge commit. main had not moved (dccbd42) and its uncommitted dashboard files were not touched. Not pushed (not asked).
- Open: restart the supervisor (stopped since 2026-12-04) to run the new jobs; first poll re-baselines snapshots older than 7 days; the first `watch` of each source is a baseline.

## 2026-12-07 - A015: first live round checked, state file corrected (data correction)
- Operator: check `events` shows good live data, check the push, finish anything left and push.
- Supervisor (operator restarted it 11:54 UTC): A015 poll, watch 23/23, fast 8/8, relay 58 events, consume, prune, A002 scan all exit 0 / 10; 0 problem lines; Gate listener healthy; 46 sources read, only bybit failing. No alerts (no new Binance delisting notice).
- No market-list changes on Binance/OKX/Coinbase since 2026-12-06: checked by comparing the two snapshots directly (the diff is not silently broken).
- Forward check of an announcement: KuCoin's 12 assets announced for 2026-12-07 08:00 UTC all traded on 12-06 and none trades now; no other asset left.
- origin/main matched local main before this commit. Left alone, not mine: uncommitted dashboard files, survival-arena and A013 documents, scan_before.txt, branch feat/survival-arena.

## 2026-12-08 - T01 tuning 1: paper fee gate and stop cap (branch feat/t01-fee-gate, NOT merged; MINOR-FIX risk.py, paper_engine.py, bot.py, config.py)
- A paper entry needs a target >= 3 round-trip fees (0.6 %); a reflection-widened stop is capped at reward/risk 1.5. real_engine.py and its path untouched.
- Why: 11 of 22 past targets were under the fee; atr_stop_mult had reached 3.0 = the target. On 1 m only 3 % of BTC candles pass the gate, on 15 m 72 %, on 1 h 97 % (2024-2026), so T01 on 1 m will hardly trade.
- 112 T01 tests pass. The gate would have blocked 20 of the 22 past trades (-19.08 of -29.15); the 2 others predate ATR stops.
- Self-critique: paper and real entry rules now differ (real is locked); 3x and 1.5 are chosen, not measured.
- Still open: positions unmanaged while the app is closed; self_tune only ever raises net_threshold; active timeframe is still 1 m (operator's call).

## 2026-12-08 - T01 tuning 2: app off closes paper trades, entry bar two-way, review fixes (branch feat/t01-fee-gate, NOT merged; MINOR-FIX)
- Operator: app closed = trade closed; the entry bar must not only rise. The desktop app force-kills T01, so leftovers are booked on the next start at the last price seen (service heartbeat older than 60 s).
- self_tune judges the last 20 trades (threshold 1.0..2.5); relax_if_idle lowers it one step per silent day (adx_min and factor weights only after 7), never during a halt, a pause flag or while the fee gate is what blocks.
- Independent review found a Critical: a second instance could lose paper money (double payout, stale balance in memory). Fixed: close only if still open, wallet re-read before every change.
- 129 T01 tests, platform suites pass.
- Open for the operator (funds boundary): paper now has the fee gate and stop cap, the real path does not, yet paper trades feed the real unlock gate. Apply the same rules to real_engine, or leave it?

## 2026-12-08 - News and chain now reach the bus, the brain and T01 (branch feat/t01-fee-gate, NOT merged; BUILD-NEW relays a001/a002; MINOR-FIX supervisor, risk_flagger, librarian, manifests)
- Operator: "very important". Neither A001 nor A002 published anything.
- Found: A001 resumed from its checkpoint at 60 blocks per 30 min, so on 2026-12-07 it was still storing 2026-08-10 blocks; its exchange-flow rollup had never been scheduled. Now: newest window (--backfill) + rollup of the last hour.
- A002 -> a002.news.narrative (crypto assets only, record). A pause of new entries for 6 h only for hack/fraud/sanctions/bankruptcy/delisting, believed, >= 2 sources, confidence >= 0.7, fresh: 1 story in ~1200 would have qualified.
- A001 -> a001.chain.exchange_flow (record only: unvalidated, and Ethereum not Bitcoin).
- Checked on copies of real data: 5 current blocks fetched; 8 real stories relayed and filed; no flag. 332 platform tests.
- Self-critique: backfill takes the chain tip without confirmations (reorg risk); coverage is partial by design; the old August-December gap stays; news pause is unmeasured and only ever blocks.

## 2026-12-08 - Daily trend paper tracker (branch feat/t01-fee-gate, NOT merged; BUILD-NEW T03 scripts/trend_paper.py; MINOR-FIX supervisor)
- Research first (operator): funding-rate carry on BTC measured from Binance: 30.6 % in 2021, 5.1 % 2025, 3.2 % 2026 before costs - not built. Market making needs order-book simulation we do not have - not built. Daily trend rules passed research/trend (branch feat/survival-arena) - built as a local paper tracker.
- SMA50, MOM28 and HOLD, 1000 paper each, one decision per closed day, 0.15 % per side, diary of every switch. No orders, no keys. Today both rules are in cash.
- Assumed / for the operator: these positions last weeks, so the "app closed = trade closed" rule is NOT applied to them.

## 2026-12-06 - T04 Survival Arena, slices 1-2 (BUILD-NEW agents/T04_Survival_Arena/, docs/superpowers/{specs,plans}; data correction none)
- Goal: operator asked for a survive-or-die bot arena with a cheat-catching grandmaster; approved 50 bots first, 1000 paper each, paper only.
- Built test-first: wallet (fee math copied from T01), diary store, 5 strategies + 4 deliberate cheaters, grandmaster, replay loop, CLI.
- Independent review: no Critical; fixed hostile return / SystemExit crashing the run, class/table/fee patching, infinite price, equity ignoring the exit fee, silent loss of diary rows on interrupt, old runs' cheats shown as current.
- Verified: 39 T04 tests, 51 platform tests; same result twice; 35 flat bots reconcile exactly with the diary (14 held a trade). Real replay of 2880 bars: 0 of 54 in profit.
- Self-critique: fragile - sandbox is copies + audit only (import os, other module globals, hangs are not stopped); fills at the decision close, no slippage; assumed - death floor 500; untested - live feed, long replays, 1000 bots (about 1 s per bar), crash mid-run keeps only flushed rows.
- Open for the operator: merge; what survival means when every bot loses (breeding rule for evolution); register T04 in the fleet table/registry (sentinel does not scan it yet).
- Next session: plan slice 3 (evolution + bots reading the shared consensus).

## 2026-12-08 - T04 slice 3: evolution and crowd-following (BUILD-NEW core/evolve.py, core/generations.py; MINOR-FIX arena, strategies, cli)
- Operator chose the breeding rule: profit survives, other slots half children of the least-losing, half new.
- Built test-first; independent review: no Critical; fixed winners with few trades being dropped, a single random comparison in the exam, zero/negative inputs reading the end of the price file (lookahead).
- Real runs, 8 generations of 1440 bars + 2880-bar exam, 50 bots, 3 periods (2024-01, 2025-05, 2026-06): evolved 926/953/951 vs random mean 857/915/900, beat 5 of 5 each time; do nothing 1000. Diary split per exam trade: price move -0.16..+0.15, fee about 1.8: the gain is fewer trades, not better trades.
- Self-critique: fragile - sandbox unchanged; assumed - 3-trade parent threshold, mutation sizes; untested - other symbols, longer generations, why crowd-followers dominate (not shown to be causal); killed bots drop out of the averages (no cheaters in evolve runs).
- Correction: the 2026-12-06 PROJECT_STATE line never got written (a silent non-match, not checked); added now.
- Open for the operator: merge of feat/survival-arena; longer candles and limit-order fees next (a limit-order model must include non-fills or it flatters).

## 2026-12-08 (cont.) - T04 candle lengths and lessons; daily trend study (BUILD-NEW research/trend/; MINOR-FIX T04)
- 15 m, 3 periods: evolved 946/932/925, all below doing nothing. 1 h lessons vs blind: 953/958/1022 vs 950/982/1028; lessons not shown to help; evolution beat random bots in 1 of 3 periods. One earlier 1 h run was discarded (code changed while it ran).
- research/trend: rules and pass condition committed before running. SMA50 and MOM28 passed (BTC 2019-07..2026-08: 49.4 % / 44.3 % per year, worst fall -58 % / -46 %, holding 32.5 % and -77 %). Robustness in check.py. 2022 was -51 % / -39 %; rules are popular ones (hindsight); BTC and ETH only.
- Connections checked: T03 veto answers (35 s only on a cold cache, over its 20 s limit once); A005 writes only while the desktop app runs; A001 and A002 publish nothing to the bus, so no news or chain signal reaches T01.
- T01 tuning lives on branch feat/t01-fee-gate (its own log entry).
- Next: operator decides the merge of T01 tuning; then a paper trend strategy from research/trend.

## 2026-12-08 (cont.) - Merge into main, app restarted, pushed (operator: apply the fix, commit the rest, push)
- Committed leftovers: dashboard black theme + cube background (tsc clean), A013 arbitrage design/plan. scan_before.txt left untracked.
- Merged both branches (BUILD_LOG/PROJECT_STATE conflicts: both sides kept). 461 platform+T01 and 290 T04+T03 tests pass on the merged tree.
- trades.db backed up (data/trades.backup-2026-12-08.db), app restarted. T01 set to 15 m (on 1 m the fee gate would block almost everything); idle_relax lowered net_threshold 2.2 -> 2.1.
- Seen live: heartbeat, trend paper run, A001 16 and A002 8 events on the bus (the A001 ones are the old August rollups, labelled with their hour). Not yet seen: A001 head capture (queued behind A003).
- Not touched: claude/nasdaq-futures-backtester-187947 (10 commits, another session's work).

## 2026-12-09 - Does any T01 entry threshold pay? (branch feat/t01-threshold-study, NOT merged; BUILD-NEW research/t01_study/)
- Operator asked what to do to raise the score; answered with a test. Rules committed before running; T01's own indicator, signal and risk code replayed on 2024-01..2026-10 BTC, 15 m and 1 h bars, train 60 % / holdout 40 %.
- Result: no threshold (1.0-3.0) is profitable after fees in either half; before fees about 0; random entries with the same exits lose the same 0.2 % per trade. T01's vote does not predict the next 16 bars. Details: research/t01_study/REPORT.md.
- Consequence: the threshold is not the problem, the signal is. T01 on 15 m keeps paper-trading at a small loss per trade.
- Self-critique: BTC only; learned filters not replayed; one long bear-ish holdout; fills at open without slippage in the headline.
- Open for the operator: keep T01's own entries running for the diary, or gate/replace them (for example by the daily trend rules that passed research/trend).

## 2026-12-09 (cont.) - Trend gate test (research/t01_study/PREREG_GATE.md, gate_study.py)
- Gating T01's entries by the daily 50-day condition does not help per trade (-0.20 % before and after); the trend rule alone beats every gated variant on the holdout (+72.6 vs -202.3). Recommendation: replace T01's entry logic with the trend rule rather than gate it.

## 2026-12-09 - Agent coordination audit and first fixes (branch feat/t01-threshold-study, NOT merged; MINOR-FIX supervisor; BUILD-NEW relays/t03_trend)
- Audit, from the bus, source health and code (not from docs): no agent is fused (orchestrator has no fuse); T02 and T04 feed nothing; A006/A007 publish nothing; T03 is not kernel-wired and its veto exceeds its 20 s limit on a cold cache; A002 calls most single-source stories likely_true; A005 only runs while the desktop app is open; A015 cannot reach bybit and its Gate schedule watch fails (the reply has no delisting_time field: removed, or absent while nothing is scheduled - not told apart, guard left as is).
- Fixed: A001 ingest (60 blocks) overran the 900 s job limit, so the flow rollup I added never ran: batch 40 and the rollup always runs; the daily trend verdicts now reach the bus as t03.trend.regime and the brain (checked on live prices: both rules in cash, HOLD long).
- Test result carried in: T01's vote has no edge and a trend gate does not rescue it (research/t01_study).
- Open for the operator: replace T01's entry with the trend rule; merge this branch; A015 Gate watcher; orchestrator fusion (not started).

## 2026-12-10 - Orchestrator, T01 follows it, T03/A015 fixes (branch feat/orchestrator, NOT merged; BUILD-NEW orchestrator/core, bootstrap/orchestrate.py, adapters/readers.py, T01 safety/orchestrator_view.py)
- Operator order: orchestrator first, tested, every built agent connected; T02/T04/A006/A007 left out.
- Orchestrator (design docs/superpowers/specs/2026-12-10-orchestrator-design.md): fusion of every agent's published facts into one assessment per asset (veto, regime, conflicts, gaps, provenance; confidence never averaged); conductor for agent-to-agent questions through the gated, traced bus; adapters added for A005, T01, T03 (7/7 answered on a copy of live data); runs after every bus cycle.
- Independent review: 2 Critical (dead sources still "allow"; a broken pause-flag file meant "no vetoes") and 4 Important, all fixed test-first: allow now needs a fresh trend verdict, live A015/A002/T03 and readable flags.
- T01 (operator approved "if it earns more"): paper entries follow the assessment - buy BTC on allow, sell when the trend is down, whole paper wallet, no stop/target, NOT closed when the app closes (a daily close/reopen would cost ~0.2 % each time). Evidence: research/t01_study (trend rule +75 %/+7 % vs vote -52 %/-38 % on the two halves). ENTRY_MODE=vote restores the old behaviour. Real path unchanged.
- Researched why the vote loses: fee larger than the typical move, lagging indicators whipsaw in ranges, day traders in large studies lose after costs.
- T03: warmed at start; a veto that misses its 20 s limit is logged (only matters in vote mode now).
- A015: Gate sends delisting_time only on pairs that have one (28 of 2116 today, none the day before): guard moved to trade_status. Bybit: api.bybit.com resets the instruments request from this network, api.bytick.com (Bybit's other domain) answers; NOT switched - operator's call.
- A001 for Bitcoin: decided not to add a BTC chain collector now (no evidence it would help the rule); its data is attributed to ETH only.
- Self-critique: the sender check trusts in-process callers; fusion reads every retained event each cycle; ETH can never be "allow"; trend mode untested on a live uptrend (both rules say cash today); T01 trend positions have no stop by design.

## 2026-12-10 (cont.) - Merged, pushed, app restarted; first live problem fixed (operator: apply, push, start trading, fix what breaks)
- feat/orchestrator fast-forwarded into main and pushed; 535 tests on the merged tree. trades.db backed up. start-live.vbs had an uncommitted change by someone else: left alone.
- Live: orchestrator runs after each bus cycle, 7/7 agents answer; T01 reads it; T03 warm-up took 29 s (over the old 20 s limit); no errors in app or supervisor logs.
- Found live: the trend state written by the old tracker had no `want`, and an already-decided day was skipped, so the orchestrator saw "trend unknown" until the next day. Fixed (MINOR-FIX trend_paper.py): the verdict is filled in without trading.
- T01 holds: the SMA50 rule says cash. It will buy when BTC closes above its 50-day average.

## 2026-12-10 (cont.) - Operator: run the old method too
- T01 set to ENTRY_MODE=vote through a local, git-ignored agents/T01_Smart_Binance_Intelligence/.env; the trend rule keeps running in its own paper wallets (T03 trend_paper), so the two do not share money. T01 no longer follows the orchestrator's decision while in vote mode; pause flags still block entries.
- Known from research/t01_study: the vote loses about 0.2 % per trade on average; kept to watch and learn from the trades. Delete the .env line to return to trend mode.
- Verified in the app: T01 scoring (1.7, needs 2.0), no warnings; trend tracker and orchestrator cycles ran.

## 2026-12-12 - ETH and SOL: the trend rule and T01 are no longer Bitcoin-only (MINOR-FIX trend_paper, t03_trend relay, fusion, orchestrate, T01 bot/orchestrator_view, a003 adapter, supervisor)
- Operator: paper-trade ETH or SOL instead of BTC.
- Evidence first (research/trend/PREREG_SOL.md written before the run; fresh Binance daily closes): SMA50 passes the
  pre-registered test on BTC, ETH and SOL. Last 2 years: ETH +42.6 % a year vs holding -36.8 %; **SOL -10.7 % a year**
  vs holding -48.1 % - on SOL the rule only loses less than holding, it does not earn. So ETH, not SOL.
- The trend tracker now keeps a wallet per coin and rule (`BTC:SMA50`, `ETH:SMA50`, ...; old bare keys read as BTC);
  its relay publishes one event per coin (`rule:<ASSET>:<RULE>`, `asset` in the data, absent = BTC); fusion gives each
  coin its own regime; the orchestrator covers BTC, ETH and SOL.
- T01 trend mode works on any covered USDT market, and a held coin is judged by ITS OWN verdict, not by whichever
  symbol is on screen (bug found by a test). A coin the orchestrator does not cover is never bought.
- Live problems found and fixed: (1) the orchestrator ran before the trend tracker (which rode the 2-hourly A002 job),
  so it saw a two-day-old verdict - the tracker now runs first in every bus cycle; (2) the roll call asked A003
  `latest_findings`, which runs every detector and **took 182 s** against the real store (bus limit 60 s) - a cheap
  `store_stats` intent was added and is used for liveness. `latest_findings` over the bus still cannot work.
- T01 (still ENTRY_MODE=vote by the operator's local .env) now trades ETH/USDT on 15 m; A005 feeds ETH.
- Collision: another session was working on A007 in this same checkout and its `git stash` swept up my uncommitted
  bootstrap changes; it later popped the stash, restoring both. Its A007 work and `bootstrap/wire.py` are left
  uncommitted for it; `bootstrap/tests/test_wire_fleet.py` carries both its A007 line and my A003 fix.
- Self-critique: SOL is tradable but its rule is not shown to earn; ETH's 2-year window is one regime; the orchestrator
  reads every retained event each cycle; A003's findings are unreachable over the bus.


## 2026-12-12 - Dashboard live check: /market route, orchestrator page text, rebuild (MINOR-FIX .gitignore, app/market/data/route.ts, app/orchestrator/page.tsx)
- Operator: use the app on real data and fix flaws together. Walked all 10 dashboard pages in the browser pane and compared
  numbers with their sources (T01 :8000, Binance ticker, `data/market/live.json`, `bootstrap.bus_stats`, supervisor state).
  Matching: `/desk` price (16 s cycle lag), `/narratives` (A002 last scan), `/market` after the fix (BTC 47,530 vs Binance 47,522).
- **Defect 1 - `/market` showed "A005 is not delivering live data".** `MarketView` fetches `/market/data`; the route file
  `dashboard/frontend/app/market/data/route.ts` existed only in the a005-v2 worktree: the blanket `data/` rule in `.gitignore`
  hid it, so it never reached `main` (third time this trap bit: T01 `backend/data`, T03 `core/data`). Fix: `.gitignore`
  exceptions for `dashboard/frontend/app/market/data/` and `*.ts`; file copied byte-identical from the worktree (`cmp`).
- **Defect 2 - the running dashboard was an 8-day-old build** (`.next/BUILD_ID` 2026-12-04 21:29). Rebuilt with
  `npm run build` in `desktop/` (4.7 min compile on the F: HDD; `/market/data` now in the route list).
- **Defect 3 - `/orchestrator` said "no fusion module yet" / "trace in memory only" / planner partial.** Fusion exists
  (`orchestrator/core/fusion.py`, run each bus cycle by `bootstrap.orchestrate`); the production bus persists its trace
  (`bootstrap/wire.py:57`). The Fuse row is now derived from the file; Trace row corrected; Plan is "Not built" (router/ and
  workflows/ are empty - the conductor only asks a given question); intro text updated.
- Restart: only the dashboard process was killed (`taskkill /T`); `desktop/main.js` restarted it (26 s) and reloaded the window.
  T01 (no open paper position at the time) and the supervisor were not touched.
- Verified by execution: `tsc --noEmit` clean; all 10 pages 200 one at a time (0.06-7 s); `/market/data` returns the live
  snapshot (age < 1 s, 50 light coins, BTC+ETH in full); `/orchestrator` shows Fuse = Built, Plan = Not built.
- Found, NOT fixed: `/onchain` is the 2026-12-04 snapshot with the oldest stored window (a001.db has blocks up to 26,611,426,
  page shows 25.72M) - a001.db is 660 MB on the HDD and the `flows` step times out; bybit stale since 12-10 (NetworkError);
  `/trace` says the bus has no history and lists A003/A005/T01 as "no bus handler" while home says kernel-wired (unverified);
  `/desk` shows "live feed offline" for a few seconds on first paint; pages take 11-23 s when 10 load at once.
- Self-critique: `next build` ran while the old server was up (no file-lock error this time - assumed safe, not guaranteed);
  the restart relies on `main.js` owning the dashboard process (checked: parent = the Electron main pid);
  `/sentinel`'s scan result and `/agents` were not read in detail.
- Next: operator's call on the `/onchain` / a001.db disk question and the backup push (26 uncommitted files, 1 unpushed commit,
  several belong to another session working on A007 in this checkout).

## 2026-12-12 - A007 from mock to live (operator: finish the incomplete work first; BUILD-NEW ingestion/dumps.py, cli.py, bootstrap/adapters/a007.py; REFACTOR cleaner/cluster/store)
- Goal: close A007's three-month-old gap (`G-A-03`, `docs/teams/06-gap-register.md`) - ingestion was MOCK-only, no CLI, not kernel-wired. Test-first throughout; 11 A007 tests -> 78.
- **Ingestion is HTTPS, not MCP.** S119 publishes every dataset as CC0 JSON dumps on GitHub raw - the same data its MCP server reads, keyless and with no MCP client. `latest.json` (today's publish) and gzipped `snapshot-<YYYY>.json.gz` (one event year). Manifest `tools:` changed `mcp.call` -> `http.get`, the precedent A003 set; hardened after `A003/sensors/http.py` (single-host allowlist a redirect may not leave, dataset names from a fixed table because the name reaches a URL path, size cap, throttle, bounded retry, injectable fetcher so the suite runs offline).
- **The normalizer was written against the mock, not the feed.** Live congress rows carry `member.name` / `transactedAt` / `side`; insider rows carry `insider.name` / `code` / `acquiredDisposed`. Every live row normalized to None. Fixed, and the offline fixtures now emit the feed's exact shape - a fixture in a hand-invented shape is what let the drift live for three months.
- **The correlation detector could never have fired on live data**: it compared congress `"Purchase"` to insider `"Purchase"` by string equality, while the feed says `"buy"` on one side and `"P"` on the other. Both now map to one canonical side.
- **Only SEC codes P and S carry a side.** A grant (A), option exercise (M), tax withholding (F), gift (G), disposition to issuer (D), conversion (C), other (J) are not a decision to buy or sell. 69 % of live insider rows (12,098 of 17,459 in the 2026 shard) have no side and never reach a direction-matching detector. 93 % of congressional rows name no ticker and never cluster.
- **One finding per congressional window, not per insider** (found by running it): one congressional PG sale beside ten routine P&G executive sales produced ten findings, each naming one executive - ten apparent corroborations of one trade. Now one finding with `insider_count`; a large issuer always has executives selling, so breadth there is nearer a base rate than a signal. 23 findings -> 8 over the same data.
- **Coverage table** (`fetch_coverage`): endpoint, fetched_at, sha256, rows, and the counts a detector had to discard. A failed fetch records NO coverage row; the adapter answers `coverage: "cannot_be_determined"` for an unobserved dataset and writes nothing to the brain when it found nothing (a stored "no findings" would read to another agent as an observed quiet window).
- Kernel-wired: `bootstrap/adapters/a007.py` (intents `latest_findings`, `coverage`; brain scoped to `public_record`) registered in `bootstrap/wire.py`. Manifest `produces:` declared per the 2026-10-28 audit's contract, plus the two event schemas in `config/events/` the sentinel's `contracts` check requires - declaring `produces` without them took the fleet verdict to FAIL until the schemas landed.
- Verified by execution on real data: `doctor` OK; poll 58 + 1,413 rows; 2026 backfill 152 + 17,459 rows (dedup: 94 and 16,048 new); 8 muted findings citing House Clerk / Senate eFD / SEC EDGAR URLs. Suites: A007 78, platform (bootstrap + tests + security + orchestrator + brain) 453, 0 fail. Sentinel: A007 PASS.
- Removed: `ingestion/mcp_client.py` and `tests/test_hardening.py` (both encode the mock shape, which no longer exists anywhere). Each defect they guarded is re-covered by name, mapped in the header of `tests/test_pipeline.py`. Deliberately NOT built: a per-row copy of the raw feed JSON - each record keeps its primary-source URL and each fetch its endpoint + sha256, so any row is reproducible from its dump. No schema migration either: `data/processed/` held no a007.db.
- **Self-critique.** *Fragile:* the dump path layout (`<dataset>/<sub>/latest.json`) is inferred from the manifest, so an upstream reorganisation breaks the fetch - it will raise, not go quiet, but nothing watches it. The subset-maximality filter in `_windows` is O(n^2) over candidate windows per (ticker, side); fine at 152 rows/year, untested at 10k. *Assumed:* that `provenance.confidence` and `needsReview` mean what their names say - not documented by the publisher, and a 0.9 congressional parser confidence is carried through without affecting any finding. That the 7-day window is sensible; it is inherited, never measured. *Untested:* multi-year backfill beyond 2026; behaviour when a year shard exceeds the size cap; no `evaluation/` at all, so both detectors' error rates remain unmeasured and they stay muted.
- **Open for the operator.** (1) No supervisor job: `live/supervisor.py` was being edited by another session in this same checkout while this work ran, so it was left alone - A007 polls by hand until someone adds an `a007` lane. (2) The upstream feed's last publish is 2026-09-07, three months stale; worth asking LuxAlgo or switching to the primary sources directly. (3) `committee-assignments` (3,895 rows, already in the source) is the join between who trades and what their committee oversees - the most valuable unbuilt dataset here; build it? (4) Also in scope and unbuilt: 13F, lobbying, FEC, patents, clinical trials, FDA, hearings, plus federal contracts/grants and FINRA short volume, which the scope list does not yet mention.
- **Noted, not mine:** another session holds uncommitted work in this checkout (T01 `bot.py`, T03 `trend_paper.py`, `orchestrator/core/fusion.py`, `bootstrap/orchestrate.py` + its tests, `live/supervisor.py`, dashboard, `.gitignore`, `start-live.vbs`) - it adds SOL as an orchestrator asset and makes A003's roll-call probe cheap after `latest_findings` took 182 s live. Nothing of theirs was changed. Next session: add the supervisor lane and an `evaluation/` for the two detectors.

## 2026-12-14 - ETH scanner merged and running in the app (operator: merge, run, push)
- research/eth-trend merged into main; `research.eth_reversal.scan` runs last in every supervisor bus cycle (records only, never trades; its failure does not fail the cycle). Six flaws in the scanner fixed before the merge; forward test starts at 0/30 (evidence from 2026-12-13).
- Verified in the app: eth scan exit=0, orchestrator 7/7 agents; 529 tests (live, eth_reversal, bootstrap, orchestrator, T01) on the merged tree.
- Another session's uncommitted A007 work was in the checkout and was left exactly as found (fingerprint checked before and after the merge); this entry was committed without it.


## 2026-12-16 - Futures desk (paper long+short, many coins), fleet study scoreboard, T02 on the bus, T04 registered

Operator asked: run 026, unlock the real engine, trade many coins not one, trade futures (both directions), connect
T02/A006/T04 and say what blocks them, and make the agents learn on their own. Session goal: do the paper-side of all of it, honestly.

**Real engine: NOT unlocked, on purpose.** Gate = accuracy >= 70 % over >= 50 paper trades + keys + operator switch. Paper history: 23 closed,
4 won (17 %), -31.97 USDT; 12 of 23 ended on a stop (-31.71 total), 7 take-profits made +3.43 (avg win 0.96 < avg loss 1.88). Not touched; no key checked.

**BUILD-NEW** `agents/T01_.../backend/trading/futures_desk.py`, `frontend/futures.html`, `tests/test_t01_futures_desk.py` (20 cases, mutation-checked),
`bootstrap/study.py` + `bootstrap/tests/test_study.py` (7), `bootstrap/tests/test_t02_reader.py` (4). **MINOR-FIX** `config.py` (FUT_* knobs),
`.env.example`, `main.py` (loops, `/api/futures`, `/futures`), `bot.py` (A005 watchlist ignores perps), `live/supervisor.py` (`bootstrap.study` each bus cycle, before the eth scan),
`bootstrap/adapters/readers.py` + `wire.py` + `orchestrate.py` (T02 reader, roll call 8/8), `config/agents/registry.yaml` (T02 kernel_wired, T04 added),
`AGENTS.md` fleet row T04, `agents/T04_.../agent.yaml` status partial, `bootstrap/tests/test_orchestrate.py` (seven -> eight agents).

**Futures desk.** Top-60 USDT perpetuals by 24 h volume (>= 20 M), public Binance futures data only (no key, no order path), 15 m closed bars, T01's vote mirrored
(net >= +2.0 long, <= -2.0 short; fixed, the spot self-tuner never touches it), up to 5 positions, 1x, risk 1 % per trade, ATR stops/targets, trailing stop, fee 0.05 % + slip 0.02 % per side,
own wallet (`fut_balance`) and own mode `paper_futures` - the real-mode accuracy gate counts mode `paper` only (test: 60 perfect futures trades leave it locked).
Entries follow the operator's Start/Stop and the emergency stop; exits always run. It learns one thing by itself: a (side, regime) or (side, factor) bucket with n >= 30, mean < 0, t <= -2
is blocked 7 days, then re-tested from scratch; each block is written to `data/study/futures_diary.jsonl`. Verified live: 60 coins scanned in 39 s, 0 errors; 5 positions (longs and shorts) open
across a T01 restart; first close (short, trailed stop) +1.20. **One trade proves nothing.**

**Study scoreboard** `python -m bootstrap.study`: read-only over `trades.db` (`mode=ro`); per book and bucket: n, win %, mean %, t, verdict ("too few" under 30). `data/study/scoreboard.json` + one diary line a day.
It lists what it does NOT grade: A002 predictions (5 made, 3 resolved, nothing schedules `resolve`), A003/A005/A007 detectors (no labels), T03 trend wallets, T04.

**T02** answers the roll call as `kind: simulation, evidence: none` (1000 bots reacting to A005's BTC price and 24 h move, fresh temp db per call); not in `FACTS`, so it never enters a decision.
**T04** registered (registry + fleet row; sentinel PASS) but `kernel_wired: false`: it replays history by hand and keeps no standing result; its 76 tests take ~2.5 min. **A006** is manifest + README only: nothing to wire until it is built.

Tests: T01 172, platform (bootstrap + security + architecture + orchestrator) 379 incl. the one updated count, supervisor 40. Sentinel fleet verdict stays HOLD because of T03 (trust 2 without detectors), as before.

**Self-critique - fragile:** the signal is the same vote that showed no edge (research/t01_study); this desk only gathers evidence faster. Small coins (INIT, EDEN, RIVER) have thin books: 0.02 % slippage is optimistic for them.
Funding is not charged. `stop_loss` also labels a trailed stop that locks profit. **Assumed:** perps trade at the spot-like prices the klines show; Binance does not rate-limit 60 klines per 5 min from this IP.
**Untested:** hours of continuous running, a Binance outage mid-position (exits then wait, stops are not on any exchange), 30+ trades per bucket (the block logic has only run on synthetic trades).
**Not done:** supervisor must be restarted to pick up the `study` job (not mine to kill); dashboard (Next.js) panel for the desk (`/futures` on :8000 is the view for now); self-grading for the A-agents' detectors; T04 live feed; A006.

**Open questions for the operator:** (1) futures positions survive an app restart (spot closes them: "app off = trade closed") - keep or close? (2) leverage default 1x (`FUT_LEVERAGE`, paper cap 5) - raise? (3) real futures would be a new order path at the funds boundary: needs its own ADR and gate, not built.
**Next session starts at:** let the desk run, read `python -m bootstrap.study` after ~30 closed futures trades, then judge buckets; schedule A002 `resolve` and build label sources for A003/A005/A007 detectors.

## 2026-12-12 - A013 Arbitrage Detection Intelligence built (branch feat/a013-arbitrage, NOT merged; BUILD-NEW agents/A013_Arbitrage_Detection_Intelligence/, MINOR-FIX config/agents/registry.yaml, AGENTS.md, docs/manual/06-agents.md, desktop/main.js)
- Built from `docs/superpowers/plans/2026-12-06-a013-arbitrage-recorder.md` (design: `docs/superpowers/specs/2026-12-06-cross-exchange-arbitrage-design.md`). Read-only recorder: every 3 s it screens every ordered exchange pair on gate, kucoin, bitget, htx, poloniex, xt; a gap gets order-book requests only if the coin is proven the same (contract address) with a network where the buy side can withdraw and the sell side can deposit. A verified gap >= 0.3 % net on a $50 walk opens one episode (signal books, then confirm books on the first cycle >= 2 s later). binance/okx/bitrue/digifinex are watched and counted `unverified`. CLI: `doctor [--live]`, `run [--cycles N]`, `report`, `history`. Registered (`partial`, trust 1, sentinel PASS), auto-start line added to `desktop/main.js` (syntax-checked only).
- Verified: 84 A013 tests pass (10 tasks, each test watched failing first); architecture test fails when a banned token is planted and passes without it; `security/sentinel/tests` 44 passed; sentinel on this branch: A013 PASS, fleet verdict HOLD only because of T03 (`no evidence.detectors`, not touched here); on `main` the fleet verdict is FAIL because of A007 contracts (also not touched).
- Live proof (40 cycles, about 4 minutes, real exchanges): 9 of 10 exchanges answered every cycle (bitrue never loads); 11 episodes, all confirmed, 10 of 11 still profitable on the confirm book. That survival number is NOT a result: the confirm book is only 2-3 s later, 3 coins (KITE, BTW, PWT) made 10 of the 11 episodes, and some gaps (KITE, about 6 %) lasted 237 s. Rejections in the same window: unverified 76, book_below_threshold 44, wallet_closed 20, no_common_network 18, unverified_native 16, different_contract 12, no_wallet_data 6, book_error 1 - the checks reject far more than they pass.
- Rulings (ledger): contract key list also has `contract` (XT publishes it there, checked live); a failing exchange is skipped 60 s then retried, not dropped for good; rejections counted once per gap and reason, not once per cycle; `confirm_max_age_s: 120` (a later confirm is stored as unmeasured); wallet refresh attempts limited to every 10 min; `wallets_at` is per exchange.
- Self-critique. FRAGILE: books are fetched from a thread pool, several threads per exchange object, and sync ccxt's rate limiting is not thread-safe, so a burst could exceed an exchange's limit (one `book_error` seen in 40 cycles, no ban); contract addresses sit under a different key on each exchange (found by probing six), a 7th exchange needs a look; `data/arb/arb.db` has no retention (coverage adds a row per cycle, about 29,000 a day); lane ranking is driven by episode count of gaps that stay open for minutes, so one stuck market can dominate it. ASSUMED: taker fees are ccxt's base tier; the 2-3 s confirm delay stands in for real order latency; wallet open/closed flags from public endpoints are current; a gap that stays open for hours is one episode (conservative on purpose, no double take). UNTESTED: a full day of recording, memory and database growth over days, the Electron auto-start at runtime, sleep/wake of the machine, Poloniex and XT ticker `timestamp` semantics for the stale-quote filter (no stale quote was seen).
- Open questions for the operator: (1) merge `feat/a013-arbitrage` into `main` so the app starts the recorder (it refuses a second instance)? (2) later: read-only keys for binance/okx would let them be verified (a secrets decision, yours to make; none are used or asked for here). (3) After 24 h of recording, review `cli report` and `cli history` together; the T05 plan is written only after that review (spec build order step 2).
- Next session starts: let `run` record for at least 24 h, then `python -m agents.A013_Arbitrage_Detection_Intelligence.cli report --hours 24` and `... cli history`, review with the operator, then write the T05 plan.
- Found by the live proof and fixed afterwards, each with a test that failed first (MINOR-FIX `core/market.py`, `config/arb.yaml`): (a) a dead exchange (bitrue) held every cycle for about 20 s once a minute - prices now have an 8 s deadline (`price_deadline_s`) and a failing exchange is retried after 1, 2, 4 ... up to 10 minutes; (b) `history` wrote no files because `Market.symbols` returned an empty set when markets had not been loaded - it now loads on demand. Live after the fixes: `history --coins 3 --days 1` wrote 10 of 10 files (gate/kucoin/bitget/htx give 1,400-1,440 rows a day; xt returned 1,000 and poloniex 500, so their days are partial).
- Deferred minors: coin hits include coins that can never be verified (BNB3S, a leveraged token), so `history` spends downloads on them; the wallet refresh (gate's currency list) blocks one cycle for several seconds every 10 minutes; xt and poloniex candle paging stops after one page; no retention for `arb.db`.

## 2026-12-19 - A013 merged into main (MINOR-FIX BUILD_LOG.md, PROJECT_STATE.md, docs/manual/06-agents.md conflict resolution)
- Operator chose "merge to main" (local only; nothing pushed). `feat/a013-arbitrage` (11 commits) merged with `--no-ff` into `main` at 67a5baf. Conflicts were only in `BUILD_LOG.md`, `PROJECT_STATE.md` and `docs/manual/06-agents.md`: both sides kept; the A007 row in 06-agents.md uses main's newer text. The A013 entry above sits after the 2026-12-16 entry although it is dated 2026-12-12; its "NOT merged" is superseded by this line.
- The app's next restart starts the A013 recorder (`desktop/main.js` line, syntax-checked only; it refuses a second instance).

## 2026-12-19 (cont.) - A013 start-up no longer waits for a slow exchange (MINOR-FIX core/market.py, config/arb.yaml, tests/test_market.py)
- Found when the recorder was first started on main: the first cycle came about 10 minutes late. `Market.load()` waited for every exchange, and Gate's `load_markets` alone took 250 s (the same call took 3-17 s elsewhere; Gate tickers were also very slow from this network that evening, 190 KB in 30 s without finishing; the same endpoint answered in 0.1-1.5 s during the 2026-12-12 live proof).
- Fix: `load()` now waits at most `load_deadline_s` (30) and returns the exchanges that loaded; a slower one keeps loading in the background and `prices()` leaves it alone (listed as down, no back-off, no second load) until it is done. Two tests were written first and watched failing (`test_slow_load_does_not_hold_startup`, `test_prices_leaves_a_still_loading_exchange_alone_then_uses_it`). A013 tests: 86 pass; sentinel A013 PASS.
- Live after the fix: recorder up in under 35 s with 8 exchanges loaded, cycles running (cycle 4 within 2 minutes), Gate still loading in the background. The recorder started from this session was stopped and restarted once to pick the fix up, so the 24 h clock starts at 2026-12-19 20:44 local.
- **For the 24 h review:** Gate (and sometimes bitget/kucoin) answered few or no cycles in the first hour because of the slow network; `report` coverage shows it. "No gap found" means only the exchanges that were answering. Not fixed: `wallets()` still waits for all exchanges (bounded by ccxt's 15 s timeout per request, so a Gate wallet refresh can still stall one cycle for a while every 10 minutes).

## 2026-12-19 - order-block.com research + A009 crypto order-block board: design and plan (BUILD-NEW docs only; no code, registry or manifest changed)
- Operator asked: collect everything about order-block.com, reverse-engineer the idea, apply it to crypto, deliver a full detailed plan. Sources used: the site's public pages only (sitemap + footer links; `/app`, `/api/`, `/auth/` are Disallow in robots.txt and were not opened; its Terms forbid scraping/bots, so no data or code was taken), LuxAlgo Library concept pages, one open-source TradingView placebo study, a public Binance futures probe (exchangeInfo, klines, openInterestHist, rate limits).
- Delivered: `docs/research/order-block-com/` (README + 20 raw page texts), spec `docs/superpowers/specs/2026-12-19-a009-crypto-order-block-board-design.md`, plan `docs/superpowers/plans/2026-12-19-a009-order-block-board.md` (21 tasks, test-first, golden numbers verified by execution: strength 0.625 / 0 / -0.7, percentile 87.5 / 50 / 12.5 / 99.8, R:R 2.708 and 0.413, break-even 70.8 % / 27.0 %).
- Key finding: no credible evidence that order blocks beat placebo levels; the vendor publishes no track record. The design therefore ships a descriptive board + immutable shadow ledger with matched controls + a pre-registered placebo study; "edge" is not claimed until measured. Home for it: the empty A009 Technical Pattern Intelligence scaffold (keeps the A-series id, so the sentinel `[AT]` regex needs no change).
- Self-critique. FRAGILE: the vendor's real rules are read from marketing/education pages, so swing width, "average candle", `Z`, S1 buffer and the event-risk threshold are my values (tagged MINE in the spec). ASSUMED: "average daily move" = day range; UTC-day is a sensible crypto anchor; REST polling every 60 s is fast enough; the top-100 volume cut is liquid enough. UNTESTED: everything in the plan - nothing was built or run beyond the API probe and the arithmetic of the golden numbers.
- Open questions for the operator are in spec section 11 (anchor, universe size, download permission, labels, id, daemon style, money boundary). Nothing is committed; the work tree also holds another session's uncommitted A013 edits, left untouched.
- Next session starts: operator approves or edits the spec; then execute the plan from Task 0 in a new worktree.

## 2026-12-19 (later) - order-bit-block rev 2: Market Lab reference, flow view, gap hunt (BUILD-NEW docs only; no code, registry or manifest changed)
- Operator asked: (1) which top-20 cryptos are big players buying/selling most, then top 3 each; (2) use github.com/heysanjeevv/market-lab; (3) name the tool "order-bit-block"; (4) after building, ask yourself questions, find what is missing, fix it.
- Market Lab (MIT, NSE dashboard, 411 stars) read via the public GitHub API and raw files, view only (nothing cloned or run). Key finds: its strength is `disp = move-from-open / a normal day's range` (corroborates the vendor formula; it has no 2x one-sidedness filter); its order-block code takes the first opposite candle scanning back from the break candle (can be a mid-leg pullback) with no displacement rule; it labels BOS vs CHoCH. Notes: `docs/research/order-bit-block/README.md`.
- Flow prototype (`docs/research/order-bit-block/flow_snapshot.py`, public read-only Binance + CoinGecko + Coinbase endpoints, no keys): 3 runs on 2026-12-19 16:10-16:14 UTC. Public data gives proxies only, not identities. Snapshots kept as JSON.
- **Gaps found and fixed** (spec section 13 has the table): (1) spec and plan disagreed on the origin-candle rule -> `origin_rule: base` default plus `last_before_break` variant, both pre-registered (H2/H2b); (2) "average daily move = range" was inferred -> corroborated by Market Lab; (3) BOS vs CHoCH not distinguished -> label recorded; (4) taker-buy volume (free in every kline row) unused -> `Candle` fields + flow-at-zone (H5); (5) the operator's flow question not covered -> section 5.9 and plan Task 11b, optional Task 13b recorder; (6) **prototype defects: top-trader position ratio compared with all-accounts account ratio (nearly every coin got +1), and top 20 chosen by volume (small speculative coins in, ADA/TRX/LINK out)** -> account vs account, universe by market cap, first run labelled superseded; (7) identity wording risk -> wording rule + tests; (8) trials counted -> `n_trials = 6`; (9) gap hunt itself made part of the plan (Global Constraint + Task 21 step 3).
- Not fixable from here: real institutional flow (Farside ETF tables return HTTP 403 and were not scraped; CoinShares page shows weekly headlines only); large-trade flow needs a recorder running for weeks; whether any of it beats placebo (026's 2026-12-02 whale study found nothing).
- Self-critique. FRAGILE: vote dead-bands (±2 %, +1 %, ±5 %, ±10 %) are mine and unmeasured; the market-cap list depends on CoinGecko's free endpoint; Coinbase premium uses the USDT/USD rate at one instant. ASSUMED: taker-buy quote volume in kline rows means aggressive buyers (Binance docs); 4 h and 24 h windows are the useful ones. UNTESTED: everything in the plan; the prototype ran three times within four minutes only.
- Next session starts: operator answers spec section 11 (now 10 questions) and brings his extra information; then the final plan is cut and executed from Task 0.


## 2026-12-20 - 026 app design (docs only, no code)
- Goal: design the 026 app with the operator, one decision at a time, from real data. Tag: BUILD-NEW (docs only).
- Built: spec `docs/superpowers/specs/2026-12-20-026-app-design.md`; five final screens and a panel per agent in `docs/superpowers/mockups/FINAL/` (home, events, market, journal, agents-<id>, agents-empty) with their `.html` generators (`dm.js`, `dm2.js`, `dm-data.js`). Pictures rendered with headless Edge.
- Decisions (operator): dots only for icons, LEDs and motion; Home = money-flow chart, top 200, tiers, top 3 buying and selling; A001/A002/A003/A005/A013 on Events (grey unvalidated); A015 validated delisting alert on top in normal colour; A006 macro slot; A007 behind a "US records" filter, off by default; T01 and T03 on Journal as benchmarks; T02 and T04 Agents only; states and motion approved.
- Gaps found (gap hunt): A001 catalog says 4 detectors validated on 535 labelled cases while the 026 manifest keeps them muted; `live.json` says "live" while `as_of` is 1.9 d old; A003 stores peg prices but no stablecoin supply; A005 gives no top-200 taker flow, so Home's main numbers need a new collector (A009 flow-view design); T01 futures loss (-$31.22) is one EDEN short (-$32.86); A002 marks 1,332 of 1,668 claims likely true while only 54 have 2+ sources and only 5 predictions were ever checked; A007 data ends 4 Sep; A013 stopped 19 Dec ~19:23 UTC and its `live.json` is blank; T02 role text says market impact, code does not; tool calls are logged nowhere; most agents stopped writing about 18 Dec 16:00 UTC.
- Self-critique. FRAGILE: pictures drawn on one canvas at 1600x1000, laptop screen size not checked; Home numbers are sample; Events and Market rows are real but 1-2 days old. ASSUMED: Bahnschrift exists on the target PC (it ships with Windows 10); dot-matrix reads well at 2x only. UNTESTED: nothing runs, there is no code.
- Open questions for the operator: build the three Home feeds or ship Home with dashed slots; settle the A001 validated conflict; renumber T02; restart the live supervisor; A013 24 h review then T05.
- Next session starts: spec section 10 build order (shell and age strip, Agents, Events, Market, Journal, Home, states and motion).


## 2026-12-20 (later) - 026 app icon and desktop shell (MINOR-FIX desktop/main.js, BUILD-NEW desktop/icon.svg, data correction desktop/icon.ico + icon.png)
- Goal: the operator chose the "tight" version of his orange dot-matrix 026 logo (`F:\026-logo.svg`, 17x7 dots) as the app and desktop icon, then asked for the whole work to be pushed and the app restarted.
- Built: `desktop/icon.ico` now holds seven hand-rendered frames (256, 128, 64, 48, 32, 24, 16; it had only 256 before), `desktop/icon.png` 256 px, `desktop/icon.svg` clean source (his SVGs carry a hidden C2PA metadata block; the new file does not). His original SVGs are untouched.
- `desktop/main.js` (two changes): (1) the tray now uses `icon.ico` so Windows picks the 16 px frame instead of a soft resize of the PNG; (2) **fix:** the shell used to stop at "Dashboard not built" and start nothing, and the old dashboard was deleted on 2026-12-16, so a restart of the app could not bring T01, A005, A013 or the supervisor back (most agents stopped writing about 2026-12-18 16:00 UTC). It now starts those four services anyway and shows a status page. The dashboard service stays in the list for the day a frontend exists.
- Self-critique. FRAGILE: the status page is plain text, there is no window content until the new app is built. ASSUMED: Windows picks the ICO's 16 px frame for the tray (documented Electron behaviour on Windows, not eyeballed on this PC). UNTESTED: `SMOKE=1` path (it still exits 1 without a dashboard, as before).
- Open questions for the operator: T01's futures positions persist across restarts (still unconfirmed since 2026-12-16); build the new app so the window has content.
- Next session starts: `docs/superpowers/specs/2026-12-20-026-app-design.md` section 10.


## 2026-12-20 (night) - 026 boot screen (BUILD-NEW desktop/boot.html, MINOR-FIX desktop/main.js)
- Goal: the operator disliked the plain "026 is running..." text and wanted a high-tech, trading-firm feel when the app starts.
- Built: `desktop/boot.html` (orange dot-matrix 026 assembles from dots, typed boot log with a clock, four service rows with LEDs, live BTC/ETH ticker and feed age, footer "Real orders locked. 026 reads and reports. It never trades."). `desktop/main.js` loads it at window creation and pushes status every 2 s: T01 = port 8000 answers, A005 = `live.json` `as_of` under 30 s, A013 = pid alive or `data/arb/live.json` under 10 min, supervisor = pid alive. Log lines `[boot] ...` in `desktop/desktop.log` prove the page loaded and the first push reached it.
- Honesty: the typed log lines are fixed text, not checks; the LEDs and the ticker are real. The footer line "Fleet online. The trading console is not built yet" appears only when all four are online.
- Self-critique. FRAGILE: A013 "online" can be true from a 10 minute old file; the status is polled, not event-driven; boot.html cannot show a failed or restarting service yet (the shell already logs "restarting in 5 s"). ASSUMED: Bahnschrift exists on the PC. UNTESTED: the window was not looked at on screen by me, only the finished state in headless Edge and the log lines.
- Open questions for the operator: what to add to a v2 (see the concept picture `docs/superpowers/mockups/boot-v2-concept.png` once made).
- Next session starts: spec section 10 build order.


## 2026-12-21 - boot screen becomes a live market map (BUILD-NEW desktop/boot.html content, MINOR-FIX desktop/main.js)
- Goal: the operator finalized the heat map as the middle of the boot screen (logo on top and BTC/ETH prices at the bottom stay as in v1) and asked to catch errors, fix the backend, connect real data and enhance.
- Built: `desktop/boot.html` = v1 dot-matrix logo + a market map of Binance's top 50 USDT coins read from A005 `data/market/live.json` (tile area = square root of 24 h volume, colour = 24 h change, thin line = where the price sits in its 24 h range, a small dot blinks when a coin's price ticks), a summary panel (volume, rising vs falling by volume, volume-weighted change, median, last-minute breadth, biggest riser and faller), the BTC/ETH ticker from the same data, service LEDs (green online, amber starting, red restarting), a stale state (map dims, amber "feed stopped N days ago"), and a fit-to-window stage. Layout comes from a squarified treemap.
- `desktop/main.js`: pushes coins, feed age and service state every 2 s; `readFeed` retries once when A005 is replacing `live.json` and keeps the last good copy; `svcState` marks a service that died and waits to restart; `desktop.log` rotates above 2 MB (it held 1.6 MB of old dashboard noise); page warnings and errors go to the log as `[boot] page ...`; `BOOT_SHOT=<png>` saves a screenshot of the real window after 35 s so the real window can be checked; a content security policy removed the Electron security warning.
- Verified: relaunched the app and looked at a screenshot of the real window (live prices, 48 coins, LEDs green); `[boot] first push to the page: ok`; eight service python processes up; headless Edge tests of fresh and stale states.
- Found (backend and data, not all fixed): (1) the PC restarted at 22:14 IST on 20 Dec and every service died (exit 0xC000026B in the log); the login shortcut `026-supervisor.lnk` did not bring them back; (2) right after start A005's `light` holds only BTC and ETH for about 20 s until the top-50 list is fetched, so the map is sparse then (the page says so); (3) A005 ranks purely by volume, so tickers such as NVDAB and SOXLB (Binance spot lists them with empty permissions) enter the top 50; (4) Bybit is unreachable from this network (connection closed), so A015 polls 15 of 16 exchanges (Crypto.com failed once, then answered); (5) bus health marks `A001:chain` not ok: its newest block hour is 2026-08-10, so my Agents-screen age for A001 (file time) overstated freshness; (6) the old dashboard noise in `desktop.log`.
- Self-critique. FRAGILE: tiles overlap for under a second while the layout animates; the page runs a 2 s timer and an animated canvas on a 3.9 GB PC (memory use over hours not measured); coin names come from A005 only. ASSUMED: Bahnschrift exists; `overview.up_1m` is 0 early after start, so that line is hidden then. UNTESTED: window resized small, many hours of uptime.
- Open questions for the operator: should A005 drop restricted tickers; keep Bybit in A015; A001 chain ingestion is 4 months behind; add the desktop app (not only the supervisor) to Windows startup.
- Next session starts: spec section 10 build order.


## 2026-12-21 (night) - 026 app build, chunks 1 and 2 (BUILD-NEW desktop/app, desktop/snapshot, desktop/ipc.js, desktop/preload.js; REFACTOR desktop/main.js)
- Goal: the operator asked to build the real app in chunks and to remove old useless data. Plan: `docs/superpowers/plans/2026-12-21-app-build.md` (8 chunks; chunk 0 = clean-up, 1 = shell, 2 = Agents, 3 = Events, 4 = Market, 5 = Journal, 6-7 = Home and its feeds, 8 = polish).
- Built (chunk 1): window goes boot screen -> `desktop/app/index.html` (Preact + htm vendored from npm, MIT/Apache-2.0, no build step; deviation from the spec's proposed Vite+React+TS, reason in the plan). Bar with dot icons, wave LED and feed age read from `as_of` (live / "feed stopped, N d ago" / "clock ahead" / "feed unreadable"). `preload.js` + `ipc.js` are the only bridge (contextIsolation, sandbox). `main.js`: dead old-dashboard code removed, boot hands over to the app when all four LEDs are green (after 4 s), after 25 s, or on a key press.
- Built (chunk 2): `desktop/snapshot` (python -m snapshot agents) reads `config/agents/registry.yaml`, each manifest and file times; real result 12 registered, 10 empty, 35 detectors, 1 validated. A001 freshness is its newest block (stored rows read by rowid), not the file time. `ipc.js` runs it with a 15 s cache, a 45 s limit and keeps the last good copy. Agents screen: roster, 4-number strip, data path, detector table, tools and memory, fleet map.
- Verified: 15 node tests + 9 pytest pass; real Electron smoke through preload -> ipc -> Python reached the Agents panel and the feed text; headless Edge pictures at 1600x1000 and 1366x768 with real data.
- Lessons: `count(*)` on a001.db took over 90 s and a table scan 8-30 s on this laptop's disk, so readers never count or scan big tables. With about 190 MB RAM free a second Electron window crashed its renderer (UnknownVizError); UI pictures were taken with headless Edge and a stub api instead.
- Self-critique. FRAGILE: boxes for ingestion/validation/normalization say "no folder found" for agents (A015) whose pipeline uses other folder names; A015's store box shows the newest file (canary.json), not its main store. ASSUMED: manifests are accurate; the Agents screen does not show the A001 catalog-vs-manifest conflict (not derivable from files). UNTESTED: boot -> app hand-over after hours, window resize below 1366 px, 5 s first snapshot on a cold disk.
- Open questions for the operator: approve the clean-up list in `docs/cleanup-2026-12-21.md`; push `feat/app-v1`; chunk 3 (Events) next.
- Next session starts: plan Task 4 (`desktop/snapshot/events.py`).


## 2026-12-21 (late night) - clean-up A and E, Events screen (chunk 3) (BUILD-NEW desktop/snapshot/events.py, desktop/app/screens/events.js; REFACTOR desktop/ipc.js, preload.js, main.js, app/lib/useData.js; data correction: worktrees)
- Goal: the operator said "haan A aur E delete kar do, phir Events screen banao".
- Clean-up: both `unused.db` files to the Recycle Bin; all 9 worktrees removed (branches kept). Correction to my own first claim that nothing is lost: 8 worktrees held git-ignored run data (about 200 MB: T03 data, A015 `memory/`, A002/T04 data). It was copied to `data/old-worktree-data/` with per-folder count and byte checks before anything was removed. Details in `docs/cleanup-2026-12-21.md`. Groups B, C, D wait for a yes. After the delete: A005 `doctor` OK; each agent's own tests pass (A002 68, A003 67, A005 149, A007 78, A013 86, A015 227, T01 172, T03 218, desktop snapshot 19). A single repo-root `pytest` fails to collect (23 errors: the same `tests.*` and `core.*` module names exist in several agents, plus a UTF-16 `integrations/CIE-OS/test.txt`) - that is a property of the layout, not of the clean-up; run each agent's tests directory on its own. My first Events test file collided with the A002 and A005 `test_events.py` and was renamed `test_events_snapshot.py`.
- Built (chunk 3): `desktop/snapshot/events.py` (tests first, 12 tests in `tests/test_events_snapshot.py`, one regression test each for a `None` price horizon crashing the median and for wallet-switch noise crowding out delistings), `desktop/app/screens/events.js`, a guarded "open source in Explorer" bridge (`window.api.reveal`, main refuses paths outside the repo), argument passing for snapshots (`cleanArgs` only lets 24/168/720 h and a true/false US switch through). Only `DELISTING_ANNOUNCED` for Binance (from the A015 manifest) is shown as validated; everything else is grey "unvalidated". Coverage chips show what each source was read up to, so an empty list is distinguishable from an unread source.
- Verified: 19 node tests + 19 pytest; the real ipc runner called the real Python (16 s for the 24 h window); headless Edge pictures at 1600x1000, 1366x768 and the 30 d window with US records on, all with real data. NOT verified: a real Electron window of the Events screen - two smoke runs died because the laptop had about 135 MB RAM free (network service crashed, exit 124); the operator's own old app instance is also still running.
- Found: real A015 outcomes show a median of -8% after 24 h and -50% after 7 d on only 6 coins (too few to call an edge); A001 flow data ends 10 Aug, A003 shadow ledger 7 Dec, A007 3 Sep - the screen shows these as old, not as "nothing happened".
- Self-critique. FRAGILE: the macro slot text is fixed, not read from the registry; Events snapshot takes 16-30 s on this disk (30 d window reads about 30 days of A015 files); the A002 verdict comes from the latest impact event for a claim. ASSUMED: A001 amounts are 18-decimal native units (only Ethereum is mapped); the "6 coins" in the aftermath line are the entries that have a price, not all announcements. UNTESTED: real window rendering, Explorer reveal on a real click, rows with missing fields from other A015 event types.
- Open questions for the operator: B, C, D of the clean-up list; push `feat/app-v1`; quit the old app from the tray and reopen the `026` shortcut so it runs the new code.
- Next session starts: plan chunk 4 (Market) - klines source `desktop/market-data.js`, coin switch `data/market/selected.json`.


## 2026-12-21 (night) - Market screen, chunk 4 (BUILD-NEW desktop/market-data.js, desktop/app/lib/candles.js, lib/market.js, screens/market.js; REFACTOR desktop/ipc.js, preload.js)
- Goal: the operator said to build the whole design one screen after another without waiting for him; Market is next in the plan. Deletions B/C/D and any push still wait for his yes.
- Built: candle source with disk copy and stale label (7 tests: fake fetch, second host, saved copy, no copy, garbage answer not cached, bad coin refused before any path or request, `selectCoin` atomic), chart maths (6 tests), one-coin view maths from `live.json` (7 tests), the screen, `klines:get` and `coin:select` bridges. Resting orders are drawn dashed with the "not support or resistance" caption.
- Verified: 41 node tests pass; headless Edge pictures at 1600 and 1366 px with the real feed, real events and real Binance candles fetched through the real module; two real Electron smoke runs: the Market route rendered and the chart SVG appeared, i.e. preload -> ipc -> `fetch` worked in the real window.
- Found: the feed now lists about 40 futures coins, not the 14 the spec assumed, so only the first 14 are chips and the rest sit in "More coins". Light coins (all but the full tier) have no book, flow, turbulence or resting orders: shown as dashed slots, not faked.
- Self-critique. FRAGILE: candles are fetched from the app's own network call every 30 s per coin and timeframe (no rate-limit handling beyond the 8 s timeout); the coin-name match for agent findings is a small hand list; the chart width comes from a ResizeObserver. ASSUMED: Binance's public klines endpoint stays keyless; `selected.json` is picked up by A005's daemon by mtime (its code says so, not tested against the running service here). UNTESTED: picking a light coin against the real A005 (the daemon then streams it in full), windows narrower than 1366 px.
- Open questions for the operator: none new.
- Next session starts: plan chunk 5 (Journal).


## 2026-12-21 (night) - Journal screen, chunk 5 (BUILD-NEW desktop/snapshot/journal.py, bench.py, desktop/app/screens/journal.js; REFACTOR desktop/ipc.js, preload.js, snapshot/__main__.py)
- Goal: continue the whole design in order (operator: build it all, one by one, carefully, without waiting for him).
- Built: journal store with validation (10 pytest cases incl. a regression for a blank "what made you look"), benchmark reader (7 pytest cases), `journal:add` bridge with a field whitelist, the screen (top strip, empty state or list, add-trade form, T01/T03 benchmarks, 30-dot slot).
- Verified: 45 node tests and 49 snapshot pytest pass; real `python -m snapshot journal` on the real stores (T01 spot -$31.97 on 27 closed, futures -$34.55 on 39 closed, always-hold BTC -3.0% since 7 Dec); headless Edge pictures empty at 1600 px and with two harness-only sample trades at 1366 px; real Electron smoke rendered the Journal route through preload -> ipc -> Python; save and read round trip through the CLI in a throwaway copy of the repo. I did NOT save a test trade into the real journal.
- Found: the mockup's numbers were from an earlier moment (futures 18 closed); the screen shows today's. A real warning appears today: stop-loss ended 6 of the latest 9 futures trades. The scoreboard says spot n=23 while `trades.db` has 27 closed spot trades (the scoreboard counts differently); both are shown with their own source.
- Self-critique. FRAGILE: `journal-add` shells out to Python per save (about 1 s on this laptop); verdict text is copied from the scoreboard, not recomputed. ASSUMED: T01 side `buy` = long and `sell` = short in `paper_futures`; $1,000 stake per T03 coin. UNTESTED: a real click on Save in a real window (the write path is covered by the ipc test with a fake runner, the Python tests and the CLI round trip), narrow windows.
- Open questions for the operator: should trades be editable or deletable after saving (today they are append-only, which also keeps the later comparison honest)?
- Next session starts: plan chunk 6 (Home with dashed slots).


## 2026-12-21 (night) - Home (chunk 6) and polish (chunk 8) (BUILD-NEW desktop/snapshot/home.py, desktop/app/screens/home.js, lib/home.js, tests/contrast.test.js; REFACTOR useLive hook, app.css, DELETED screens/placeholder.js)
- Goal: finish the app design in order. All five screens now exist; chunk 7 (the three Home feeds) is deliberately not built here.
- Built: Home from existing data with dashed "Not built" slots for the rest (see `docs/manual/08-app.md`); `home` snapshot (4 pytest cases: newest peg reading per asset, whale net in the last day, old data gives no day figure, each source fails alone); `homeView` (5 node tests); a shared `useLive()` hook, also used by Market; a contrast test and visible keyboard focus.
- Verified: 52 node tests and 53 snapshot pytest pass; real Electron `SMOKE` for Home, Events, Agents, Market (chart rendered) and Journal; real Electron window pictures of Home, Market and Journal at 1366x768; headless Edge at 1366, 1600 and 1920 px.
- Found: (1) the contrast test caught the placeholder text at 2.9:1; (2) the first real-window picture of Home stayed on "checking feed" for over 60 s, the same run repeated alone was fine; at that minute A005's daemon logged a restart (`a005.daemon INFO full: BTC/USDT,ETH/USDT` at 23:38 IST), so a feed that was being replaced is the likely cause, but I did not prove it; (3) A001's whale-flow table still ends on 10 Aug and the A001 flows job timed out after 900 s six times in a row (supervisor log), so Home says "no flow recorded in the last 24 h" and shows its age in amber.
- Not built, on purpose: chunk 7 (Tasks 11 to 13: top-200 taker flow collector, stablecoin supply, top-trader ratios). They are new collectors that belong in agents (A009 flow view has its own spec and a plan that waits for his answers) and would register jobs in the supervisor; that is his call. Also not built: Ctrl+K palette (not designed), Windows startup entry (system setting).
- Self-critique. FRAGILE: Home polls the home snapshot every 60 s and the feed every 2 s, each screen starts its own timers (they stop when the screen unmounts); the "no feed" boxes are fixed text. ASSUMED: the A003 `peg` median across venues is a fair single reading. UNTESTED: hours-long runs and memory growth on this 4 GB laptop; widths under 1366 px.
- Open questions for the operator: (a) build chunk 7, starting with which feed? (b) a Windows startup entry for the app, (c) Ctrl+K palette yes/no, (d) delete groups B, C, D of `docs/cleanup-2026-12-21.md`, (e) push `feat/app-v1`.
- Next session starts: his answers to (a) to (e); the app design itself is complete.


## 2026-12-22 - old-data clean-up B, C, D and the three Home feeds (chunk 7) (BUILD-NEW agents/A009.../flow, agents/A003.../supply.py, live/test_supervisor_flow_lane.py; REFACTOR live/supervisor.py, desktop/app/screens/home.js, lib/home.js, snapshot/home.py; data correction: worktrees and probe databases)
- Goal: the operator said (1) build the three Home feeds too, one by one, (2) he had already told me to remove what is no longer useful, carefully, so stop asking, (3) all three, one by one.
- Clean-up (details in `docs/cleanup-2026-12-21.md`): worktree B removed (clean, its commit is exactly `origin`'s branch tip); worktree C removed after saving 8 modified plus 84 untracked files to `archive/app-bw-uncommitted-2026-12-22.zip` (committed); its leftover `node_modules`, the broken `026 B&W` shortcut and 40 files (about 600 MB) of Base-chain and per-chain probe databases went away (Recycle Bin for the files and the shortcut). **I corrected my own list:** `a001-ethereum-20260811T102050Z.db` is the verified snapshot taken before the 11 Aug correction of `a001.db` (this very log says so), so it was kept. A001 doctor passed afterwards and the whole A001 test suite (run from the repo root after the deletion) passed: 1850 passed, 1 skipped.
- Built: **A009 flow view** (new, registered as `partial`, trust 1, no detectors, sentinel PASS): `flow/` + `cli flow`, 24 tests incl. regressions for the forming candle being counted and for non-ASCII tickers (a real run found two: `币安人生`, `牛来`), an architecture test that bans every order/key/signature primitive, recorded real responses as fixtures. Real run: 198 of 200 coins before the fix, 85 s. Writes `data/home/flow.json` and `toptraders.json` (145 coins with a perpetual; top-20 mean 62% long). **A003 supply** (`supply.py`, `cli supply`, 5 tests incl. a regression for a coin with no previous-day figure counting as new money): total $280.9B, 24 h change +$604M. **Supervisor lane `flow`** (`a009flow` every 30 min, `a003supply` hourly) with 4 new tests; I also had to silence the two new jobs in the shared test fixture because every existing `tick()` test would otherwise have run the collectors for real (one hung for minutes before I found out). **Home screen** rebuilt on the feeds: window chips and the Pressure | Whales | Both switch (persisted), headline strip, SVG flowchart, top-20 ladder, top 3 buying and selling; `flowView` has 8 tests.
- Verified: 60 node tests, 54 snapshot pytest, 24 A009, 72 A003, 44 supervisor tests pass; sentinel: A009 PASS (fleet HOLD is T03's pre-existing "no detectors"); real Electron `SMOKE` and a real window picture of Home with the flowchart and real numbers (net -$150M over 24 h, 67 coins bought, 133 sold).
- Found: the Home mockup's tiers by market cap cannot be fully honest: 92 of the 200 coins are outside CoinGecko's top 250, so they are ranked last by volume (counted in `source.mcRanked`); 195 of 198 coins trade under $100M a day on Binance spot, so "thin" marks nearly everything and only the top 20 show it; the stablecoin top "minted" list shows a +$683M move in one coin (USDX), which is DeFiLlama's number, not checked.
- Self-critique. FRAGILE: the collector makes about 400 requests per run through 8 threads on a laptop network (85 s, weight guard at 1200 of 2400); CoinGecko's keyless limit is not guarded beyond one request per run; the per-coin pressure bar is 24 h only. ASSUMED: Binance spot taker buy volume (kline column 10) is a fair "money bought" measure; CoinGecko symbols are matched by ticker plus a 35% price check. UNTESTED: a full day of scheduled runs, the supervisor lane under the real supervisor (only its unit tests ran; it picks up after the restart), behaviour when Binance blocks the region.
- Open questions for the operator: the top-trader mean uses only 20 coins and is a proxy; should Home also show Binance's global long/short next to it? And: do you want the A009 order-block board (the rest of its design) built now that A009 exists?
- Next session starts: look at `supervisor.log` for the first scheduled `A009 flow` and `A003 supply` runs.
- Restart: the operator's old app instance (PID 9764, started 21 Dec 21:37 with the old code) was closed and the Desktop shortcut `026` started a new one, because he asked me to remove what is no longer useful. The new supervisor started the `flow` lane at once: `A009 flow` exit 0, 200 of 200 coins ok (the non-ASCII fix works), 147 top-trader coins, 82 s; `A003 supply` exit 0; `live.json` fresh; T01 answers on port 8000. The services were down for about 30 seconds. The other session's `research/improve` processes were not touched.
- Push (2026-12-22, operator said yes): `git push -u origin feat/app-v1` succeeded; the branch now tracks `origin/feat/app-v1`. Before pushing I scanned the 14 new commits and the saved `archive/app-bw-uncommitted-2026-12-22.zip` (5.3 MB, the only file over 5 MB) for secret-like strings: none. **Correction:** my earlier message said "8 commits"; it was 14 (35 ahead of `origin/main` counting the design branch's own commits). No pull request opened, nothing merged into `main`.


## 2026-12-22 - boot map on Binance's own market lists (BUILD-NEW desktop/binance-map.js; REFACTOR desktop/boot.html; MINOR-FIX desktop/main.js)
- Goal: the operator asked to remove the three limits of the boot heatmap (only Binance's top 50 by volume, size by volume instead of market cap, no sectors) and to take the data straight from Binance's heatmap.
- Looked first: Binance's own spot heatmap covers only the top 30 and sits inside the trading screen (per its help page), so I read what Binance's Markets page loads: `bapi/asset/v2/friendly/asset-service/product/get-product-static` (1045 products with circulating supply and Binance's tags) and `...-dynamic` (prices and volume). Plain HTTPS GET with an honest user agent answers 200 (about 1 s), no cookie or key.
- Built: `binance-map.js` (filters, market cap, sectors, two-level squarified treemap, summary, A005 fallback, cache, backoff; 26 tests written first), the boot page now draws the ready layout with sector boxes and honest titles (colour scale +/-10%), `main.js` reads the map only while the boot page shows. Test hook `NO_SERVICES=1` for `BOOT_SHOT`.
- Verified: 86 node tests pass; live fetch through the module (100 coins, 9 sectors, about 1.1 s); headless Edge pictures of the Binance map and of the A005 fallback; a real boot window photograph (`BOOT_SHOT`, no services). The log shows the page accepted the push.
- Found: (1) robots.txt says `Disallow: */bapi/` for all crawlers; these are website endpoints, not the documented API, so they can change. I told the operator and left `BOOT_MAP=a005` to switch it off. (2) The old A005 top-50 map had tokenized stocks in it (NVDAB, GOOGLB, MSTRB, ...); the new map leaves them out. (3) The app I started this morning was off from 09:06 IST: Windows' log shows the laptop was shut down at 09:06 and back at 09:11; 026 is not in Windows startup, so nothing came back on its own.
- Self-critique. FRAGILE: an undocumented response shape; 100 tiles leave about 20 too small for a label (hover shows the name); sector choice is a fixed priority over Binance's multi-tags (BTC lands in Payments). ASSUMED: Binance's `cs` is circulating supply in coins (BTC 20.1M matches). UNTESTED: many boots in a row, a day of Binance failures, the map on a much smaller screen.
- Open questions for the operator: keep the website endpoints or use the documented API only (then no market cap or sectors)? Add 026 to Windows startup so a shutdown does not leave the fleet off? Should Home's tiers use Binance's market cap too (removes the CoinGecko dependency)?
- Next session starts: restart behaviour (startup entry) or A001 flows timeout.
- Also (MINOR-FIX `desktop/main.js`, BUILD-NEW `desktop/hand-over.js`): the first launch with the new map (09:28) switched to the app before the boot page had finished loading (log: "page failed to load" at hand-over), so the map was not seen: the 25 s timer started with the program while the page took over 20 s on a cold machine. The timer now starts when the page appears (60 s hard cap), 3 tests; a second window measured 10.2 s to load with the machine busy. 89 node tests pass. The app started by me through Explorer (PID 8756) runs the previous main.js; the fix applies at its next start.


## 2026-12-22 (evening) - boot screen stays until Skip; services start one at a time behind it (BUILD-NEW desktop/start-order.js; REFACTOR desktop/main.js, hand-over.js, boot.html; MINOR-FIX preload.js)
- Goal: the operator said the start window disappears too fast: keep it at least 5 seconds, never remove it on its own, give a Skip button to the dashboard, and start the systems one by one in the background while the heatmap shows.
- Built: no automatic hand-over (only a 60 s safety net if the page never appears); Skip button (enabled after 5 s, Escape too; the old any-key hand-over removed because a stray keypress closed the screen); `startInOrder` (T01, A005, A013, supervisor; next one only when the previous is up or its wait ran out) with waiting/starting/online LEDs and a progress line; services begin once the boot page is on screen (45 s at the latest); map refreshed at most once a minute and only while visible (the screen can now stay for hours); logo animation slowed and paused when unfocused.
- Verified: 93 node tests pass (start order 5, hand-over 2); headless Edge at 3 s ("Skip in 2 s", disabled) and 8 s ("Skip to dashboard" / "Open dashboard" when all up); a real test window driven over Chromium's debug port: still on the boot page at 58 s (the old timer would have left at 25 s), Skip led to `index.html`; a real run with services logged `starting T01, A005, A013, supervisor` in order, the duplicates refused themselves (locks) and the operator's running services were untouched.
- Found: on this laptop the boot page takes 10 to 26 s to appear when the machine is busy (Electron start-up on the slow disk); that is why the 5 s count starts at the page, not at program start.
- Self-critique. FRAGILE: supervisor "up" comes from the process or a fresh `live/state.json`; A013 from its process or a fresh arb file. ASSUMED: 5 s means "at least 5 s before Skip works". UNTESTED: a real cold start with all four services actually starting (the running instance already had them), many hours on the boot screen.
- Open questions for the operator: none new. Still open: a Windows startup entry for 026.
- Push (2026-12-22 evening, operator: "commit and push"): the five commits since the first push (CoinGecko credit, Binance boot map, hand-over fix, stay-until-Skip, this note) were pushed to `origin/feat/app-v1` after a scan for secret-like strings and files over 5 MB (none). The other session's uncommitted files (`research/improve/*`, `research/onchain/`, the direction15 spec) were left alone. Not merged into `main`, no pull request.
- Fresh start on the operator's laptop (2026-12-22 19:36, old 09:28 instance closed first): the boot page appeared after 10.8 s, T01, A005, A013 and the supervisor started in that order, and 75 s later the screen was still there. The reason the new screen had "not happened" for the operator: the old instance was still running in the tray, so "open" only brought its window forward. Found and fixed: A005 was counted as up at once because of the live.json the old instance had written 14 s earlier; it now counts only when written after this start (`fedSince`, 1 regression test; takes effect at the next start). 94 node tests pass.
- Merge into `main` (2026-12-22, operator: "main me kar do but phle proper check karo"): first a clean copy of the commit (a temporary worktree) ran every test folder on its own - 3,592 Python tests passed, 1 skipped (`integrations/CIE-OS/tests` holds no tests), 94 node tests, sentinel scan with no FAIL (fleet HOLD = T03 has no detectors, as before); the five app screens passed a real-window SMOKE; the start screen was tested on a real fresh start. `main` and `origin/main` were both ancestors of the branch, so `main` was moved forward without a merge commit and without switching the shared checkout (another session works in it), then pushed. This brings the 2026-12-19 A013 merge and the design work that were waiting on local `main` to GitHub too.


## 2026-12-22 (night) - no side scrollbar in the app (MINOR-FIX desktop/app/app.css)
- Operator asked to hide the scrollbar on the dashboard. `html { scrollbar-width: none; }`; checked in a real window over the debug port: bar width 0, content still taller than the window, `scrollTo` moved the page.
- Seen while checking, not changed: Home's top-200 flow (A009) counts Binance's tokenized stocks as coins (29 of 200 on this run, -13M of the -146M 24 h net); the boot map already leaves them out. Waiting for the operator.
- Session closed (2026-12-22, about 20:30 IST). Report: `docs/handoff/2026-12-22-session-summary.md`. Next session starts with the tokenized stocks in Home's flow (A009 universe) or the Windows startup entry, whichever he picks.

## 2026-12-22 (late night) - A009 structure marks and the fair value gap study (BUILD-NEW)
- Operator's strategy: on any coin and timeframe mark fair value gaps (most important), trend and breakouts over 200-300 candles, Fibonacci last; then measure on downloaded data how often price came back. Built in A009 (read-only, marks only); when it gets entries, stops and orders it becomes a new T-series agent that reads these marks.
- BUILD-NEW `agents/A009_Technical_Pattern_Intelligence/structure.py`, `tests/test_a009_structure.py` (16 tests, includes a look-ahead check verified against a planted bug), `research/fvg/` (pre-registration written before the run, study, 4 tests, results, report). REFACTOR `cli.py` (adds `structure`; `flow` unchanged for the supervisor).
- Method check before real data: on random candles real minus fake is about 0 on every measure.
- Result: gaps are no different from fake zones on 15m, 1h, 4h, 1d; Fibonacci band and trend add nothing steady; 15m retest "held" +3.2 points (14/14 coins, both years) and 1d false breakout -7.1 (nearly all year 1) are the only passes of about 50 comparisons.
- Self-critique. FRAGILE: the study data lives in git-ignored `data/old-worktree-data/`. ASSUMED: the desk the operator means is the app's Market screen. UNTESTED: fees, stops, entries; the marks on the Market screen (not built).
- Open for the operator: approve the chart picture (`docs/superpowers/mockups/a009-fvg-chart.png`) before it goes into the app.

## 2026-12-22 (night, 2) - FVG marks on the Market screen, the gap traded, two new coins (BUILD-NEW)
- Operator: put the marks in the app, download all data of new coins (HOMEUSDT, 龙虾USDT), apply the same strategy and test so the truth about fair value gaps comes out.
- BUILD-NEW `desktop/snapshot/marks.py`, `desktop/app/lib/marks.js` (+ tests), `research/fvg/{PREREGISTRATION_2.md,fetch_new.py,trade.py,test_trade.py,check_random.py}`. MINOR-FIX `desktop/ipc.js`, `desktop/snapshot/__main__.py`, `desktop/app/screens/market.js`, `app.css`, `desktop/market-data.js` (96/96/90/90 candles -> 300). MINOR-FIX `research/fvg/study.py` (event index on rows; 4h/1d keep volume).
- Data: data.binance.vision perpetual archives, SHA-256 checked, 68 MB in `data/research/fvg_new` (git-ignored): HOME 805,710 1m candles from 2025-06-10, 龙虾 411,150 from 2026-03-11, none missing.
- Result: every gap traded (near edge, stop beyond far edge, 2R, 0.10 % fees) on 14 coins: 15m -0.44, 1h -0.21, 4h -0.10, 1d -0.06 R a trade; before fees -0.00 to -0.03. New coins the same on 15m/1h/4h; 1d +0.47 on 42 trades (30 HOME) passes the written rule and is not evidence. No filter helps.
- Found by checking the method: the written verdict "gap adds something" also passes on random prices (+0.026 R at 2R, +0.045 at 1R), so the test leans towards the real gap. Real data shows +0.035 to +0.053 on 15m/1h; at most about 0.03 R is left on 15m, against 0.43 R fees. The verdict is reported as not trustworthy, the rule was not rewritten.
- Verified: A009 40, research/fvg 15, desktop snapshot 56, app 97 node tests, root 7, bootstrap 214, sentinel 44 pass; sentinel A009 PASS (fleet HOLD is older); headless Edge pictures with real ETH 1h data; the real ipc runner called the real Python.
- Self-critique. FRAGILE: marks re-read every 60 s from the network, 3 s each. ASSUMED: 0.10 % round-trip cost. UNTESTED: a real Electron window with the marks; 1-minute intrabar order (downloaded, not used); funding. The random-price model is simple, so the leftover 0.03 R is rough.
- Next session: only on a new idea, with its own pre-registration; run `check_random.py` on any new verdict first.

## 2026-12-22 (night, 3) - the strategy is called FVG (MINOR-FIX)
- Operator named it FVG: the Market screen switch reads "FVG". Nothing else changes; the test result stands (no edge, loses after fees).

## 2026-12-22 (night, 3) - operator's paper rules, restart from zero, Alpha Arena study (BUILD-NEW / REFACTOR / data correction)
- Operator asked: remove the old paper data and start from 0; no trading under 15 m "in code"; study other bots' mistakes; rules: 10 USD only, coins priced under the capital, 10 % per trade with 1 % max loss and several trades allowed, 20-26 % after 100 profitable trades.
- T01 (REFACTOR): wallets 10 USDT; `tradeable_timeframe` clamps to 15 m; coin-below-capital, size caps (10 % / 26 %), fee-inclusive 1 % risk, exchange minimum per spot coin (rounded up to at most 12 %, stop sale still above the minimum) in spot and futures paper paths. Chart select no longer offers 1 m / 5 m. `real_engine.py` and the gate untouched.
- T03 scalper / live engine / papertrade and T04 CLI (MINOR-FIX): nothing under 15 m.
- Data correction: bot stopped through `/api/stop`; 97 paper trades, equity curve and learned params archived to `agents/T01_.../data/archive/` and cleared; both wallets 10; active symbol DOGE/USDT. Bot stays stopped until the app is restarted.
- `research/alpha_arena/` (BUILD-NEW): 38 AI bot accounts from public fills; fill counts match the source page 38/38; 5 up after fees; details in REPORT.md.
- Verified: T01 184, T03 221, T04 77, tests + bootstrap + security 265 pass; live smoke on DOGE: 1.02 USDT order, full stop costs 0.1 % of wallet.
- Self-critique. FRAGILE: the 12 % round-up is my addition; paper does not model lot-size steps. ASSUMED: "half of capital" in the request is not a second rule (price < capital used). UNTESTED: the restarted app on the new code; a real-exchange order. Consequence: at 10 USDT only the unproven spot vote on 1-USDT-minimum coins can trade; futures, trend and arbitrage cannot. R4 and R5 of the rulebook are not in code. The spot bot watches one coin, so "several trades" is allowed (max 3) but in practice one at a time.
- Open questions: futures at 10 USDT needs 5x leverage or more capital, or stays off; the 100-wins step counts wins, not net profit.
- Next session: restart done -> check the first DOGE paper trades; the operator's futures decision; then the desk plan.

## 2026-12-22 (night, 4) - pullback to the counter candles ("order block") tested (BUILD-NEW)
- Operator: 1-2 opposite candles inside a run, price peaks, returns to them and goes on; test on HOME (21 Dec example) and other coins, both directions.
- BUILD-NEW `research/pullback/{PREREGISTRATION.md,pullback.py,test_pullback.py,REPORT.md,results.json,results.md}`. No app, agent or order code touched. Not committed.
- Rules fixed before the run; version B (no swing trend, waits 200) added after looking at the example day, before any result.
- Result: no timeframe makes money after cost on 14 coins or HOME + 龙虾 (interval never above 0); price returns as often as to a fake zone; after returning, the old peak comes before the stop about 1 in 4. Random-price check of this control: real minus fake about 0.
- The example: under B the trade is taken 22 Dec 08:00 IST and stopped at 18:15 before price rose.
- Verified: research/pullback + research/fvg tests pass (offline); example checked on live spot candles.
- Self-critique. FRAGILE: results depend on the data folders, git-ignored. ASSUMED: India time for the operator's window; 0.10 % cost. UNTESTED: other stop widths (deliberately not tried).
- Next session: only a new idea with its own pre-registration.

## 2026-12-22 (night, 5) - count of pullback patterns and returns (BUILD-NEW)
- Operator: how many such trends in all the data, and in how many did the market come back to the candle.
- BUILD-NEW `research/pullback/count.py`, `counts.md`; REFACTOR `pullback.py` (`zones()` shared by trade and count, rows unchanged on a before/after check). 19 tests pass.
- 52,869 patterns; 23,572 got 2 ATR away first; 22,985 of those came back ever (98 %), 65 % within 50 candles; fake zones 97 %. Not committed.

## 2026-12-22 (night, 6) - two red candles in one trend: return to each (BUILD-NEW)
- Operator: how often price comes back to the second red candle too, up and down, all data.
- BUILD-NEW `research/pullback/stairs.py`, `stairs.md`; addendum 2 in the pre-registration before the run; 22 tests pass.
- Within 200 candles: red 1 81 % (fake 82), red 2 63 % (65), 78 % of red-1 touches go on to red 2. No difference from fake; up and down alike. Count only. Not committed.

## 2026-12-22 (night, 7) - the pullback study is named CCZ (REFACTOR)
- Operator chose the name CCZ (Counter Candle Zone). `research/pullback/` moved to `research/ccz/` (untracked, so a plain move); report and table titles updated. The three entries above name the old folder.
- Kept apart from the "order block" of the A009 board design (2026-12-19), which has a different rule.
- No app switch: CCZ is a study only.
Committed on feat/app-v1 with the entries of nights 4 to 7.

## 2026-12-23 - HOME order book recording, forward paper test of FVG and CCZ, CCZ for Binance's editor (BUILD-NEW)
- Operator: record the HOMEUSDT order book, let the two strategies train/tune on live data; CCZ on HOME and BTC; a code file for Binance. "Never harm real money."
- MINOR-FIX `research/improve/record.py` holds the laptop awake while it runs; started for BTC and HOME.
- BUILD-NEW `research/forward/{PREREGISTRATION.md,paper.py,test_paper.py,check.md}`: paper only, public candles, no key. Fixed rules beside a daily re-choice (48 settings per strategy, last 90 days). Started 03:40 UTC.
- Replay before going live (`check.md`): no arm makes money on HOME, BTC or random prices; tuning only loses less.
- BUILD-NEW `research/ccz/{coins.py,coins.md}`: CCZ on HOME and BTC perpetuals, no timeframe's interval above 0.
- BUILD-NEW `research/ccz/binance_ccz.txt`: **does not work** (0 trades on 15m and 1h, no error). Binance's editor has no limit/stop order, drops values set inside `if`, and `valuewhen()` / `prev(highest())` gave nothing in probes; heavier scripts hang the page. Labelled in the file.
- Verified: research/forward 7 tests (same R as the two studies, the day's choice does not see the future, ledger stable), research/improve 24.
- Self-critique. FRAGILE: the runners are plain background processes; a reboot or a closed lid stops them and nothing restarts them. ASSUMED: 0.10 % cost, no funding. UNTESTED: a full day of the live runner, the change of day in it (covered by the replay only). Minutes the recorder missed are gone.
- Open question: CCZ with its full rules on TradingView instead (limit and stop orders exist there)?
- Next session: `python research/forward/paper.py status`; judge an arm only at 100 closed trades.

## 2026-12-23 (2) - CCZ as a TradingView script (BUILD-NEW)
- Operator said yes to a Pine version with the full rules, since Binance's editor cannot do them.
- BUILD-NEW `research/ccz/ccz_tradingview.pine` (Pine v6): limit entry, stop, old-peak target, 100-candle exit, trend switch; one setup or trade at a time.
- Verified: its pattern and trend blocks, rewritten line by line in Python, give the same result as the study on HOME and BTC, 15m and 1h.
- UNTESTED: never compiled or run on TradingView (Pine editor needs a sign-in; the LuxAlgo checker's sign-in had expired). Order fills follow TradingView's own emulator.
- Next session: the operator pastes it in; fix whatever TradingView reports, then compare its trades with `research/ccz/coins.py`.

## 2026-12-23 - green-run pullback strategy built, tested, paper bot (BUILD-NEW)
- Operator: on the top 200 coins, find runs of 8+ green candles (1-2 red allowed), after 2-3 reds at the top trade both the run's fair value gaps and its 1-2 red candles; train, tune, report problems.
- BUILD-NEW `research/green_run/{PREREGISTRATION.md,runup.py,bot.py,test_runup.py,REPORT.md,results.*,random.*}`. A009 structure marks and A005's lock reused. No agent, app or order code touched. Public candles only (data git-ignored, `data/research/green_run`, ~150 MB). Not committed.
- Result: no setting makes money. His rules 15m -0.52 R (gaps) and -0.38 R (red candles) a trade, fee 0.42-0.58 R, about +0.05 R before fee. Zones beat fake zones by +0.06 to +0.085 R before fee (random prices: about 0): small and far under the fee. Only tuned 4h gap setting is above zero on unseen coins and months (+0.08, interval -0.11 to +0.27): not proven.
- Fixed during the work: the fake-zone control was tilted by volatility (changed after the first real run, noted in the pre-registration); the random-price generator drifted upward; tokenized stocks and stablecoins in the download.
- Verified: 7 tests pass (incl. no-lookahead); random prices pass nothing; `bot.py scan` run once on the live 200 coins.
- Self-critique. FRAGILE: tokenized stocks are excluded by a name list, 6 slipped into the study (<1 % of candles). ASSUMED: "8+ green" = at least 8, pauses of up to 2 reds each, a close below the run's first low ends it; 0.20 % cost; no slippage. UNTESTED: `bot.py run` over many cycles.
- Open question for the operator: run the paper bot forward, or stop here.
- Next session: only a new idea (with its own pre-registration) or the forward paper diary.

## 2026-12-23 (T01) - the spot bot scans every coin with a 1 USDT smallest order (BUILD-NEW / REFACTOR)
- Operator said yes to "scan them together so several trades can really open". Paper only; `real_engine.py` and the gate untouched.
- `bot.py`: `scan_once` / `_scan_tick` / `scan_forever`, once per closed candle, best score first, at most 3 open positions (unchanged limit), same pause flags, T03 veto, loss limit and size rules. The cycle and the scan share `_enter` and `_sell_on_signal` (REFACTOR). A005's watchlist is rewritten after every open and close.
- Paper fills (REFACTOR): buys at the ask, sales at the bid, and the spread counts in the "target pays its costs" gate. Before, both used the last price: on coins with spreads up to 0.52 % (measured, 29 coins) that would have shown results no real order gets. Trend-mode entries still use the last price.
- MINOR-FIX: results under 1 USDT show 4 decimals (T01 page, Journal, metrics); prices under 0.01 show 8.
- `/api/status` has `coin_scan`; new config `SCAN_MIN_ORDER_USDT` = 1.
- Verified: T01 197, desktop snapshot + T01 relay 74, app 97 tests pass; live run on a throwaway wallet: 28 coins read, 12 buy signals, 3 orders of about 1.02 USDT, a full stop costs 0.012 to 0.015 USDT; first scan 57 s (T03 downloads history for new coins), later ones 8 s. A coin with a Chinese name passes the bus relay.
- Self-critique. FRAGILE: three memecoins fall together, so three trades are nearly one bet. ASSUMED: ask/bid of the moment is the fill (no lot-size rounding). UNTESTED: the running app on this code (needs a restart). The vote still has no proven edge; more coins means more trades and more cost.
- Found, not changed: the coin on screen may be bought again seconds after its stop on the same candle (6 of the 29 archived spot trades came within 80 s of the last close, 4 of them after a stop-loss). Scanned coins cannot: one look per candle.
- Next session: operator's answer on the re-entry wait; judge the scan after about 30 closed trades.

## 2026-12-23 (app) - the Market screen is now a trading terminal; bug hunt (BUILD-NEW / REFACTOR / MINOR-FIX)
- Operator: "build my trading dashboard now, like TradingView and Binance, and hunt bugs". It lives inside Market (his rule of today). He approved downloading KLineChart 10.1.1.
- BUILD-NEW: `desktop/stream.js`, `desktop/t01.js`, `desktop/snapshot/t01rules.py`, `app/lib/{chart,desk,indicators,stream}.js`, `app/screens/market-panels.js`, `app/vendor/klinecharts.min.js` + licence, tests `stream`, `t01`, `desk`, `test_t01rules_snapshot`. REFACTOR: `app/screens/market.js`, `app/lib/{market,marks,useData}.js`, `market-data.js`, `ipc.js`, `preload.js`, `app.css`. Removed: `app/lib/candles.js` and its test (the hand-drawn chart).
- What it does: live candles, trades and order book from Binance's public stream; spot and perpetual; 5 indicators, 6 drawing tools; the paper bot's trades, stops and targets on the chart; bot start/stop/emergency; why the bot did not trade; a risk form that saves to the Journal. `docs/manual/08-app.md`.
- Bugs fixed (MINOR-FIX): a failed cache write threw away good candles; prices such as 0.0000003 showed as "3e-7" and neighbouring book prices looked equal; candles were up to 30 s old; coin or timeframe names like "constructor" passed the input check; EMA 200 was worked out from 300 candles, so its value moved once older ones loaded (now 1,000); Home said "null of 0" while the feed had no prices; the new screen said "no agent record" and "events (0)" while the records were still being read (found in the last check); T01 wrote one log line per request into `desktop.log` (`--no-access-log`).
- FOUND, NOT CHANGED (T01 is the operator's call): while the bot is stopped or in emergency stop, open SPOT paper trades are not checked against their stop or target; futures trades are. The panel warns about it.
- FOUND, NOT CHANGED: the futures paper book cannot open a trade with 10 USDT (order 1, smallest order 5); it needs 50 USDT under the 10 % rule. The panel says so.
- Verified: app 125 tests, snapshot 58, 0 failures; every tab, switch and button by hand in a preview with live Binance and T01 data at 1366x690, 1366x768 and 1500x950 (bot buttons, coin choice and Journal save were recorded, not sent); the real Electron window with live book and bot data.
- Self-critique. FRAGILE: the chart depends on KLineChart internals for the price range (`createRange`); with FVG, walls and trade lines all on, a low chart is crowded and some wall labels are left out. ASSUMED: T01's local answers keep their shape. UNTESTED: the bot buttons against the running T01 from the app; several hours of streaming; a network cut in the real window (reconnect is covered by unit tests only).
- Open questions: should spot stops be watched while the bot is off? Futures paper wallet to 50 USDT, or leave futures off?
- Next session: restart 026 (tray, Quit, open again) so the new main process runs, then press the bot buttons once for real (paper).

## 2026-12-23 (T01, 2) - Stop keeps watching open spot trades; no rebuy on the same candle (MINOR-FIX)
- Operator: "fix both". Answers the open question of the app entry above. Paper only; the real engine is untouched.
- `bot.py`: Stop, emergency stop and auto-pause block new entries only; stops and targets are still checked every second on A005's snapshot and every 12 s over REST for coins it lacks. One unreadable coin no longer hides the others.
- `bot.py` + `database.last_close`: after a paper trade in a coin closes, that coin waits for the next candle of the bot's timeframe before a new buy (screen coin and scanned coins alike).
- Tests: 5 new cases failed first. `test_exit_tick_does_nothing_when_stopped` locked the old behaviour and was replaced; one pause-flag test now ages its close. T01 202, T01 relay 18 pass.
- Self-critique. FRAGILE: if the T01 process itself is off, nothing watches (the trade is booked at the last seen price on the next start). UNTESTED: the running app on this code. Trend positions have no stop by design, so nothing closes them while stopped.
- Next session: restart the app, press Stop once with a paper trade open and see its exit still work.

## 2026-12-23 (app, 2) - day-trader-skill rebuilt inside Market; stocks and forex beside crypto (BUILD-NEW / REFACTOR / MINOR-FIX)
- Operator: put github.com/jakeschincariol/day-trader-skill into the dashboard, rebuild it, fix its weaknesses, say what is wrong; then: build it for crypto, stocks and forex, all in one place. MIT licence, credited in the manual; its code was read, never run or copied.
- Its weaknesses: US stocks only, long only, no costs anywhere, a jump over the stop counted as the plain stop, a "Time Machine" that shuffles single candles (so no trend or calm/wild stretch survives), setups never compared with an average day.
- BUILD-NEW: `desktop/{yahoo,alerts}.js`, `markets.json`, `snapshot/setups.py`, `app/lib/plan.js`, `app/screens/market-tools.js`, tests `yahoo`, `alerts`, `plan`, `quotes-ipc`, `test_setups_snapshot`; `research/trade_test/`, `research/setups/` (pre-registration, study, results). Yahoo data in `data/research/yahoo` (9 MB, git-ignored). REFACTOR: `market-data.js`, `app/screens/{market,market-panels}.js`. MINOR-FIX: `snapshot/journal.py` and `journal.js` take stocks and pairs; `main.js`, `ipc.js`, `preload.js`, `stream.js`, `useData.js`, `chart.js`, `marks.js`, `market.js`, `desk.js`, `app.css`.
- Measured first, odds (`research/trade_test`): 9 kinds (3 markets, 3 lengths), 461 to 500 old trades each. Whole past stretches sized to today's swings: 0.9 to 6.4 points off; better than knowing nothing in all nine. The repo's shuffle is clearly worse on intraday coins; on the others the two are close. **Left the pre-registered rule:** the shuffle won the choosing half for stock swing and coin position; one method is used everywhere, written down before the later runs.
- Measured first, setups (`research/setups`): 64 tests on 171 coins, 50 stocks, 20 pairs. None beats an average coin, stock or day after costs. The list says so.
- Bugs found while testing, fixed: Yahoo leaves the close of a US day empty for hours, so the daily chart and the setups were a day behind; with only some limits filled the screen froze; the alert's ring failed in the real window (a missing import, no unit test could see it); `1e-7` in an alert; the bot panel still warned that T01 does not watch spot stops while off, which T01 fixed today.
- Not built: broker (026 never places real orders), analyst (earnings, no source yet), opening range as a setup (measured, worse than average on coins and stocks). News and Congress trades exist (A002, A007).
- Verified: see the numbers below; every new part by hand in a preview with live Binance and Yahoo data at 1366x720 and 1500x900 (Journal save recorded, not sent); the real Electron window in a private profile, chart, list and one test alert (Windows reported it shown); in the preview a "15m candle closes above" alert rang 10 s after the close.
- Numbers: app 142 tests, snapshot 62, architecture 5, window smoke check OK, 0 failures. The odds of `plan.js` equal the study's to the last digit on Apple hours.
- Self-critique. FRAGILE: Yahoo is unofficial, it can be late, change or stop. ASSUMED: stock and forex costs (0.05 %, 0.02 %); entry at the plan's price; the listed stocks are today's winners. UNTESTED: alerts over a whole day and after a long sleep; a real Journal save of a stock from the window; US daylight saving time. The odds overlap heavily: for a 30-day coin trade only about 15 stretches are separate.
- Open question: A005 has no stocks or forex yet. Should an agent own those prices (with a proper source and key) before anything else is built on them?
- Next session: restart 026, set one alert and one limit, then decide on the stock data source.

## 2026-12-23 (rules) - rule book of 131 rules; FVG marks on the perpetual chart (BUILD-NEW / MINOR-FIX)
- Goal: the operator asked for every rule our system can use, written as md files he can read in detail, and for the chart marks on Futures as well as Spot.
- BUILD-NEW `docs/rules/` (index `README.md` + 10 files): structure 12, liquidity 12, zones 14, levels and time 10, candles 21, chart patterns 16, indicators 13, futures 7, setups 12, risk and exit 14. Each has an exact definition, how it is used, how it fails, what 026 has built or measured, and mostly a source. Numbers no source fixes are marked as chosen by us. Definitions agree with A009 `structure.py`.
- Sources: LuxAlgo Library text (free with credit; its indicator code is non-commercial and was not used), smart-money-concepts (MIT) read for comparison, others listed in the index.
- MINOR-FIX A009 `cli.latest(..., market="spot" | "perp")`: perpetual candles from `fapi.binance.com`; `cli structure <COIN> <tf> perp`. The answer names its market. Default stays spot.
- MINOR-FIX app: `snapshot/marks.py`, `ipc.js` (market is only ever spot or perp), `lib/marks.js` (spot marks are never drawn on the perpetual or the other way round), `screens/market.js` (switch on for both, the note says the measurements are from spot).
- Verified: tests written first and seen failing; A009 42, snapshot 63, app 143, 0 failures. Real Electron window with a private profile, PEPE 1h: Perp, Spot and back to Perp, each with its own marks. Fleet services were not started; order, journal and alert paths were blocked in that check.
- Self-critique. FRAGILE: a rule file can drift from `structure.py`; nothing checks that. ASSUMED: the thresholds we chose are starting points, not fitted. UNTESTED: sweeps, order blocks, breakers, CHoCH, candle and chart patterns have no 026 measurement; the FVG numbers come from spot, not perpetuals. Four source links did not open for our automatic check (UCLouvain, UCT, DOAJ, one Binance page), and the candle studies were read as search summaries only.
- Open question: none at the trade, trust or secrets boundary.
- Next session: L06, L02, L03 in A009, then a pre-registered test of M03 on 1h and 4h with fees and random prices.

## 2026-12-23 (A009) - liquidity levels and sweeps: on the chart, and tested on 200 coins (BUILD-NEW / MINOR-FIX)
- Goal: the operator's rules L01, L02, L03, L06 drawn by themselves when he picks a coin, then a test of sweeps on 1h and 4h with fees.
- BUILD-NEW A009 `liquidity.py`: swing levels, equal highs/lows, last finished UTC day's and week's high/low, sweeps, and the M03 setup (sweep, fast break, gap). `cli.latest` adds `liquidity`; one extra request for 60 daily candles, and `liquidity_note` when that fails.
- MINOR-FIX app: switch "Liquidity" (on by default) in `screens/market.js`, layer and note in `lib/marks.js`, label drawing in `lib/chart.js`; toolbar tightened and "Order book" shortened to "Book" so it fits at 1366 wide; `snapshot/marks.py` passes the measured result.
- BUILD-NEW `research/liquidity/` (rules written before the run). **No verdict passed.** Sweep of a strong level at 2R after fees: 1h -0.20 R (13 big coins) and -0.12 R (187 others), 4h -0.16 and -0.08 R; no better than the same wick without a level. M03 to the next liquidity: 1h -0.02 and -0.11 R, 4h -0.12 and +0.06 R (interval -0.08 to +0.19).
- Verified: A009 60, snapshot 64, app 147, study 6, architecture 5, 0 failures. Method check on 24 random series: real minus fake +0.008 R. Real Electron window, private profile, BTC, PEPE perp, HOME and SOL, 1350 and 1500 wide. Fleet services not started.
- Self-critique. FRAGILE: labels can overlap when sweeps are close together. ASSUMED: our thresholds; 0.10 % fee, no slippage; today's 200 coins. UNTESTED: M03 with a 1h level and a 15m entry; sweeps on perpetual candles; sweeps as a filter.
- Open question: none at the trade, trust or secrets boundary. Nothing here licenses an alert or a trade.
- Next session: S05 (CHoCH) and Z06 (order block) the same way: mark, pre-register, test.

## 2026-12-23 (rules, 2) - the rule book completed, put into code, examined, and set in front of T01 (BUILD-NEW / REFACTOR / MINOR-FIX)
- Goal: the operator wants every rule in the system and the agents to work by them, with care for security, and asked for a separate worktree. Built in `.claude/worktrees/rule-engine` (branch `feat/rule-engine`); its first commit is a snapshot of the uncommitted work of F:/026 at 19:54 IST, nothing of ours in it. F:/026 itself was not touched.
- BUILD-NEW rules: 248 more (379 in 19 files): trend tools, oscillators, volatility, volume, Wyckoff, Elliott, harmonics, pivots and Gann, statistics, time, options, sentiment, on-chain, chart types, machine learning, and how to test. `CATALOG.md` accounts for all 801 concepts of the LuxAlgo Library. ThePatternSite blocks automated reading and was left alone.
- BUILD-NEW A009 `rulebook/`: 252 rules as functions, `cli rules`, `config/rules/rules.json` with the reason for each of the 127 without code.
- BUILD-NEW `research/rules/`: one pre-registered exam for all 232 rules with a side. **0 of 626 passed.** 1h: 121 rules lose after fees. Closest: daily trend rules (not better than the same trade after a like move) and W05 on 1d (142 trades, too few).
- REFACTOR T01: `safety/rule_book.py` before every new entry, spot and futures. Refuses on R03, R06, R07, R12, R13, R16, and stays out when it cannot check. Rules without a pass are witnesses in `entry_context.rules`. Switch `RULE_BOOK_ENABLED`.
- BUILD-NEW app: Market > Rules tab (what speaks now, the whole book, search, each rule's text and exam). MINOR-FIX: tabs below the chart closer together.
- Security: the module can only refuse; a test reads its source for orders, wallet writes, keys and the gate, and the engine's for network and file access. `may_trade` works the pass rule out from the numbers, not from a flag. `real_engine.py` unchanged. Page arguments are checked in `ipc.js`; rule texts are shown as text, never as HTML.
- Verified: A009 66, T01 218, snapshot + research 76, app 151, architecture 5, sentinel 44, 0 failures; sentinel scan: A009 and T01 PASS (the fleet HOLD is T03's older "no detectors"). No rule looks ahead (252 rules, 3 timeframes, 4 cuts). Exam on random prices: 0 pass, 5.7 % outside (5 is right). Real Electron window with a private profile: Rules tab on SOL, search, reading a rule, switching timeframe.
- Self-critique. FRAGILE: the wording in docs/rules and the code can drift; only ids are checked against each other. ASSUMED: thresholds marked as ours; one stop and target for all in the exam; today's 200 coins. UNTESTED: T01 with the rule book over days; R06 will refuse about 85 % of calm 15m coins on spot (59 coins, one evening).
- Open question for the operator: merge into F:/026?
- Next session: after 100 closed paper trades, compare the witnesses of winners and losers.

## 2026-12-23 (fleet) - whole system run and checked; why no rule passed; training on real data (MINOR-FIX / BUILD-NEW)
- Goal: the operator: join the rule engine, find why no rule passed, run all of 026, check connections, train on real data, fix what is broken. `feat/rule-engine` joined into this folder (patch, 67 files, nothing of others changed); 026 restarted.
- MINOR-FIX A015: **Bitget changed its announcement answer today** (list now under `data.list`, `createdTime`); 8 hours of listings and delistings were missed. Both shapes are read. 8/8 sources again.
- MINOR-FIX A001: the exchange-flow job never finished (900 s limit, 18 times in 30 h): SQLite walked 925,000 transactions for 53 blocks. The question now starts from the blocks: 10.6 s. The ingest job is sized to its limit (25 blocks, was 40) and has 32 MB of cache. Its flow table had been standing still since August.
- MINOR-FIX A013: four indexes. It read 137 GB of a 7 MB file in an hour and kept the hard disk at 199 %; now about 48 MB in four minutes.
- MINOR-FIX A005, A009, app, journal: coins whose names are not Latin letters (币安人生, 牛来) were refused although T01 trades them, so an open trade had no live price. One rule for names everywhere, addresses are encoded.
- MINOR-FIX A005: late messages of a coin just dropped are no "bad feed message". A002: a weekday in a report of the past ("rose on Thursday") is no coming event. T02 on the bus: says that A005 has no price instead of a TypeError (47 times). Supervisor: the cache job of the deleted dashboard is gone. `start-026.vbs` starts the desktop app, not the deleted dashboard.
- MINOR-FIX T01: a coin already held is said once, not every 12 s; choosing a coin no longer resets the timeframe to 15m. Tuned: 15m to 4h (`research/t01_study/REPORT_TIMEFRAME.md`): it loses about a third as much per unit of risk. It still does not earn.
- BUILD-NEW `research/rules/train.py`, `TRAINING.md`: tuned rules, ridge and boosted trees, learned on year one, judged once on year two: 0 of 5 passed. Why the exam passed nobody: `research/rules/REPORT.md`.
- Known and left: api.bybit.com is reset by the network here (not worked around); futures desk cannot open at 10 USDT (exchange minimum); T03 has no detectors (sentinel HOLD, older).
- Verified: every test folder on its own, 0 failures (A001 212 of the touched parts, A002 103, A003 72, A005 150, A007 78, A009 67, A013 87, A015 and bus reader 233, T01 219, T02 4, T03 221, T04 77, bootstrap 215, orchestrator 114, brain 7, security 44, live 43, app 152, snapshot 66, architecture 7).
- Self-critique. FRAGILE: F: is a hard disk and the laptop has 4 GB; A001 writes 1 GB of random pages there and takes 20 s a block, 2 s of it network. ASSUMED: 4h stays the better timeframe. UNTESTED: T01 on 4h over days.
- Open question for the operator: move A001's database to the SSD (C:, 153 GB free)?
- Next session: read T01's diary after 100 closed trades; forward test of W05 and the daily trend rules.

## 2026-12-24 (T01) - futures paper wallet 100 USDT; everything of 2026-12-23 committed and pushed (MINOR-FIX)
- The operator's decision. At 10 USDT one trade (10 %) was 1 USDT, under the exchange minimum of 5, so the desk had never opened anything. Default and `.env.example` 100; the stored wallet went from 10 to 100 (it had no trades). Spot stays at 10.
- Verified on the running bot: first scan opened 2 longs and 2 shorts of 10 USDT, R06 refused 4, the rules for and against are in `entry_context`. T01 220, app 152, snapshot 66 tests, 0 failures.
- UNTESTED: whether it earns. The vote has no edge (`research/t01_study`); these trades are there to learn from.
- Committed together: the work of several sessions of 2026-12-23 that lay uncommitted in this folder.

## 2026-12-24 (T01, 2) - spot paper wallet 100 USDT; session report (MINOR-FIX / docs)
- The operator's decision. Default and `.env.example` 100 (was 10). On the running wallet 90 USDT were added while T01 was down for a moment: cash 6.84 to 96.84, 3.16 in three open trades, together 99.99. Not a reset: trades, diary and stops stay. One line in `equity_curve` records the step, so the drawdown rule (R16) counts from 100.
- An order is now about 10 USDT, the daily loss limit 3 USDT. The scan still covers only coins with a 1 USDT smallest order.
- BUILD-NEW `docs/handoff/2026-12-24-session-summary.md`: the whole session of 2026-12-23 and 24 on one page.
- Verified: T01 220 tests, 0 failures; the bot answers, paper mode, real orders locked.

## 2026-12-24 (app) - Market in three sub-tabs, live stocks and forex, company earnings (BUILD-NEW / REFACTOR / MINOR-FIX)
- Operator: three sub-tabs crypto, stock, forex; real data in all three (he has the Dhan app for Indian stocks, US and forex left to us); build the Earnings tool; why does the SEC need an email? Own worktree `.claude/worktrees/three-markets`, branch `feat/three-markets`.
- Sources, measured before building: Yahoo's own price stream answers without a key for all 20 pairs and all 15 Indian stocks, 0.4 to 2.4 s after the trade. data.sec.gov answers a program that gives only its name; www.sec.gov (ticker list, filings) wants a contact address. So no email is sent or stored.
- BUILD-NEW: `desktop/results.js`, `companies.json`, tab Earnings, `app/tests/results.test.js`. REFACTOR: `desktop/stream.js` (a feed per market; one line carries a whole list), `desktop/yahoo.js` (stream, reads Yahoo's packed messages without a new dependency), `app/screens/market.js` (sub-tabs; stock lists India, US, Mine). MINOR-FIX: `ipc.js`, `preload.js`, `app/lib/{stream,chart,market}.js`, `market-tools.js`, `app.css`.
- Found and fixed on the way: proxy statements in the SEC's data carry other sums under the same names (wrong fourth quarters for Tesla, Oracle, Coinbase); a year's report must be matched with the nine months as filed then; Exxon's old company number is dead; every change of stock opened a new line (seconds of "line lost"). Operating profit was left out: companies file different things under that name.
- NOT BUILT: Dhan. The app itself cannot be read; its data interface costs 499 INR plus tax a month, its key runs out after 24 hours, and the same prices already arrive. It would add an official source and an order book. The operator's decision.
- Verified: app 160 tests, snapshot 66, architecture 5, 0 failures. Net profit of 32 US companies equal to Yahoo's in every quarter compared; revenue differs for MCD, COIN, V and one JPM quarter (Yahoo leaves parts out). By hand with live data at 1366x728: all three tabs, India and US lists, five stocks, two pairs; the real Electron window in a private profile (TCS with its results; EUR/USD live 6 and about 20 s after the page opened, and once not within the 30 s the check waited, with the disk busy)
- Self-critique. FRAGILE: Yahoo's stream is unofficial and undocumented; it can stop any day (candles and the 30 s prices go on without it). ASSUMED: a price marked "regular" by Yahoo is one the exchange's candles hold. UNTESTED: US stocks live during New York hours (closed at the time of the test; the same code path as India), several hours of streaming, Indian results against the companies' own filings (Yahoo's table has holes).
- The operator said yes to joining it into `feat/app-v1` (F:/026). Open question: Dhan's paid data plan, yes or no?
- Next session: look at a US stock after 14:30 UTC; then decide which agent should own stock and forex prices.

## 2026-12-24 (T01, 3) - the spot scan covers busy coins with a 5 USDT smallest order (MINOR-FIX)
- The operator's yes, now that the wallet is 100 USDT. `collector.scan_symbols`: the 1 USDT coins as before, plus coins with a smallest order up to 5 USDT that trade over 5 million USDT a day. Left out: thin coins (512 qualify by order size, most of them thin), pegged coins, tokenized shares and gold. Without tickers it scans the old list.
- Coins above 100 USDT (BTC, ETH, BNB ...) are read but refused by the operator's own rule "coin price below the capital".
- Verified: T01 221 tests, 0 failures; one real `scan_once` on live prices with a throwaway database: 58 coins, 0 errors, 19 buy signals, 3 opened (LTC among them, a 5 USDT coin), 63 s. 026 was off, so the running bot has not done a scan with it yet.
- A001's block job at its new size: three full runs today, no timeout. From 05:51 UTC it failed at once, ten times (exit 2). Cause: no internet on the laptop from about 05:24 to 08:16 UTC (`getaddrinfo failed`; A015 and A003 failed in the same hours). Not a code fault: run again at 12:40 UTC on the real database, 2 blocks, exit 0.

## 2026-12-25 (fleet) - A004 Social Sentiment dropped before it was built; the slot is free (REFACTOR / docs)
- The operator's decision, after reading the research and the plan: this agent is not needed, something else will take its place later. ID `A004` stays reserved and empty.
- Removed: `agents/A004_Social_Sentiment_Intelligence/` (one README, no code, never registered, not on the bus). The plan and test script of the same day were never committed.
- Freed: `AGENTS.md`, `README.md`, registry comment, manual, teams, and `sources/` (S043 to S046 and S050 have no consumer now; S051 Fear & Greed is read by T03). Dated snapshots (inventory, gap register, research notes, mockups, this log) keep the old name.
- Worth keeping from the research: StockTwits answers without a key, but its terms forbid automated extraction without written permission. In a quick look on BTC 2018 to 2026, Fear & Greed and Wikipedia attention said nothing about the next week in the second half; Fear & Greed mostly repeats the past 30 days (correlation 0.71).
- Verified: sentinel, architecture and app snapshot 115, bootstrap (wire, orchestrate, A003 and A007 adapters) 36, A003 72, A007 78 tests, 0 failures. Sentinel scan: every agent PASS except T03's older HOLD (no detectors). 21 agent folders are left.
- Open question for the operator: what goes into A004?

## 2026-12-25 (fleet, 2) - A017 went into A005, A016 into A003, A010 to T03's daily rule; A008, A011, A012, A014 dropped (BUILD-NEW / REFACTOR / docs)
- The operator's decisions, one by one: join A017 to A005 and A016 to A003 with proper research, keep the best of T01's and T03's trend labels, delete the other four for good, then drop the three joined names. Own worktree `.claude/worktrees/fleet-merge`, branch `feat/fleet-merge`. 14 agent folders are left; all seven were a README only.
- BUILD-NEW A005 `core/crowding.py`: for every perpetual of the Top 50, once an hour, how unusual funding, the 24 h change of open interest and the long/short ratio are against the coin's own past. Field `crowding` in `live.json`, event `a005.market.open_interest_jump` (DET-MKT-OIJUMP-01, implemented), CLI `snapshot`, app: Home > Leverage and Market > Coin data.
- Research `research/positioning` (rules first, 24 coins, two years): of six states only a jump of open interest has a sequel, a wider next day (+0.18 of a usual day beyond the turbulence; tried again on 12 unseen coins: +0.19, 95 % 0.07 to 0.31). 47 of 100 next days are bigger than usual, any hour 38. **No state says up or down**, "everybody is long" included.
- BUILD-NEW A003 hack reports: SlowMist's page and DefiLlama's list every 30 min (`incidents.py`, `sensors/slowmist.py`, `normalization/incidents.py`, `detectors/incident.py`, table `incident`, CLI `incidents`, relay `--incidents`, supervisor job `a003incidents`, event `a003.incident.reported`), shown on Events.
- Research `research/incidents`: DefiLlama is 1 to 3 days late, SlowMist had three hacks of the day before that it lacked. 49 hacks of Binance coins with the alert time read from the number of the X post: -4.6 % in the 24 h before the alert, -0.7 % in the 24 h after (not proven). Information, no signal.
- Research `research/regime`: T01's ADX (says "trend" 86 % of the time), T03's 15m and 1h label and T03's daily rule: none knows whether the next 24 h trend. Kept as the shared one: the daily rule, already on the bus. No bot's behaviour was changed.
- Gaps found and fixed: (1) the librarian never listed `a003.*`, so nothing A003 published had reached the brain; now in `defi`. (2) An older supervisor test ran the new job for real, against the internet; a guard now fails any test that starts a real job (118 s to 2 s). (3) First live run: a name file of an older make stopped every poll; torn or old files are read again. (4) The new block on the Market screen was below the fold.
- Verified: A003 95, A005 172, bootstrap 221, orchestrator 114, security, architecture and brain 56, live 43, snapshot 68, app 162, studies 10 tests, 0 failures. Live: 35 of 44 perpetuals read in three minutes, a real jump (SUPER, open interest +224 % in 24 h) carried from Binance to bus and brain in a throwaway store; both hack lists read, 118 and 20 entries. Real Electron window: Home, Market, Events.
- Self-critique. FRAGILE: SlowMist is a web page (a changed layout fails loudly); Binance's list of coin names is undocumented. ASSUMED: a hack belongs to a coin only when the names are equal, so Onyx L1 (XCN) is missed. UNTESTED: a full day in the running 026; how late SlowMist is (measured from now on by `first_seen`; web.archive.org is not reachable here). The second crowding run is new coins, not new years.
- Open questions for the operator: join into `feat/app-v1`? Should a hacked coin stop T01 from opening new paper trades on it for some days (it can only refuse)?
- Next session: A006 as a small calendar (CPI, Fed, jobs), then the test of token unlocks for A018. After a month read `first_seen` less `alert_ms`.

## 2026-12-26 (fleet) - the reserved number A004 is gone too (docs)
- The operator's decision: no free slot is kept. The rows and notes of `A004` are out of `AGENTS.md`, `PROJECT_STATE.md`, the registry comment, the manual and the team pages. Dated snapshots (inventory, gap register, research notes, this log) keep the name.
- Verified: sentinel scan as before (every agent PASS, T03 its older HOLD).

## 2026-12-26 (A006) - the macro calendar: dates, forecasts, official results, quiet times (BUILD-NEW / MINOR-FIX / docs)
- Operator: build A006 completely with proper research; yes to a small calendar in an own worktree. `.claude/worktrees/a006-macro`, branch `feat/a006-macro`. Design: `docs/superpowers/specs/2026-12-26-a006-macro-calendar-design.md`.
- Research `research/macro` (rules first; 11 kinds of US news, 2020 to 2025, 5-minute candles of BTC, ETH, SOL, EUR): **five move Bitcoin** against the same minutes of ordinary days: Fed 2.9 times, jobs 2.2, CPI 2.1, PCE 1.7, PPI 1.5. GDP, retail sales, JOLTS, ISM, jobless claims, Fed minutes: not shown. The half hour before is calm. CPI against forecast told the way in 69 % of cases in the first 30 minutes, 46 % from then to 4 hours: nothing left to follow. "The first move turns round" (D08): 44 to 52 %, not shown. The dollar (B15): linked on 12 % of days, next day right in 47 %: not shown, no code.
- BUILD-NEW A006 `groups.py`, `sources.py`, `agenda.py`, `cli.py`, `config/schedule.yaml`; file `data/macro/calendar.json`, log of results and moved dates. Forecasts are frozen at the release; a result needs its own month.
- BUILD-NEW `bootstrap/relays/a006.py`, event `a006.macro.release` (DET-MACRO-RELEASE-01, implemented), bus question `next_release`, brain namespace `macro`; supervisor job `a006` every 10 min in the flow lane.
- MINOR-FIX T01 `rule_book.py`: **R11**, no new paper trade from 30 min before the five releases until Fed +2 h, CPI +1 h, others +30 min. It can only refuse; without a calendar T01 trades as before and logs it once. Real-trading gate, stops and exits untouched.
- BUILD-NEW app: Events has the calendar (side column and filter Macro), Market one line from a day before, amber in the quiet time (`app/lib/macro.js`).
- Found on the way: (1) the Fed changed its 2027 plan in November (no decision in October), so its dates are read, never typed; the note on January 2028 on that page was first taken for a meeting of 2027. (2) www.bls.gov refuses programs: respected, dates come from the White House schedule, figures from BLS's open interface. (3) FRED does not answer here. (4) The past calendar carries midnight in Tehran as the hour: turned into New York time every day was one too early; the day as written matched the Fed 32 of 32. (5) In review: a release of the last six hours vanished when its list moved on; one dead list would have put the whole job into backoff.
- Verified: replay of December's releases against the live sources (jobs, Fed, CPI, PPI, retail, GDP, PCE: 7 of 7 read); results carried to a throwaway bus and brain; real Electron window, Events and Market. Tests, 0 failures: A006 28, research 7, bootstrap 226, T01 226, A009 67, orchestrator 114, security 44, architecture 7, live 43, brain 7, snapshot 70, app 166.
- Before that, on `feat/app-v1`: every suite of the fleet once in full: 3,836 passed, 1 skipped, 0 failed.
- Self-critique. FRAGILE: the forecast comes from one unofficial file that can end any day; the Fed's and BEA's words are read as text (a change fails loudly). ASSUMED: 30 minutes before is the rule book's number, not a measured one. UNTESTED: a release read live in the minutes after it came out (first: jobs 8 January, CPI 13 January 2027); whether quiet times make T01 lose less.
- Once a year, in October: type next year's dates into `config/schedule.yaml` (`doctor` warns 60 days ahead).
- Open question for the operator: join into `feat/app-v1`?
- Next session: after 13 January compare `read_at` with the hour of the release; then the study of token unlocks for A018, the last empty agent.

## 2026-12-26 (A006, 2) - all three markets, three forecasts, no typed dates, the minutes after a release, rates and India (BUILD-NEW / MINOR-FIX / docs)
- Operator, after reading the first part: news moves crypto, stocks and forex, not only crypto; 8 and 13 January must not be missed; find something for the day Forex Factory's list ends; build yields, currencies and India's figures; automate the yearly dates; why was one test skipped; then commit and push everything.
- Research `research/macro/markets.py` (rules first; `markets.json`, `days.csv`): he was right. In the hour of the release the S&P 500 future moves 3.0 times its usual range on jobs and CPI, 1.8 on PPI, 1.35 on ISM, and on Fed days (3.1 in the hour, 19 decisions; shown by the day). The euro hears ten of eleven kinds of news (Fed 3.2, jobs 3.1, CPI 3.0 ...), gold jobs, CPI and ISM. **The Nifty was not shown to move**: not its next opening after US news or India's CPI, not the day of the RBI.
- Forecasts measured against the published figure, 2020 to 2025: Forex Factory misses core CPI by 0.12, the Cleveland Fed's nowcast by 0.15, last month's figure by 0.15. Kalshi unmeasured; from now on all three are kept beside every result.
- BUILD-NEW A006 `world.py` (ECB, Bank of England, Bank of Japan, RBI, MoSPI), `forecasts.py` (Kalshi, Cleveland Fed), `context.py` (policy rates, US and Indian yields, currencies, dollar index from the ECB's fixing, India's newest figures; `data/macro/context.json`).
- REFACTOR A006 `agenda.py`: dates come from ten lists that check each other; `config/schedule.yaml` is only the last resort. `follow`: a run that starts up to 12 minutes before a release waits and asks 20, 50, 80 ... seconds after it. A missing result is looked for during ten days. A lock keeps two runs apart.
- BUILD-NEW supervisor lane `macro`; `live/install-macro-task.ps1` (Windows wakes the laptop for the releases; **not installed**, only `-Show` was run). MINOR-FIX `is_stale`: a lane that waits for a release is not a dead one.
- App: "moves Bitcoin, US stocks, currencies, gold" with the numbers, every forecast in the tooltip, a table of rates, bonds, currencies and India; Market warns per market.
- MINOR-FIX A001: the skipped test (Windows lets only administrators make symbolic links) now uses a junction and switches the first lock off, so the second one is tested alone. Broken on purpose, it fails. No test of the fleet is skipped any more.
- MINOR-FIX A015 `core/filelock.py`: a full run of the fleet's tests failed there once, untouched by this work. Windows says "permission denied", not "exists", in the moment the last holder's lock file is being deleted; the writer crashed and its entry was lost. It now waits; the wait can no longer run past its deadline either. Two regression tests.
- Found on the way: (1) the ECB words its October meeting another way, the first reader missed it. (2) The Cleveland Fed's CPI figure stood under the PCE release too. (3) One broken connection to Kalshi took all forecasts along; now one question fails alone, and a broken line is asked twice. (4) **Correction to the entry above:** the replay of December's releases used 11 December for PPI; it came out on the 15th. The figures read were right, the day was an assumption.
- Not worked around: www.bls.gov, the RBI's new website, Nasdaq's calendar, FRED and Stooq refuse programs or do not answer; Dukascopy was too slow.
- Verified: every suite of the fleet in full, 3,939 passed, 0 failed, 0 skipped (A001 1852, A015 230, bootstrap 227, T01 226, T03 221, A005 172, app 169, A006 with research and snapshot 148, orchestrator 114 and the rest); a rehearsal of 8 January on a made-up clock (figure 95 s late, read within a minute); the real command once against all sources; Events, Macro and the rates table in a real Electron window. Sentinel: A006 PASS, T03 its older HOLD.
- Self-critique. FRAGILE: twelve pages and interfaces are read as they are worded today; each fails loudly and alone. The copy of the BLS and Census schedules belongs to a third party. ASSUMED: India's figures come on the ministry's fixed days (true for 2026 but the change of base in June); the CPI days before 2026 in the study follow the same rule. UNTESTED: a release read live in its first minutes; Kalshi's accuracy; the Windows task itself; whether quiet times make T01 lose less.
- Open question for the operator: install the Windows task for 5, 8 and 13 January?
- Next session: after 28 December, 5, 8 and 13 January read `seconds_after` in `data/macro/log.jsonl` and set `runtime_verified` in the registry; then the study of token unlocks for A018.

## 2026-12-26 (A006, 3) - first look 3 seconds after a release; the Windows task is installed (MINOR-FIX / docs)
- The operator's decisions: 3 seconds instead of 20, and yes to the task "026 macro news".
- A006 `agenda.py`: 3, 6, 10, 20, 35, 60 ... seconds, then every half hour for two hours, then every three hours: 24 questions in a day without a result, BLS allows 25. The laptop's clock is 0.3 s off (time.windows.com). 3 s is when A006 asks first; when BLS, the Fed or BEA put the figure out is theirs, and has not been seen live yet.
- `live/install-macro-task.ps1`: takes the Python program itself, not the shortcut in WindowsApps.
- The task is installed on the operator's laptop: 12 times from 5 January to 17 February 2027 (JOLTS, jobs 8 January, CPI 13 January, PPI, retail, Fed, GDP and PCE), as himself without administrator rights. Started once by hand through Windows: result 0, calendar renewed.
- Verified: A006, its relay and the supervisor 121 tests, 0 failures; three of them failed before the change.
- UNTESTED: waking from sleep (on the charger only: this power plan forbids wake timers on battery). The list of times does not renew itself; run the script again before 17 February.

## 2026-12-26 (A006, 4) - the Windows task renews itself, the laptop's days are in the app (BUILD-NEW / MINOR-FIX / docs)
- The operator: put the days on which the laptop must be ready into the app's calendar, and renew the task by itself every seven days instead of by hand before 17 February.
- BUILD-NEW `bootstrap/wake.py`: after each run of A006's relay (026 or the task itself) the task gets the releases of the next 60 days, every seven days, and at once when a date of the next two weeks moved. Only its times change, never what it starts. A failure keeps the old times, is written down and tried again after an hour. Removed by the operator: it does not come back.
- REFACTOR `live/install-macro-task.ps1`: takes its times from the same place; needed once.
- App: "Laptop must be ready" on Events, and "Laptop ready from ..." under each such release; says when the task is missing, failed or was not renewed for 14 days.
- Verified: for real through Windows, the task was cut down to 2 times and its record made 8 days old; its own run brought it back to 12, result 0, wake settings kept. Photographed in Electron.
- UNTESTED, as before: waking from sleep. ASSUMED: the laptop is on at least once in 60 days; then the times never run out.
- Committed and pushed with part 3 at the operator's yes. Tests of the touched parts: 642, 0 failures.
