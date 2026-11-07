# A005 live market feed + T01 wired into 026 — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the A005 live market-data agent (Top-20 USDT pairs + the bot's coins, updated every second) and connect T01 to it through the 026 kernel, without touching T01's real-order path.

**Architecture:** A005 is a bus-unaware daemon: Binance WS -> in-memory ring buffers -> `data/market/live.json` (atomic, overwritten every second) and, on state change only, `memory/event_log/*.json`. Platform relays (`bootstrap/relays/a005.py`, `t01.py`) turn those into validated bus events (A015 pattern); the librarian records them in the brain. T01 reads `live.json` through its own `market_source.py` (fallback to its REST collector, labelled), checks paper exits once a second, and records an `entry_context` per trade.

**Tech Stack:** Python 3.14, `websockets` (installed), stdlib `sqlite3`/`json`/`asyncio`, pytest; Next.js 16 desk (one small badge); Electron launcher (`desktop/main.js`).

**Spec:** `docs/superpowers/specs/2026-11-04-a005-market-feed-and-t01-wiring-design.md` (executors read both).

## Global Constraints

- A005 is **read-only**: `execution_enabled: false`, trust level 1, no order/sign/wallet code, no import of `agents.T01*`/`backend` (architecture-tested).
- Raw ticks are **never persisted**; the bus gets events on state *entry* only; `live.json` is overwritten, never appended.
- Symbols: **Top-20 USDT pairs by 24 h quote volume + `data/market/watchlist.json`**; one WS connection; streams `<pair>@kline_1s` and `<pair>@depth20@1000ms`.
- `live.json` schema 1 exactly as spec §6; stale = `as_of` older than **5 s** (or more than 5 s in the future); a missing/partial/locked file = stale, never an exception.
- T01 fallback is the existing REST collector, labelled `source: "rest-fallback"`; never an invented value.
- **Real-mode path untouched**: the per-second exit loop acts only when `_active_engine()` is the paper engine; a test pins this.
- Event types: `a005.market.volatility_burst`, `a005.market.liquidity_thin`, `t01.decision.entry`, `t01.decision.exit` (all `schema_version: 1`). Untrusted data must not use the keys `action`, `command`, `tool` (envelope rule) — T01 events use `side`/`reason`.
- Detector maturity `implemented`, `confidence: null`; A005 signals may be **recorded, never acted on** in this slice.
- Brain: A005 shares `markets` (keys prefixed `a005.`); T01 decisions go to a new `trading` namespace.
- Commit steps below mean "ready to commit": commit only when the operator asks (standing rule); never push.
- New env knobs must also appear in `agents/T01_Smart_Binance_Intelligence/.env.example` (an existing test enforces it).

## Review Focus

1. `live.json` read by T01 at the instant A005 replaces it (Windows `PermissionError` / half-written file) -> treated stale, no crash. *(Task 2, Task 8)*
2. A symbol that goes silent (halted/illiquid: no `kline_1s` for minutes) while the file stays fresh -> that symbol's `stale_ms` grows and T01 falls back to REST for it. *(Task 2, Task 8)*
3. The bot holds a position on coin X, then the operator switches the active coin -> the watchlist must still contain X (T01 marks every held symbol). *(Task 8)*
4. A005 restarts inside the same 5-minute bucket -> the same event is not published twice (deterministic `event_id`). *(Task 4, Task 7)*
5. T01's relay reads `trades.db` while T01 writes -> read-only connection, `OperationalError` skips the run and retries; no event lost, none doubled. *(Task 11)*

---

### Task 1: A005 package skeleton + feature functions

**Files:**
- Create: `agents/A005_Market_Data_Intelligence/__init__.py`, `core/__init__.py`, `tests/__init__.py`
- Create: `agents/A005_Market_Data_Intelligence/core/features.py`
- Test: `agents/A005_Market_Data_Intelligence/tests/test_features.py`

**Interfaces:**
- Produces (all pure, return `None` rather than guess when data is insufficient):
  - `@dataclass(frozen=True) class Bar1s: ts: int; open: float; high: float; low: float; close: float; volume: float; taker_buy: float` (`ts` = open time ms)
  - `BookLevel = tuple[float, float]`
  - `mid_and_spread_bps(bids: list[BookLevel], asks: list[BookLevel]) -> tuple[float, float] | None`
  - `book_imbalance(bids, asks, depth: int = 10) -> float | None` = (Σbid qty − Σask qty)/(Σ both) over top `depth`; `None` if both empty
  - `taker_buy_ratio(bars: Sequence[Bar1s], seconds: int = 10) -> float | None`
  - `log_return(bars, seconds: int) -> float | None` (`ln(close_last / close_{last-seconds})`)
  - `realized_vol(bars, seconds: int = 60) -> float | None` (stdev of 1 s log returns; `None` if fewer than 10)
  - `volume_burst_z(bars, window: int = 300, recent: int = 5) -> float | None`
  - `relative_strength(symbol_ret: float | None, btc_ret: float | None) -> float | None` (difference)

- [ ] **Step 1: Write failing tests** in `test_features.py` — `test_imbalance_all_bids_is_plus_one` (asks empty, bids non-empty → `1.0`), `test_imbalance_balanced_is_zero`, `test_spread_bps_known_book` (bid 100.0 / ask 100.1 → mid 100.05, spread ≈ 9.995 bps), `test_taker_buy_ratio_half` (10 bars, taker_buy = 0.5·volume → `0.5`), `test_ratio_none_when_no_volume`, `test_log_return_known` (close 100 → 101 over 1 s → `ln(1.01)`), `test_returns_none_when_too_few_bars`, `test_realized_vol_flat_is_zero`, `test_volume_burst_z_spike` (300 bars volume 1 ± small noise, last 5 bars volume 50 → `z > 5`), `test_volume_burst_none_on_constant_history` (std 0 → `None`), `test_relative_strength_none_if_either_missing`.
- [ ] **Step 2:** Run `python -m pytest agents/A005_Market_Data_Intelligence/tests/test_features.py -q` → FAIL (module missing).
- [ ] **Step 3: Implement** `core/features.py` with the signatures above (stdlib `math`/`statistics` only).
- [ ] **Step 4:** Same command → all PASS.
- [ ] **Step 5:** Checkpoint (tests green; commit only if asked).

### Task 2: Market state (ring buffers) + `live.json` snapshot

**Files:**
- Create: `core/state.py`, `core/snapshot.py`
- Test: `tests/test_state.py`, `tests/test_snapshot.py`

**Interfaces:**
- Consumes: `features.*` (Task 1)
- Produces:
  - `class SymbolState: __init__(symbol: str, maxlen: int = 900)`; `on_kline(k: dict, now_ms: int) -> None` (Binance `k` payload: `t,o,h,l,c,v,V`; fills skipped seconds with a flat zero-volume bar carrying the last close; ignores a `t` older than the last bar); `on_depth(bids: list, asks: list, now_ms: int) -> None` (string pairs → floats); attributes `bars: deque[Bar1s]`, `book`, `last_msg_ms: int | None`, `spreads: deque[float]` (one per second, 900 max)
  - `class MarketState: __init__()`; `symbol(name: str) -> SymbolState` (creates); `set_symbols(names: list[str]) -> None` (drops others); `feed_state: str` in `{"live","reconnecting","down"}`; `feed_since: str | None`
  - `build_snapshot(state: MarketState, now_ms: int) -> dict` — schema 1 per spec §6; per symbol `stale_ms = now_ms - last_msg_ms`; `rel_strength_vs_btc_1m` uses `BTC/USDT` if present else `None`; `spread_bps_median_15m` from `spreads`
  - `write_snapshot(snapshot: dict, path: Path = SNAPSHOT_PATH) -> None` — creates the parent dir; temp file in the same dir + `os.replace`, no fsync, retry `PermissionError` 5× at 20 ms
  - `read_snapshot(path: Path = SNAPSHOT_PATH) -> dict | None` — `None` on missing/corrupt/locked
  - `SNAPSHOT_PATH = <repo>/data/market/live.json`

- [ ] **Step 1: Failing tests** — `test_gap_is_filled_with_flat_zero_volume_bars` (klines at t, t+3000 → 3 bars between, last close carried, volume 0), `test_older_kline_ignored`, `test_ring_buffer_caps_at_maxlen`, `test_snapshot_schema_and_stale_ms` (symbol silent 7 s → `stale_ms == 7000`, `feed.state` copied), `test_snapshot_values_none_not_zero_when_insufficient` (2 bars → `vol_1m is None`), `test_write_is_atomic_and_reader_never_sees_partial` (writer thread rewrites 200× while reader loops: every read is a full dict or `None`), `test_read_returns_none_on_corrupt_file`, `test_write_retries_on_permission_error` (monkeypatch `os.replace` to raise twice then succeed).
- [ ] **Step 2:** `python -m pytest agents/A005_Market_Data_Intelligence/tests/test_state.py agents/A005_Market_Data_Intelligence/tests/test_snapshot.py -q` → FAIL.
- [ ] **Step 3: Implement** both modules (`deque` ring buffers; `statistics.median` for the spread median, `None` below 60 samples).
- [ ] **Step 4:** Same command → PASS.
- [ ] **Step 5:** Checkpoint.

### Task 3: Symbol selection + WebSocket feed

**Files:**
- Create: `core/symbols.py`, `core/feed.py`
- Test: `tests/test_symbols.py`, `tests/test_feed.py`

**Interfaces:**
- Consumes: `MarketState`, `SymbolState` (Task 2)
- Produces:
  - `top_by_volume(n: int = 20, quote: str = "USDT", fetch: Callable[[], list[dict]] | None = None) -> list[str]` — `"BTC/USDT"` style, from Binance REST `GET /api/v3/ticker/24hr` (stdlib `urllib`, 15 s timeout); excludes leveraged/stable-vs-stable pairs (base ending `UP`/`DOWN`/`BULL`/`BEAR`, or base in `{USDC, FDUSD, TUSD, USDP, DAI, EUR}`); sorted by `quoteVolume` desc
  - `read_watchlist(path: Path = WATCHLIST_PATH) -> list[str]` (`[]` if missing/corrupt); `WATCHLIST_PATH = <repo>/data/market/watchlist.json` (`{"symbols": [...]}`)
  - `merged(top: list[str], watch: list[str]) -> list[str]` (order-preserving dedupe, top first)
  - `stream_url(symbols: list[str]) -> str` — `wss://stream.binance.com:9443/stream?streams=` + `<pair lower>@kline_1s/<pair lower>@depth20@1000ms` for each symbol
  - `async run_feed(state: MarketState, get_symbols: Callable[[], list[str]], stop: asyncio.Event, *, connect=websockets.connect, clock=time.time) -> None` — one connection; applies messages to `state` (`kline_1s` → `on_kline(m["data"]["k"], now_ms)`, `depth20@1000ms` → `on_depth`); sets `state.feed_state`/`feed_since`; reconnects with backoff `min(15, 2**n)` s; reconnects when `get_symbols()` changes; closes a socket silent for 10 s; ends when `stop` is set

- [ ] **Step 1: Failing tests** — `test_top_by_volume_filters_and_orders` (fake `fetch` with a leveraged `BTCUPUSDT`, `USDCUSDT`, non-USDT pair, three normal pairs → only the normal ones, volume-sorted, `n` respected), `test_merged_dedupes_keeps_order`, `test_read_watchlist_missing_and_corrupt_is_empty`, `test_stream_url_contains_both_streams_per_symbol`, and with a scripted fake `connect` (async context manager yielding canned messages then raising `ConnectionClosed`): `test_feed_applies_kline_and_depth`, `test_feed_reconnects_after_close_and_reports_state` (state goes `live` → `reconnecting` → `live`), `test_feed_reconnects_when_symbol_list_changes`, `test_feed_drops_silent_socket` (fake clock jumps 11 s).
- [ ] **Step 2:** `python -m pytest agents/A005_Market_Data_Intelligence/tests/test_symbols.py agents/A005_Market_Data_Intelligence/tests/test_feed.py -q` → FAIL.
- [ ] **Step 3: Implement** both modules.
- [ ] **Step 4:** Same command → PASS.
- [ ] **Step 5:** Checkpoint.

### Task 4: Derived events (detectors, cooldown, event log)

**Files:**
- Create: `core/events.py`, `config/a005.yaml` (thresholds)
- Test: `tests/test_events.py`

**Interfaces:**
- Consumes: snapshot per-symbol dicts (Task 2)
- Produces:
  - `config/a005.yaml`: `burst_z: 5.0`, `thin_spread_multiple: 3.0`, `thin_min_samples: 300`, `cooldown_s: 300`, `top_n: 20`, `refresh_symbols_min: 60` — header comment: "unmeasured placeholders (maturity: implemented); events carry the numbers, they claim nothing"
  - `class EventDetector: __init__(cooldown_s: int = 300, burst_z: float = 5.0, thin_multiple: float = 3.0, min_samples: int = 300)`; `detect(symbol: str, row: dict, now: datetime) -> list[dict]` — fires `VOLATILITY_BURST` when `volume_burst_z >= burst_z`, `LIQUIDITY_THIN` when `spread_bps >= thin_multiple * spread_bps_median_15m` (only if the median exists); fires on state **entry** only, re-arms when the condition clears, and not again within `cooldown_s` of the last firing for that `(symbol, kind)`; report keys: `event_type, symbol, observed_at, measured` (dict of the numbers), `event_id`
  - `event_id(symbol: str, kind: str, observed_at: datetime) -> str` = `"evt_" + sha1(f"{symbol}|{kind}|{bucket}")[:16]` where `bucket` is `observed_at` floored to 300 s
  - `append_events(reports: list[dict], log_dir: Path = EVENT_LOG_DIR, now: datetime | None = None) -> Path | None` — one atomic JSON file per call, name `<UTC %Y%m%dT%H%M%S%f>-<seq>-a005.json` (same scheme as A015 `core/event_log.py`); `None` for no reports; `EVENT_LOG_DIR = agents/A005_Market_Data_Intelligence/memory/event_log`

- [ ] **Step 1: Failing tests** — `test_burst_fires_on_entry_once`, `test_no_refire_while_condition_holds`, `test_refires_after_clear_and_cooldown`, `test_cooldown_blocks_flapping`, `test_thin_needs_median_and_samples` (no median → nothing), `test_event_id_same_within_bucket_differs_across_buckets` (Review Focus 4), `test_append_events_atomic_file_and_none_when_empty`.
- [ ] **Step 2:** `python -m pytest agents/A005_Market_Data_Intelligence/tests/test_events.py -q` → FAIL.
- [ ] **Step 3: Implement** `core/events.py`; thresholds loaded from `config/a005.yaml` by a `load_config() -> dict` helper in the same module.
- [ ] **Step 4:** PASS. **Step 5:** Checkpoint.

### Task 5: Daemon + CLI (`run`, `doctor`, `snapshot`)

**Files:**
- Create: `core/daemon.py`, `core/lock.py`, `cli.py`
- Test: `tests/test_daemon.py`

**Interfaces:**
- Consumes: Tasks 2-4
- Produces:
  - `core/lock.py: acquire_lock(path: Path = LOCK_PATH) -> IO | None` — exclusive `msvcrt.locking` on `data/market/a005.lock` held for the process lifetime (same technique as `live/supervisor.py:226 acquire_lock`); `None` if already held
  - `core/daemon.py: async run_daemon(stop: asyncio.Event, *, symbols=None, connect=websockets.connect, snapshot_path=SNAPSHOT_PATH, log_dir=EVENT_LOG_DIR, interval_s: float = 1.0, clock=time.time) -> None` — runs `run_feed`; every `interval_s` builds + writes the snapshot, runs `EventDetector` over every symbol and `append_events`; refreshes the symbol list every `refresh_symbols_min` minutes (`merged(top_by_volume(), read_watchlist())`; if the REST call fails keep the previous list and `state.feed_state` stays honest); a failed tick is logged and the loop continues
  - `cli.py: main(argv: list[str] | None = None) -> int` — `run` (acquire lock; exit 0 immediately and print "already running" if held; else `asyncio.run(run_daemon(...))`, Ctrl-C clean), `doctor` (prints config, whether Binance REST answers, whether `live.json` is fresh; exit 0/1), `snapshot` (prints the current `live.json` summary)
  - Run as `python -m agents.A005_Market_Data_Intelligence.cli run`

- [ ] **Step 1: Failing tests** with a scripted fake `connect` and a fake clock: `test_daemon_writes_snapshot_each_tick_and_events_on_burst` (scripted klines producing a volume burst → one event file, `live.json` has the symbol), `test_daemon_survives_a_failing_tick` (monkeypatch `build_snapshot` to raise once → loop continues, next tick writes), `test_symbol_refresh_failure_keeps_previous_list`, `test_second_lock_is_refused` (`acquire_lock` twice → second `None`), `test_cli_run_prints_already_running_and_exits_zero_when_locked`.
- [ ] **Step 2:** `python -m pytest agents/A005_Market_Data_Intelligence/tests/test_daemon.py -q` → FAIL.
- [ ] **Step 3: Implement** the three files.
- [ ] **Step 4:** PASS. **Step 5:** Live smoke (not a unit test): `python -m agents.A005_Market_Data_Intelligence.cli run` for 20 s in a terminal, then `python -m agents.A005_Market_Data_Intelligence.cli snapshot` → prints ≥ 21 symbols with `stale_ms < 3000`; stop it. Checkpoint.

### Task 6: A005 manifest, schemas, registry, sentinel + architecture tests

**Files:**
- Create: `agents/A005_Market_Data_Intelligence/agent.yaml`, `config/events/a005.market.volatility_burst.v1.yaml`, `config/events/a005.market.liquidity_thin.v1.yaml`, `tests/test_architecture_a005.py`
- Modify: `agents/A005_Market_Data_Intelligence/README.md` (status: partial, how to run), `config/agents/registry.yaml` (add `A005`: `dir`, `manifest`, name, domain, `status: partial`, `trust: 1`, `enabled: true`, `kernel_wired: true`, `runtime_verified: false` until Task 13, `execution_agent: false`, origin), `AGENTS.md` §3 table row `A005` → `partial`

**Interfaces:**
- Produces: manifest with `id: A005`, `trust.level: 1`, `invariants: {execution_enabled: false, reports_deviation_only: true}`, `memory: {reads: [global, entities, markets, projects.*], writes: [markets]}`, `tools: [http.get, brain.query]`, `produces:` the two types (v1), `evidence.detectors:` `DET-MKT-BURST-01` and `DET-MKT-THIN-01` (maturity `implemented`, mirror the A015 detector entry shape), charter lines (facts not advice; "cannot be determined" over a guess; read-only public data only). Schemas: `data.required: {symbol: str, measured: dict}`, `optional: {observed_window_s: int}`, `platform: false`.

- [ ] **Step 1: Failing test** `test_architecture_a005.py`: parse every `.py` under the A005 dir with `ast`; assert no import of `agents.T01*`, `backend`, `bootstrap`, `orchestrator`, `ccxt`'s private-key API, and no identifier matching `create_order|place_order|sign|withdraw|apiKey|secret` in A005 source (the "no order path" law).
- [ ] **Step 2:** `python -m pytest agents/A005_Market_Data_Intelligence/tests/test_architecture_a005.py -q` → PASS only after the code is clean (it should already be); then add the manifest/registry/schemas.
- [ ] **Step 3:** Run `python -m security.sentinel scan` → A005 `PASS` on `manifest`, `contracts`, `execution`; fleet verdict not worse than before this task. Run `python -m pytest tests/test_architecture.py security -q` → green.
- [ ] **Step 4:** Checkpoint.

### Task 7: A005 relay + librarian + monitor wiring

**Files:**
- Create: `bootstrap/relays/a005.py`; Test: `bootstrap/tests/test_relay_a005.py`
- Modify: `bootstrap/relay.py` (`main`), `config/bus.json` (add `"a005_stale_s": 600`), `bootstrap/wire.py` (`_BUS_DEFAULTS` gets `a005_stale_s: 600`), `bootstrap/consumers/librarian.py`, `bootstrap/tests/test_librarian.py` (extend)

**Interfaces:**
- Consumes: `bootstrap.relays.a015.RelayResult`; `EventStore.publish_many/validate/record_health/get_state/set_state`
- Produces:
  - `EVENT_TYPES = {"VOLATILITY_BURST": "a005.market.volatility_burst", "LIQUIDITY_THIN": "a005.market.liquidity_thin"}`
  - `to_envelope(report: dict, detector_maturity: dict[str, str]) -> dict` — `source "A005"`, `subject f"market:binance:{symbol}"`, `detector` `{id, maturity, ceiling: None}`, `confidence None`, `coverage {"complete": True, "as_of": observed_at, "lag_s": None, "note": "live 1 s feed"}`, `evidence [{"source": "binance.ws:kline_1s+depth20", "locator": f"symbol:{symbol}", "retrieved_at": observed_at}]`, `untrusted True`, `data {symbol, measured, observed_window_s}`
  - `relay_once(store: EventStore, *, event_log_dir=None, snapshot_path=None, detector_maturity=None) -> RelayResult` — same file-cursor logic as `a015.relay_once` (state key `("a005","last_file")`); first records health `A005:feed` (`ok` = snapshot `feed.state == "live"` and `as_of` < 10 s old; detail says why not)
  - `relay.main` also runs `relay_a005.relay_once(store)` and adds `A005:feed` to the monitored sources with `max_age = cfg["a005_stale_s"]`
  - librarian: `TYPES = ["a015.*", "a005.*", "t01.*"]`; namespace by type — `"trading"` for `t01.*`, `"markets"` otherwise (`def namespace_for(event: dict) -> str`)

- [ ] **Step 1: Failing tests** — `test_envelope_validates_against_schema_and_manifest` (build the store with real manifests via `build_store(tmp)`, `store.validate(to_envelope(report, {}))` passes), `test_relay_publishes_once_and_dedups_on_rerun`, `test_restart_within_bucket_is_duplicate` (Review Focus 4), `test_corrupt_file_rejected_and_skipped`, `test_health_ok_only_when_feed_live_and_fresh` (stale `as_of` → `ok False`), `test_monitor_publishes_stale_when_a005_never_seen`, librarian: `test_namespace_for_routes_t01_to_trading`, `test_librarian_records_a005_event_once`.
- [ ] **Step 2:** `python -m pytest bootstrap/tests/test_relay_a005.py bootstrap/tests/test_librarian.py -q` → FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4:** PASS, plus `python -m pytest bootstrap -q` green (no regression in the A015 relay tests).
- [ ] **Step 5:** Checkpoint.

### Task 8: T01 `market_source` (read snapshot, fallback, watchlist)

**Files:**
- Create: `agents/T01_Smart_Binance_Intelligence/backend/data/market_source.py`
- Modify: `backend/config.py` (+ `.env.example`), `backend/bot.py` (`set_symbol`, startup)
- Test: `tests/test_t01_market_source.py`

**Interfaces:**
- Produces:
  - config: `MARKET_SNAPSHOT_PATH` (default `<repo>/data/market/live.json`), `MARKET_WATCHLIST_PATH` (default `<repo>/data/market/watchlist.json`), `MARKET_STALE_S = 5.0`, `EXIT_CHECK_S = 1.0` — all via `os.getenv`, all in `.env.example`
  - `@dataclass(frozen=True) class MarketView: price: float; bid: float | None; ask: float | None; bids: list; asks: list; source: str; context: dict` (`source` ∈ `"a005"`, `"rest-fallback"`; `context` = `{spread_bps, imbalance_10, vol_1m, ret_10s}` or `{}`)
  - `snapshot_view(symbol: str, now: float | None = None, path: Path | None = None) -> MarketView | None` — own tiny reader (T01 must not import A005): `None` if file missing/corrupt/locked, `as_of` older than `MARKET_STALE_S` or > 5 s in the future, symbol absent, or that symbol's `stale_ms > MARKET_STALE_S * 1000`
  - `get_market(symbol: str, *, now=None, path=None, rest=collector) -> MarketView` — `snapshot_view` or REST ticker + order book (`source "rest-fallback"`); raises if REST also fails (the cycle's existing error handling takes over)
  - `write_watchlist(symbols: Iterable[str], path: Path | None = None) -> None` — atomic `{"symbols": sorted(set)}`
  - `bot.set_symbol` and bot startup call `write_watchlist([active symbol] + open positions' symbols)` (paper and real)

- [ ] **Step 1: Failing tests** — `test_fresh_snapshot_gives_a005_view`, `test_stale_snapshot_falls_back_and_is_labelled`, `test_future_as_of_is_stale`, `test_silent_symbol_falls_back_even_when_file_fresh` (Review Focus 2), `test_corrupt_or_locked_file_falls_back` (monkeypatch `open` to raise `PermissionError`; Review Focus 1), `test_missing_symbol_falls_back`, `test_rest_failure_propagates`, `test_watchlist_includes_held_symbols_after_switch` (Review Focus 3: open paper position on `ETH/USDT`, `set_symbol("BTC/USDT")` → file lists both), `test_watchlist_written_atomically`.
- [ ] **Step 2:** `python -m pytest agents/T01_Smart_Binance_Intelligence/tests/test_t01_market_source.py -q` → FAIL.
- [ ] **Step 3: Implement** (reuse the temp-DB fixture pattern from `tests/test_t01_wiring.py`).
- [ ] **Step 4:** PASS; `python -m pytest agents/T01_Smart_Binance_Intelligence/tests -q` all green (the `.env.example` test included).
- [ ] **Step 5:** Checkpoint.

### Task 9: T01 cycle uses `market_source`; `entry_context` recorded; status shows the source

**Files:**
- Modify: `backend/bot.py` (`_cycle`), `backend/data/database.py` (`SCHEMA` migration list, `insert_trade`), `backend/trading/paper_engine.py` (`open_trade` copies `meta.get("context")` into the trade dict as `entry_context` JSON), `backend/main.py` (`/api/status` adds `"price_source": bot.price_source`)
- Test: `tests/test_t01_market_source.py` (extend) or `tests/test_t01_context.py`

**Interfaces:**
- Consumes: `get_market` (Task 8)
- Produces: `TradingBot.price_source: str | None`; trades column `entry_context TEXT` (nullable JSON); `insert_trade` accepts trades without that key (real engine unchanged); `_cycle` takes price + order book from `get_market(self.symbol)` (candles stay REST), builds `last_ticker = {"symbol","last","bid","ask"}` from the view, passes `meta["context"] = view.context | {"source": view.source}` to `open_trade`; held-symbol marks use `get_market` too (REST fallback per symbol)

- [ ] **Step 1: Failing tests** — `test_migration_adds_entry_context_idempotently` (call `init_db()` twice on an old-schema DB), `test_insert_trade_without_entry_context_still_works` (real-engine style dict), `test_paper_entry_stores_context_json` (open a trade with `meta={"context": {...}}`; row has parseable JSON), `test_status_reports_price_source` (`TestClient`, `bot.price_source = "rest-fallback"` → `/api/status["price_source"]`), `test_cycle_uses_snapshot_price` (monkeypatch `get_market` → fixed view, `collector.fetch_ticker` raising; one `_cycle` completes and `bot.last_price == view.price`).
- [ ] **Step 2:** `python -m pytest agents/T01_Smart_Binance_Intelligence/tests -q -k "entry_context or price_source or snapshot_price or migration"` → FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4:** Full T01 suite PASS (baseline 57 + new).
- [ ] **Step 5:** Checkpoint.

### Task 10: T01 per-second paper exit loop

**Files:**
- Modify: `backend/bot.py`, `backend/main.py` (lifespan starts the task)
- Test: `tests/test_t01_exit_watch.py`

**Interfaces:**
- Produces: `TradingBot._trade_lock: asyncio.Lock` (taken around the engine section of `_cycle`: from the `trader.check_exits` call through the end of the entry/exit `try/except`); `async TradingBot.exit_watch_forever() -> None` and `async TradingBot._exit_tick() -> list[dict]`: every `config.EXIT_CHECK_S`, if `self.running` and `self._active_engine()[1] == "paper"`, take `_trade_lock`, build `mark` for every symbol with an open paper position from `snapshot_view` (symbols without a fresh view are skipped — the 12 s cycle covers them), call `self.paper.check_exits(mark)`, log each close like `_cycle` does, and run the same post-close learning block (factor it into `_after_close(mode, did_close)` shared with `_cycle`); `lifespan` creates this task next to `run_forever` and cancels it on shutdown

- [ ] **Step 1: Failing tests** — `test_exit_tick_closes_position_when_snapshot_crosses_stop` (open paper position, stop 99; snapshot price 98.5 → closed, `exit_reason == "stop_loss"`), `test_exit_tick_ignores_stale_snapshot`, `test_exit_tick_does_nothing_when_stopped`, **`test_exit_tick_never_touches_real_engine`** (real unlocked + enabled via the `real_unlocked` fixture pattern; `RealEngine.check_exits`/`close_trade` monkeypatched to raise; `_exit_tick` returns `[]`, no raise), `test_cycle_and_exit_tick_do_not_double_close` (both run concurrently via `asyncio.gather` on one position → exactly one closed row), `test_learning_runs_after_exit_tick_close`.
- [ ] **Step 2:** `python -m pytest agents/T01_Smart_Binance_Intelligence/tests/test_t01_exit_watch.py -q` → FAIL.
- [ ] **Step 3: Implement** (touch `_cycle` only to take the lock and call `_after_close`; no entry-rule change).
- [ ] **Step 4:** Full T01 suite PASS.
- [ ] **Step 5:** Checkpoint.

### Task 11: T01 relay, manifest, registry (`kernel_wired`)

**Files:**
- Create: `bootstrap/relays/t01.py`, `config/events/t01.decision.entry.v1.yaml`, `config/events/t01.decision.exit.v1.yaml`; Test: `bootstrap/tests/test_relay_t01.py`
- Modify: `bootstrap/relay.py` (run the T01 relay), `agents/T01_Smart_Binance_Intelligence/agent.yaml`, `config/agents/registry.yaml` (`kernel_wired: true`), `AGENTS.md` T01 paragraph, `bootstrap/tests/test_wire_fleet.py` if it asserts the wired set

**Interfaces:**
- Produces:
  - schemas — entry: `required {trade_id: int, symbol: str, mode: str, side: str, price: number}`, `optional {quantity: number, stop_loss: number, take_profit: number, reason: str, factor: str, regime: str, adx: number, context: dict}`; exit: same required + `optional {reason: str, pnl: number, pnl_pct: number, exit_price: number}` (no key named `action`/`command`/`tool`)
  - `to_envelopes(row: dict) -> list[dict]` — an open trade gives `[entry]`, a closed one `[entry, exit]`; `source "T01"`, `subject f"trade:{symbol}"`, `event_id = make_event_id("t01", mode, str(id), kind)`, `detector None`, `confidence None`, `untrusted False`, `coverage {"complete": True, "as_of": observed_at, "lag_s": None, "note": "recorded by T01 at fill time"}`, `evidence [{"source": "T01.trades.db", "locator": f"trade:{id}", "retrieved_at": <now>}]`; `data.context` parsed from `entry_context`
  - `relay_once(store: EventStore, *, db_path: Path | None = None) -> RelayResult` — opens `trades.db` read-only (`file:...?mode=ro`, `timeout=5`); entries by `opened_at > cursor`, exits by `closed_at > cursor` (cursors in `store.set_state("t01", ...)`); `sqlite3.OperationalError` → returns an empty result and leaves cursors (retry next run)
  - manifest: `memory: {reads: [global, entities, markets, trading], writes: [trading]}`, `produces` the two types, `consumes: [{type: "a005.market.*", min_maturity: "implemented"}]`, notes updated (`kernel_wired`, `registered` text); `trust.level`, `execution_enabled`, `requires_approval` **unchanged**

- [ ] **Step 1: Failing tests** — `test_open_trade_gives_one_entry_closed_gives_two`, `test_envelope_validates` (real `build_store`; passes `store.validate`), `test_rerun_is_idempotent`, `test_context_json_included`, `test_old_row_without_entry_context_ok`, `test_db_busy_returns_empty_and_keeps_cursor` (Review Focus 5: monkeypatch `sqlite3.connect` to raise `OperationalError`), `test_missing_db_is_empty_not_error`; sentinel: `python -m security.sentinel scan` → T01 `contracts` PASS, fleet verdict not worse.
- [ ] **Step 2:** `python -m pytest bootstrap/tests/test_relay_t01.py -q` → FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4:** `python -m pytest bootstrap security tests/test_architecture.py -q` green.
- [ ] **Step 5:** Checkpoint.

### Task 12: Launcher, desk badge, docs

**Files:**
- Modify: `desktop/main.js` (add `A005` to `SERVICES`: `["A005", null, "python", ["-m", "agents.A005_Market_Data_Intelligence.cli", "run"], ROOT]`, started in the first `startServices` call after T01; **restart only when the exit code is non-zero** — a clean exit means "already running" or "finished", and without this a duplicate A005/supervisor would respawn forever), `dashboard/frontend/components/DeskView.tsx` (Snap `status.price_source`; the Instrument/Last-price note shows "bot price: A005 live" or "bot price: rest-fallback"), `docs/manual/02-structure.md`, `docs/manual/06-agents.md` (A005 and T01 rows), `PROJECT_STATE.md`, `BUILD_LOG.md`
- Verify: `npm --prefix dashboard/frontend run build` after the TSX change; `SMOKE=1` Electron run

**Interfaces:** consumes `price_source` (Task 9).

- [ ] **Step 1:** Edit `main.js`; `node --check desktop/main.js`.
- [ ] **Step 2:** Edit `DeskView.tsx`; `npx tsc --noEmit -p dashboard/frontend` clean.
- [ ] **Step 3:** Stop the app's services, run the smoke test (as in the 2026-11-04 BUILD_LOG entry): expected exit 0, no port/process left, A005 present in `desktop/desktop.log` start lines. Then re-run a normal launch and kill A005 on purpose → it returns within ~10 s; start a second `cli run` by hand → prints "already running", exits 0, and is **not** respawned.
- [ ] **Step 4:** Update the docs (new files, new roles, kernel-wired status, how to run A005).
- [ ] **Step 5:** Checkpoint.

### Task 13: Measured end-to-end verification (spec §8)

**Files:** `BUILD_LOG.md`, `PROJECT_STATE.md`, `config/agents/registry.yaml` (`runtime_verified: true` for A005 only if every check passes)

- [ ] **Step 1: Run** A005 for 10 minutes with T01 running. Measure from `live.json` sampling (1 Hz script) and the process table: update rate (target ≥ 0.9/s p95), `as_of` age (target < 2.5 s p99), A005 RSS and CPU (targets < 150 MB / < 25 % of one core). Record the numbers — pass or fail — in BUILD_LOG; a miss is reported, not hidden.
- [ ] **Step 2:** Kill the A005 process → within 5 s `GET /api/status` shows `price_source: "rest-fallback"`; restart → back to `"a005"`. Cut the network briefly (or block the host) → `feed.state` shows `reconnecting`, no crash, recovery after.
- [ ] **Step 3:** Open a paper position by hand (or wait for one), force a stop crossing with a scripted snapshot → closed within ~1 s; confirm in the activity log. Confirm `real_enabled` stays false and the real engine was never invoked (log + test).
- [ ] **Step 4:** Run `python -m bootstrap.relay --once` and `python -m bootstrap.consume --once` → A005 health `ok`, events published, brain has `markets`/`trading` records; count events per hour over the run (bounded by the cooldown) and `data/bus/bus.db` growth.
- [ ] **Step 5:** Full suites: `python -m pytest -q agents/A005_Market_Data_Intelligence agents/T01_Smart_Binance_Intelligence/tests bootstrap security tests/test_architecture.py` → all green (baselines in `PROJECT_STATE`: T01 57, platform 229); `python -m security.sentinel scan` verdict recorded.
- [ ] **Step 6:** Write the BUILD_LOG entry: what changed (file tags), what was measured, what is fragile/assumed/untested, open questions (spec §10 answers), where the next session (sub-project 2: idea lab) starts. Checkpoint; commit only if the operator asks.
