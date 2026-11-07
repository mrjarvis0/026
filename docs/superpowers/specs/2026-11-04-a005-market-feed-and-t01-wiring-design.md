# A005 live market feed + T01 wired into 026 — design (sub-project 1)

- **Date:** 2026-11-04 · **Status:** draft, awaiting operator review · **Path:** architectural
- **Part of:** the operator's request "make T01 part of 026, then rebuild it" (see *Where this sits* below)
- **Governing law:** [`AGENTS.md`](../../../AGENTS.md) §0/§4/§5, [ADR-0002](../../adr/ADR-0002-gated-execution-charter.md), [ADR-0005](../../adr/ADR-0005-sqlite-event-bus.md), [`docs/teams/03-trading-desk.md`](../../teams/03-trading-desk.md)

## 1. Intent (what the operator said, and what I assumed)

Said: T01 feels separate from 026. Wants it to be a trading bot that analyses the market 24/7; "if a market agent already exists, tell me and connect it, if not build one that analyses the market so trading gets better"; data updated every second; connect to the operator's Binance broker; test thousands of ideas; learn from its own mistakes; use `Jakeschincariol/day-trader-skill`. Hard rule: nothing dummy, everything real-time, **no database that keeps filling up**. Chosen for this slice: watch **Top-20 USDT pairs by volume + the bot's coin**, hand data over through a **snapshot file** (approach A).

Found: no market agent exists as code — `A005` is a README only (`agents/A005_Market_Data_Intelligence/README.md`). T03 has a Binance data connector, backtest runner, optimizer and a `learn/` package, but is `runtime_verified: false`.

Assumed (correct me): "50 = market" meant A005; "every second" means updates about once a second, not every individual trade.

## 2. Where this sits — decomposition

This spec is **sub-project 1 of 6**. Each later one gets its own spec → plan → build.

| # | Sub-project | Note |
|---|---|---|
| **1** | **A005 live market feed + T01 connected to it through the kernel** | this document |
| 2 | Idea lab — test thousands of strategies with walk-forward / out-of-sample checks | reuse T03 `core/backtest`, `core/train`; overfitting guard is the point, "no edge found" is a valid result |
| 3 | Learning loop — mistake → proposal → backtest + paper validation → adoption, every change journaled | no self-modification of live-money behaviour without validation |
| 4 | Money-gate + the operator's Binance account (keys, sentinel gate on every real order, three-step approval) | funds/secrets boundary: needs operator sign-off on its own design |
| 5 | Ideas borrowed from `day-trader-skill` (risk gate checks, Monte-Carlo "time machine") | land inside 2 and 4; the skill itself targets US stocks with an LLM and a human in the loop, so it is a source of ideas, not a drop-in |
| 6 | Rebuild T01's internals | after 1-4 exist |

## 3. Scope of this slice

**In:** A005 service; `live.json` snapshot; derived events on the bus; T01 manifest/registry/brain wiring; T01 reads price + book from A005; paper exits checked every second; per-trade evidence record published as events.
**Out (explicitly):** any change to T01's real-order path; any new entry rule or veto from A005 signals; Binance keys; idea testing; learning; multi-exchange.

## 4. Architecture

```
Binance WS (kline_1s + depth20@1000ms, 21 symbols, 1 connection)
   -> A005 daemon: in-memory ring buffers (last ~15 min of 1 s bars) + per-second features
        |-- every 1 s --> data/market/live.json   (atomic replace; hot state, overwritten, never grows)
        |-- on state change --> agents/A005.../memory/event_log/*.json   (A015 pattern)
                                   -> bootstrap/relays/a005.py -> data/bus/bus.db -> brain
T01 (bus-unaware) reads live.json each second; writes trades (+ entry context) to its own trades.db
                                   -> bootstrap/relays/t01.py -> bus (t01.decision.*)
```

Rules kept: agents never call each other (T01 reads a declared file surface, not A005's process); A005 is read-only (no order/sign/wallet path, architecture-tested); the bus carries facts about *changes*, never a per-second stream; raw ticks are never persisted.

## 5. Components

**A005** — `agents/A005_Market_Data_Intelligence/`
- `feed.py` — async WS client (`websockets` is installed), reconnect with backoff, 24 h forced-disconnect handled, symbol list = Top-20 by 24 h USDT quote volume (REST `ticker/24hr`, refreshed hourly) + the symbols listed in `data/market/watchlist.json` (T01 writes its active symbol there, atomically, whenever it changes; A005 never opens T01's database).
- `features.py` — pure functions: mid, spread (bps), top-10 depth imbalance (-1..1), taker-buy ratio (kline fields `V`/`v`), returns 1 s/10 s/1 m, realised vol (60 s stdev of 1 s returns), volume-burst z-score, 1 m strength vs BTC.
- `snapshot.py` — builds and atomically writes `live.json`.
- `events.py` — emits `a005.market.volatility_burst` and `a005.market.liquidity_thin` on state *entry* with a cooldown; maturity `implemented`, no confidence claim.
- `cli.py` — `run` (daemon, lock file `data/market/a005.lock`), `doctor`, `snapshot`.
- `agent.yaml` — trust 1 (writes only its own files), `execution_enabled: false`, `reports_deviation_only: true`, `produces` the two event types, memory `reads/writes: [markets]` (keys prefixed `a005.`), detectors at `implemented`.
- `config/events/a005.market.*.v1.yaml` — schemas. Feed liveness goes through `source_health` (relay), not an event.

**Platform:** `bootstrap/relays/a005.py`, `bootstrap/relays/t01.py`; supervisor `bus` job also runs them; `desktop/main.js` `SERVICES` gains `A005` (portless, guarded by the lock file; the new restart-on-exit logic already covers crashes); `config/agents/registry.yaml` adds A005 and sets T01 `kernel_wired: true`; `docs/manual` + `PROJECT_STATE` + `BUILD_LOG` updated.

**T01** — `agents/T01_Smart_Binance_Intelligence/`
- `backend/data/market_source.py` (new): `get_price_and_book(symbol)` reads `live.json`; if `as_of` is older than 5 s, or the symbol is missing, it falls back to the existing REST collector and marks `source: "rest-fallback"` (shown in `/api/status` and on the desk). Never invents a value.
- `bot.py`: the cycle takes price/book from `market_source`. A second task evaluates **paper** exits once per second against the A005 price. **Real-mode exits keep today's ~12 s cycle** — funds boundary, untouched until sub-project 4.
- `database.py`: `trades` gains a nullable `entry_context` JSON column (A005 context at entry: spread, imbalance, vol, source). Migration is `ALTER TABLE ... ADD COLUMN`, idempotent.
- `bot.set_symbol` (and startup) also writes `data/market/watchlist.json` so A005 follows the bot's coin.
- `agent.yaml`: `memory.reads/writes`, `consumes` (A005 events), the snapshot declared as a read surface, `registered` notes updated. Trust level and `execution_enabled` unchanged.
- Entry logic (closed bars, indicators, T03 veto) is **unchanged**.

## 6. Data contracts

`live.json` (schema 1): `{schema, as_of (UTC ISO), feed:{state: live|reconnecting|down, since, symbols_live}, symbols:{"BTC/USDT":{ts_ms, price, bid, ask, spread_bps, book:{bids:[[p,q]x12], asks:[[p,q]x12]}, imbalance_10, taker_buy_ratio_10s, ret_1s, ret_10s, ret_1m, vol_1m, volume_burst_z, rel_strength_vs_btc_1m, spread_bps_median_15m, stale_ms}}}` (`spread_bps_median_15m` is additive: the liquidity-thin detector compares a spread with its own recent median). About 15 KB, overwritten each second.
Events: `a005.market.volatility_burst`, `a005.market.liquidity_thin` (v1; symbol + the measured numbers + observed window as `coverage`). T01: `t01.decision.entry`, `t01.decision.exit` — one per trade row transition (idempotent `event_id` = trade id + kind), carrying the signal factors, the veto result, mode, and the A005 context. Hold/scan cycles produce nothing.

## 7. Error handling

- WS drop → feed state `reconnecting`, snapshot keeps `as_of` truthful; T01 notices staleness itself and falls back.
- A005 not running → same fallback, status says `rest-fallback`; T01 keeps trading exactly as it does today.
- A symbol with no trade in a second → `kline_1s` can skip that second; treated as zero volume, price carried forward with `stale_ms` growing.
- A bad/partial `live.json` read → treated as stale, never partially used.
- Relay problems follow the existing bus rules (poison events parked, never stalling).

## 8. Verification (what "done" means)

Measured on this machine (i3-8130U, 3.9 GB RAM, F: HDD), not assumed:
1. 10-minute run: `live.json` updates ≥ 0.9/s (p95), `as_of` age < 2.5 s (p99); daemon RSS and CPU recorded (targets: < 150 MB, < 25 % of one core — targets, not facts).
2. Kill the WS / the daemon: reconnect works; T01 falls back within 5 s and labels it.
3. Fake snapshot sequence crossing a stop → the paper position closes within ~1 s; real-mode path demonstrably untouched.
4. Golden tests for `features.py`; fake-feed daemon test; atomic-write/stale-read test; relay idempotency; sentinel `contracts` + fleet PASS for A005 and T01; architecture test (A005 has no order path, no T01 import).
5. Bus growth: event count per day measured; must be bounded by the cooldown.
6. Existing suites still green (T01 57, platform 229, others as in `PROJECT_STATE`).
Already verified for this spec: from this machine `btcusdt@kline_1s` and `@depth20@1000ms` each deliver ~1 message/s; kline carries taker-buy volume.

## 9. Risks, assumptions, fragile points

- 21 symbols fit this laptop — assumed until measured. HDD: one small file replace per second (no fsync) — assumed fine, measured in step 1.
- Per-second features have no measured error rate → they may not influence trading yet (maturity gate); they are recorded, not acted on.
- A005 only starts with the Electron app (or by hand); the old `start-026.vbs` will not start it.
- `live.json` is a file hand-off, so Windows file locking on read-during-replace must be handled (retry).
- Binance public endpoints only; if the network blocks them, A005 reports `down` rather than serving anything else.

## 10. Open questions for the operator

1. Brain namespace: A005 shares `markets` with A015 using `a005.`-prefixed keys. OK? (default: yes)
2. While T01 is on `rest-fallback`, keep opening new paper entries as today? (default: yes — identical to current behaviour)
3. The bot's coin reaches A005 through `data/market/watchlist.json` written by T01 (a second small file hand-off, T01 -> A005). OK, or should the coin list live in `config/` and be edited by hand? (default: the file T01 writes)
4. How the snapshot file is declared in the manifest (tool name in the typed registry) — to be settled in the plan after reading `tools/`.
