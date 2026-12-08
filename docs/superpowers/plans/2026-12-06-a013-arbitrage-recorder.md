# A013 Arbitrage Recorder Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A read-only agent, A013, that watches 6 exchanges, proves which cross-exchange gaps are real coins with open wallets, records each gap with signal and confirm order books, downloads 60 days of candles, and reports what survived.

**Architecture:** One process polls bulk prices every 3 s, screens every ordered exchange pair, verifies the coin and wallets from cached wallet data, fetches order books only for verified candidates, and records one episode per gap in SQLite. It writes `live.json` (tracked lanes with books) for the later trader T05. All exchange I/O sits in one module (`market.py`) so everything else tests against a fake.

**Tech Stack:** Python 3.14, `ccxt` 4.5.76 (installed, sync, thread pool), stdlib `sqlite3`/`json`/`gzip`, `pyyaml`, `pytest`. No new dependencies.

**Spec:** `docs/superpowers/specs/2026-12-06-cross-exchange-arbitrage-design.md` (A013 section). **T05 is a second plan, written after the 24 h review in the spec's build order.**

## Global Constraints

- Paper/read-only: manifest `execution_enabled: false`, `reports_deviation_only: true`, trust level 1. No keys, no order, transfer or withdraw call, no banned primitive from `security/policies/sentinel.yaml`.
- An agent imports nothing from another `agents.*` package; absolute imports `agents.A013_Arbitrage_Detection_Intelligence.*`, as A015 does. Run tests from `F:\026` as `python -m pytest <path> -q`.
- Runtime data lives in repo-root `data/arb/` (`arb.db`, `live.json`, `a013.lock`, `history/`); `data/` is already gitignored.
- Verifiable exchanges: gate, kucoin, bitget, htx, poloniex, xt. Watch-only (`unverified`, no books): binance, okx, bitrue, digifinex. Coins: `*/USDT` spot, 24 h quote volume >= $200k on both sides.
- Numbers (all in `config/arb.yaml`): probe size $50; episode net >= 0.3 % after both taker fees; confirm delay 2 s; re-arm 60 s; poll 3 s; wallet refresh 10 min; lanes top 10 over 24 h with >= 3 episodes; tracked 7 days, cap 30; history 60 days of 1-minute candles for 30 coins.
- Net % and screen % are in percent (0.3 means 0.3 %). Amounts are base units. Times are epoch seconds.
- Work on a new branch `feat/a013-arbitrage` in its own worktree. Commit steps run only after the operator approves executing this plan; tag each commit `(BUILD-NEW)` or `(MINOR-FIX)` as AGENTS.md §9 asks.

## Review Focus

1. A quote with bid or ask 0/None, a crossed quote (bid > ask) or a timestamp older than 30 s is ignored, never screened. *(Task 6)*
2. A coin with no wallet entry (leveraged tokens, delisted coins) is rejected `no_wallet_data` and never gets an order book request. *(Task 7)*
3. A failed wallet refresh keeps the last data for at most 1 h, then the coin becomes unverified. *(Task 7)*
4. An exception inside one cycle does not stop `run`; the loop logs it and continues. *(Task 7)*
5. A restart between signal and confirm still records the confirm, at its real time, and a vanished book records `None`, not a crash. *(Task 7)*

## File Structure

All under `agents/A013_Arbitrage_Detection_Intelligence/` unless noted.

| File | Responsibility |
|---|---|
| `config/arb.yaml`, `core/config.py` | every number and the exchange lists; paths |
| `core/types.py` | `Route`, `Quote`, `Lane`, `EpisodeRow` |
| `core/books.py` | pure order-book math |
| `core/verify.py` | wallet normalisation, same-coin and open-wallet proof |
| `core/store.py` | SQLite: episodes, rejections, coverage, coin hits, lanes |
| `core/episodes.py` | one episode per gap: open, close, re-arm, restart |
| `core/market.py` | the only network module (ccxt) |
| `core/cycle.py`, `core/live.py`, `core/lock.py` | one cycle, atomic `live.json`, single instance |
| `core/history.py`, `core/report.py` | candle download; text report |
| `cli.py` | `doctor`, `run`, `history`, `report` |
| `tests/` | one test file per module, plus `conftest.py`, `test_architecture.py` |

---

### Task 1: Package, config, offline `doctor`

**Files:**
- Create: `__init__.py`, `core/__init__.py`, `tests/__init__.py`, `tests/conftest.py`, `config/arb.yaml`, `core/config.py`, `cli.py`
- Test: `tests/test_config.py`

**Interfaces:**
- Produces: `config.load() -> dict` (cached); constants `config.DATA_DIR, DB_PATH, LIVE_PATH, LOCK_PATH, HISTORY_DIR` (`Path`); `cli.main(argv: list[str] | None = None) -> int`; `cli.doctor(live: bool = False) -> int`.
- `tests/conftest.py` has an autouse fixture that monkeypatches the five path constants into `tmp_path` (as A015's `isolated_runtime` does) so no test touches real `data/arb/`. Code must read them as `config.DB_PATH` at call time, never `from ... import DB_PATH` or as a default argument, or the patch silently misses.

- [ ] **Step 1: Write the failing tests** in `tests/test_config.py`:
  `test_config_matches_spec`: `load()` has `probe_size_usdt == 50`, `min_net_pct == 0.3`, `confirm_delay_s == 2`, `rearm_cooldown_s == 60`, `poll_interval_s == 3`, `min_quote_volume == 200_000`, `lane_top_n == 10`, `lane_window_h == 24`, `lane_min_episodes == 3`, `lane_track_days == 7`, `lane_track_cap == 30`, `history_days == 60`, `history_coins == 30`; `list(load()["exchanges"]) == ["gate","kucoin","bitget","htx","poloniex","xt"]`; `load()["watch_only"] == ["binance","okx","bitrue","digifinex"]`; `load()["exchanges"]["xt"]["bids_asks"] is True`.
  `test_doctor_offline_ok(capsys)`: `cli.doctor() == 0` and output contains `[A013] doctor: OK`.
- [ ] **Step 2: Run** `python -m pytest agents/A013_Arbitrage_Detection_Intelligence/tests/test_config.py -q` — expect FAIL (no module).
- [ ] **Step 3: Implement.** `arb.yaml` holds the numbers above plus `taker_default: 0.002`, `recheck_s: 10`, `max_books_per_cycle: 20`, `lane_book_refresh_s: 15`, `max_lane_books_per_cycle: 10`, `max_quote_age_s: 30`, `wallet_max_age_s: 3600`, `network_aliases: {CKB: [CKB, ckb, ckb2]}` (coin -> network keys that are the same chain). Each exchange entry is `{ccxt_id: <id>}`. `doctor` checks the file loads, lists are non-empty and `DATA_DIR` is writable; prints `[A013] doctor: OK|FAIL`. `main` dispatches subcommands (only `doctor` for now).
- [ ] **Step 4: Run the same command** — expect 2 passed.
- [ ] **Step 5: Commit** `git add agents/A013_Arbitrage_Detection_Intelligence && git commit -m "A013: package, config, doctor (BUILD-NEW)"`

---

### Task 2: Order-book math

**Files:** Create `core/books.py`; Test `tests/test_books.py`

**Interfaces:** Produces (levels are `(price, amount)`, best first):
- `walk_buy(asks, usdt: float) -> tuple[float, float] | None` — `(qty, cost)`; `None` if the book cannot absorb `usdt` or `usdt <= 0`.
- `walk_sell(bids, qty: float) -> float | None` — proceeds; `None` if too thin.
- `pnl_usdt(asks, bids, usdt, buy_fee, sell_fee) -> float | None` — `proceeds*(1-sell_fee) - cost*(1+buy_fee)`.
- `net_pct(asks, bids, usdt, buy_fee, sell_fee) -> float | None` — same as a percent of `cost*(1+buy_fee)`.
- `screen_net_pct(ask_buy, bid_sell, buy_fee, sell_fee) -> float` — `((bid_sell*(1-sell_fee))/(ask_buy*(1+buy_fee)) - 1)*100`.

- [ ] **Step 1: Write failing tests** with `asks=[(100,1),(101,10)]`, `bids=[(102,1),(101,10)]`, fees 0.001: `walk_buy(asks,150) == approx((1.4950495, 150.0), abs=1e-6)`; `walk_sell(bids, 1.4950495) == approx(152.0, abs=1e-6)`; `pnl_usdt(asks,bids,150,.001,.001) == approx(1.698, abs=1e-3)`; `net_pct(...) == approx(1.1309, abs=1e-4)`; `screen_net_pct(100,101,.001,.001) == approx(0.7982, abs=1e-4)`; thin: `walk_buy([(100,0.1)],50) is None`, `walk_sell([(102,1)],2) is None`, `walk_buy(asks,0) is None`, `net_pct` returns `None` when either walk is `None`.
- [ ] **Step 2: Run** `.../tests/test_books.py -q` — FAIL.
- [ ] **Step 3: Implement** the five functions in `core/books.py` (pure, no imports beyond typing).
- [ ] **Step 4: Run** — all pass.
- [ ] **Step 5: Commit** `A013: order-book math (BUILD-NEW)`.

---

### Task 3: Wallet normalisation and route verification

**Files:** Create `core/verify.py`; Test `tests/test_verify.py`

**Interfaces:**
- Produces: `REASONS = ("no_wallet_data","wallet_unknown","wallet_closed","no_common_network","different_contract","unverified_native")`.
- `normalize_wallets(currencies: dict) -> dict[str, dict[str, dict]]` — from ccxt `fetch_currencies()` to `{coin: {network_key: {"deposit": bool|None, "withdraw": bool|None, "contract": str|None, "fee": float|None}}}`. `contract` is the first non-empty of `info["addr"]`, `info["contractAddress"]`, else `None`; `""` becomes `None`.
- `Verdict(NamedTuple): ok: bool; reason: str; network: str | None; coin_fee: float | None`
- `verify_route(coin: str, buy: dict | None, sell: dict | None, aliases: dict[str, list[str]]) -> Verdict` — `buy`/`sell` are one coin's network dicts on the buy-side/sell-side exchange. Rule: a network present on both sides (by key, or by shared alias list) where `buy[n].withdraw is True` and `sell[n].deposit is True`, and contracts equal (case-insensitive only when they start with `0x`); both contracts `None` is accepted only if the coin is in `aliases` and lists both keys. `coin_fee` is `buy[n].fee`.
  Reason precedence when no network passes: `no_wallet_data` (either side `None`/empty) > `wallet_closed` (a status is `False`) > `wallet_unknown` (a status is `None`) > `different_contract` > `unverified_native` > `no_common_network`.

- [ ] **Step 1: Write failing tests**, each a dict literal copied from the real 2026-12-05 data:
  `test_normalize_reads_gate_kucoin_bitget_shapes` (gate `info.addr`, kucoin `info.contractAddress=""` -> `None`, bitget `contractAddress=None` -> `None`);
  `test_same_contract_different_case_ok` (API3, ERC20, `0x0b38210e...` mixed vs lower case -> `ok`, `network=="ERC20"`);
  `test_same_ticker_different_contract_rejected` (AI, two ERC20 addresses -> `reason=="different_contract"`);
  `test_deposit_closed_on_sell_side` (LIT -> `wallet_closed`); `test_withdraw_closed_on_buy_side` (-> `wallet_closed`);
  `test_no_common_network` (CENT: buy `ERC20` with contract, sell `incentiv` without -> `no_common_network`);
  `test_native_in_alias_ok` (CKB, keys `CKB` vs `ckb2`, aliases `{"CKB":["CKB","ckb","ckb2"]}` -> ok); `test_native_not_in_alias_unverified` (same, `aliases={}` -> `unverified_native`);
  `test_missing_wallet_data` (`buy=None` -> `no_wallet_data`); `test_unknown_status` (`deposit=None` -> `wallet_unknown`); `test_coin_fee_returned` (fee 6.8 -> `coin_fee == 6.8`).
- [ ] **Step 2: Run** `.../tests/test_verify.py -q` — FAIL.
- [ ] **Step 3: Implement** both functions per the rule above.
- [ ] **Step 4: Run** — all pass.
- [ ] **Step 5: Commit** `A013: wallet and coin verification (BUILD-NEW)`.

---

### Task 4: Store

**Files:** Create `core/types.py`, `core/store.py`; Test `tests/test_store.py`

**Interfaces:**
- `types.py`: `Route(NamedTuple): coin: str; buy: str; sell: str` with property `lane -> tuple[str, str, str]` = `(coin, min(buy, sell), max(buy, sell))`; `Quote(NamedTuple): bid: float; ask: float; quote_volume: float`; `Lane(NamedTuple): coin: str; a: str; b: str; episodes: int; pnl_usdt: float` (`a < b`); `EpisodeRow(NamedTuple): id: int; route: Route; opened_at: float; signal_pnl_usdt: float; signal_books: dict; confirmed_at: float | None; confirm_pnl_usdt: float | None; confirm_books: dict | None; closed_at: float | None`.
- `Store(path: Path)` — creates tables, `journal_mode=WAL`, `timeout=30`. Methods:
  `open_episode(route, now, signal_books: dict, signal_pnl_usdt: float) -> int`;
  `set_confirm(episode_id, now, confirm_books: dict | None, confirm_pnl_usdt: float | None) -> None`;
  `close_episode(episode_id, now) -> None`; `open_episodes() -> list[EpisodeRow]`;
  `unconfirmed(now, delay_s) -> list[EpisodeRow]` (opened at least `delay_s` ago, no confirm yet);
  `last_closed_at(route) -> float | None`; `episodes_since(since) -> list[EpisodeRow]`;
  `add_rejections(now, counts: dict[str,int])`; `rejection_totals(since) -> dict[str,int]`;
  `add_coverage(now, answered: list[str], failed: list[str], skipped: int)`; `coverage_since(since) -> list[tuple[float, list[str], list[str], int]]`;
  `bump_coin_hits(coins: Iterable[str], now)`; `top_coins(n) -> list[str]`;
  `top_lanes(now, window_h, min_episodes, limit) -> list[Lane]` — lane = `route.lane`; `pnl_usdt` = sum of `confirm_pnl_usdt` (`None` counts 0, losses count), episodes in the window; sorted by `pnl_usdt` descending;
  `touch_lanes(lanes, now)`; `tracked_lanes(now, days, cap) -> list[Lane]` — touched within `days`, most recently touched first, at most `cap`.

- [ ] **Step 1: Write failing tests:** `test_open_episode_survives_reopen`; `test_unconfirmed_respects_delay` (opened 100: `unconfirmed(101,2)==[]`, `unconfirmed(102,2)` has it, after `set_confirm` it is `[]`); `test_rejection_totals_sum_by_reason`; `test_top_lanes_sums_losses_and_needs_min_episodes` (three episodes with confirm pnl `+1.0, -0.4, +0.2` -> lane pnl `0.8`; a lane with 2 episodes is absent; a reversed route lands in the same lane); `test_top_lanes_respects_window`; `test_none_confirm_counts_zero`; `test_tracked_lanes_kept_7_days_and_capped` (touched at day 0: present at day 6.9, absent at 7.1; 40 touched lanes with cap 30 -> 30); `test_top_coins_by_hits`.
- [ ] **Step 2: Run** `.../tests/test_store.py -q` — FAIL.
- [ ] **Step 3: Implement** with plain `sqlite3`, JSON columns for books, one connection per `Store`.
- [ ] **Step 4: Run** — all pass.
- [ ] **Step 5: Commit** `A013: store (BUILD-NEW)`.

---

### Task 5: Episode tracker

**Files:** Create `core/episodes.py`; Test `tests/test_episodes.py`

**Interfaces:** Consumes `Store`, `Route`. Produces `EpisodeTracker(store, rearm_s: float, recheck_s: float, stale_s: float = 600)` — loads open episodes from the store on construction:
- `eligible(now, screen: dict[Route, float], min_net_pct: float) -> list[Route]` — screen >= threshold, no open episode, `now - last_closed_at >= rearm_s`, not checked within `recheck_s`.
- `mark_checked(route, now)`; `opened(route, episode_id)`.
- `sweep(now, screen) -> list[int]` — closes (in the store) episodes whose screen < 0, or unseen for `stale_s`; a screen between 0 and the threshold keeps the episode open; returns closed ids.

- [ ] **Step 1: Write failing tests:** `test_gap_lasting_100_cycles_opens_once` (100 cycles at screen 0.5: after the first open `eligible` is always `[]`; store has one episode); `test_closes_below_fees_then_rearms_after_cooldown` (rearm 60: closed at t=10; at t=30 `[]`; at t=71 `[route]`); `test_between_zero_and_threshold_keeps_open` (screen 0.1 -> `sweep` returns `[]`); `test_restart_does_not_duplicate` (second tracker on a reopened store, gap persisting -> `[]`); `test_mark_checked_blocks_refetch` (recheck 10: `[]` at t=5, `[route]` at t=10); `test_unseen_route_closed_after_stale_s`.
- [ ] **Step 2: Run** `.../tests/test_episodes.py -q` — FAIL.
- [ ] **Step 3: Implement** with dicts keyed by `Route`.
- [ ] **Step 4: Run** — all pass.
- [ ] **Step 5: Commit** `A013: episode tracker (BUILD-NEW)`.

---

### Task 6: Market (the only network module)

**Files:** Create `core/market.py`; Test `tests/test_market.py` (uses a `FakeCcxt` class defined in the test file; no network)

**Interfaces:** Consumes `config.load()`, `Quote`, `normalize_wallets`. Produces `Market(cfg: dict, factory: Callable[[str], Any] | None = None)` (`factory(ccxt_id)` returns a ccxt-like exchange; default builds `getattr(ccxt, id)({"enableRateLimit": True, "timeout": 15000, "options": {"defaultType": "spot"}})`):
- `load() -> list[str]` — `load_markets()` for all configured and watch-only exchanges in a thread pool; returns ids that loaded; the rest are remembered as failed and skipped.
- `prices() -> tuple[dict[str, dict[str, Quote]], list[str]]` — `{exchange: {"CKB/USDT": Quote}}` and the exchanges that failed this call. Only `*/USDT`, volume >= `min_quote_volume`, bid and ask truthy, `bid <= ask`, and ticker `timestamp` (if present) within `max_quote_age_s` of now. An exchange with `bids_asks: true` takes bid/ask from `fetch_bids_asks()` and volume from `fetch_tickers()`.
- `wallets() -> dict[str, dict]` — `{exchange: normalize_wallets(fetch_currencies())}` for the six verifiable exchanges; failures are omitted.
- `book(exchange, symbol, depth=20) -> dict` — `{"bids": [[p,a],...], "asks": [[p,a],...], "at": float}` (extra ccxt level fields dropped).
- `taker(exchange, symbol) -> float` — market `taker`, else `cfg["taker_default"]`.
- `symbols(exchange) -> set[str]`; `ohlcv(exchange, symbol, since_ms: int, limit: int = 1000) -> list[list[float]]`.
- No method on `Market` ever raises for one bad exchange except `book`/`ohlcv`, which let the exception propagate to the caller.

- [ ] **Step 1: Write failing tests:** `test_prices_filters_volume_and_quote_currency`; `test_prices_skip_zero_crossed_and_stale_quotes` (bid 0, bid > ask, timestamp 60 s old -> all dropped; Review Focus 1); `test_xt_uses_bids_asks`; `test_failed_exchange_listed_not_raised` (one fake raises -> id in the failed list, others returned); `test_wallets_normalised_per_exchange`; `test_book_levels_trimmed_to_pairs` (3-field levels -> 2-field); `test_taker_falls_back_to_default`.
- [ ] **Step 2: Run** `.../tests/test_market.py -q` — FAIL.
- [ ] **Step 3: Implement** with `concurrent.futures.ThreadPoolExecutor(len(exchanges))`.
- [ ] **Step 4: Run** — all pass.
- [ ] **Step 5: Live smoke (the one place the network is touched in tests):** add `doctor --live` to `cli.py`: calls `Market(cfg).load()` and prints `[A013] exchanges reachable: <n>/10 -> [...]` plus `[A013] verifiable reachable: <n>/6`; returns 0 when at least 4 of the 6 verifiable exchanges load. Run `python -m agents.A013_Arbitrage_Detection_Intelligence.cli doctor --live` — expect `verifiable reachable: 6/6` (bybit/mexc are not configured, so their absence is not an error).
- [ ] **Step 6: Commit** `A013: market access (BUILD-NEW)`.

---

### Task 7: Cycle, `live.json`, lock, and `run`

**Files:** Create `core/cycle.py`, `core/live.py`, `core/lock.py`; Modify `cli.py` (add `run`); Test `tests/test_cycle.py`, `tests/test_cli_run.py` (a scripted `FakeMarket` with the `Market` interface lives in `tests/fakes.py`)

**Interfaces:**
- `live.write_live(path: Path, doc: dict) -> None` — writes a temp file in the same directory, then `os.replace`.
- `lock.acquire_lock(path: Path | None = None) -> IO | None` (`None` means `config.LOCK_PATH`, read at call time) — same technique as `agents/A005_Market_Data_Intelligence/core/lock.py` (reimplemented; agents never import each other).
- `cycle.Engine` dataclass: `market, store, tracker, cfg, wallets: dict, wallets_at: float, lane_books: dict, n: int`; `cycle.make_engine(market, store, cfg) -> Engine`.
- `cycle.run_cycle(engine, now: float) -> CycleStats` where `CycleStats(NamedTuple): candidates: int; opened: int; confirmed: int; closed: int; skipped: int; failed: list[str]`.
- `cli.run(cycles: int | None = None) -> int` (`main` accepts `run [--cycles N]`) — acquires the lock (prints `[A013] already running` and returns 0 if held), `Market.load()`, loops `run_cycle` every `poll_interval_s`; a cycle exception is printed and the loop continues. `cli._make_market()` is the seam tests monkeypatch.

`run_cycle` order (decisions the tests pin): (1) refresh wallets if `now - wallets_at >= wallet_refresh_min*60`, keeping an exchange's old data up to `wallet_max_age_s`; (2) `prices()`, write coverage; (3) confirm every `store.unconfirmed(now, confirm_delay_s)` episode with fresh books for both sides — fetch failure stores `None`; (4) build `screen` over every ordered pair of exchanges that both quote the coin (taker fees from `market.taker`), `bump_coin_hits` for coins with any screen >= `min_net_pct`; (5) `tracker.sweep`; (6) `tracker.eligible` candidates: a route touching a watch-only exchange counts `unverified`; otherwise `verify_route`, counting its reason; order verified routes tracked-lane routes first, then by screen descending, cap `max_books_per_cycle` (rest counted in `skipped`); (7) fetch signal books concurrently; `net_pct >= min_net_pct` -> `open_episode`, `tracker.opened`; else `tracker.mark_checked` and count `book_below_threshold`; (8) `top_lanes` -> `touch_lanes` -> `tracked_lanes`; refresh books of tracked lanes older than `lane_book_refresh_s`, at most `max_lane_books_per_cycle` per cycle; (9) `add_rejections`, then `write_live` with `{"as_of", "cycle", "exchanges": {id: {"ok": bool}}, "lanes": [{"coin","a","b","episodes","pnl_usdt","books_at","books": {ex: {"bids","asks"}}, "quotes": {ex: [bid, ask]}, "wallets": {ex: {network: {...}}}}]}`.

- [ ] **Step 1: Write failing tests** (`FakeMarket` scripted with prices, wallets, books; fees 0.001):
  `test_gap_for_100_cycles_one_confirmed_episode` (now += 3 each cycle; store has exactly 1 episode, `confirm_pnl_usdt` set);
  `test_restart_mid_gap_one_episode` (new `Engine` on the same store at cycle 50);
  `test_confirm_worse_than_signal_is_booked_as_loss` (second book call returns worse asks -> `confirm_pnl_usdt < 0`);
  `test_unverified_exchange_counted_and_no_book_fetch` (binance gap -> `rejection_totals["unverified"] > 0`, `FakeMarket.book_calls` has no binance);
  `test_different_contract_counted` (AI example -> `different_contract`);
  `test_coin_without_wallet_entry_never_fetches_books` (Review Focus 2 -> `no_wallet_data`, zero book calls for it);
  `test_failed_wallet_refresh_keeps_old_for_1h_then_unverified` (Review Focus 3: wallets fail at t=700 -> still verified; at t=3700 -> `no_wallet_data`);
  `test_confirm_after_restart_records_real_time` (Review Focus 5: confirm done at `opened_at+40` has `confirmed_at == opened_at+40`; vanished books -> `confirm_pnl_usdt is None`);
  `test_exchange_down_recorded_in_coverage`; `test_candidate_cap_counts_skipped` (30 candidates, cap 20 -> `skipped == 10`);
  `test_live_json_lists_tracked_lane_with_books_and_leaves_no_tmp` (after three confirmed episodes on one lane: `lanes[0]["books"]` has both exchanges, `books_at` set, no `*.tmp` beside the file);
  `test_second_lock_refused`;
  `test_run_survives_cycle_exception` (Review Focus 4: first `run_cycle` raises, `run(cycles=3)` returns 0 and ran 3 cycles).
- [ ] **Step 2: Run** `.../tests/test_cycle.py .../tests/test_cli_run.py -q` — FAIL.
- [ ] **Step 3: Implement** `live.py`, `lock.py`, `cycle.py`, `cli.run` per the order above; fetch books with a thread pool; pass `now` explicitly, `time.time()` only in the CLI.
- [ ] **Step 4: Run** the same command — all pass.
- [ ] **Step 5: Commit** `A013: cycle, live.json, run loop (BUILD-NEW)`.

---

### Task 8: Report

**Files:** Create `core/report.py`; Modify `cli.py` (`report --hours 24`); Test `tests/test_report.py`

**Interfaces:** `build_report(store: Store, cfg: dict, now: float, hours: float = 24) -> str`. Lines, exactly:
`A013 report - last {hours:g}h`; `episodes: {n} (confirmed {m})`; `still profitable on confirm book: {k} of {m} ({pct:.0f}%)`; `median open time: {s:.0f}s` (closed episodes only; `n/a` if none); `rejections:` then `  {reason}  {count}` per reason, largest first; `top lanes:` then `  {coin} {a}<->{b}  {n} episodes  {pnl:+.2f} USDT`; `coverage:` then `  {exchange}  answered {pct:.0f}% of cycles`. Empty store prints `no data yet - run the recorder first`.

- [ ] **Step 1: Write failing tests:** seed a store with 5 episodes (4 confirmed, 2 with positive confirm pnl), rejections `{"different_contract": 12, "wallet_closed": 3}`, 10 coverage rows (gate answered in 9): assert the output contains `episodes: 5 (confirmed 4)`, `still profitable on confirm book: 2 of 4 (50%)`, `  different_contract  12` before `  wallet_closed  3`, `gate  answered 90% of cycles`; `test_empty_store_message`.
- [ ] **Step 2: Run** `.../tests/test_report.py -q` — FAIL.
- [ ] **Step 3: Implement** `build_report` and the CLI subcommand.
- [ ] **Step 4: Run** — pass.
- [ ] **Step 5: Commit** `A013: report (BUILD-NEW)`.

---

### Task 9: History

**Files:** Create `core/history.py`; Modify `cli.py` (`history --coins 30 --days 60`); Test `tests/test_history.py`

**Interfaces:** Consumes `Market.ohlcv`, `Market.symbols`, `Market.prices`, `Store.top_coins`.
- `download(market, exchange, symbol, days: int, dest_dir: Path, now_ms: int) -> int` — pages 1-minute candles forward from `now_ms - days*86_400_000`, 1000 per request, no duplicates; if the first page raises, retry once from `now_ms - 9_000*60_000` (gate allows 10,000 points); writes `dest_dir/{exchange}_{COIN}_USDT_1m.csv.gz` with columns `ts,open,high,low,close,volume`; returns rows written (0 on failure, never raises).
- `run_history(market, store, cfg, now_ms, coins: int | None = None, days: int | None = None) -> dict[str, int]` — coins from `store.top_coins(n)`, falling back to the highest-volume coins quoted on two or more verifiable exchanges when the store is empty; downloads from every verifiable exchange that lists the symbol; returns `{filename: rows}`.

- [ ] **Step 1: Write failing tests:** `test_download_pages_without_duplicates` (fake serves 1000 rows per page; `days=1` -> 1440 rows, ts strictly increasing); `test_download_retries_from_recent_when_too_old` (fake raises for old `since`, serves recent -> rows > 0); `test_download_never_raises` (fake always raises -> 0); `test_run_history_falls_back_to_volume_coins`.
- [ ] **Step 2: Run** `.../tests/test_history.py -q` — FAIL.
- [ ] **Step 3: Implement** both functions and the CLI subcommand.
- [ ] **Step 4: Run** — pass.
- [ ] **Step 5: Commit** `A013: history download (BUILD-NEW)`.

---

### Task 10: Registration, auto-start, docs, live proof

**Files:**
- Create: `agent.yaml`, `tests/test_architecture.py`
- Modify: `README.md` (replace the scaffold note with status `partial`, CLI usage, data paths), `config/agents/registry.yaml` (add `A013` after `A015`, same field shape, `status: partial`, `trust: 1`, `kernel_wired: false`, `runtime_verified: false`, `execution_agent: false`), `AGENTS.md` (insert one row above the `T01` row, see below), `docs/manual/06-agents.md` (a row in §2 and `A013` in the Intelligence list in §1), `desktop/main.js`, `BUILD_LOG.md` (append), `PROJECT_STATE.md` (overwrite entry)

- [ ] **Step 1: Write the architecture test** in `tests/test_architecture.py`: `test_no_import_of_other_agents` (no non-test `.py` under A013 contains `from agents.A0`/`T0` other than its own package); `test_no_order_or_key_primitives` (none of `create_order`, `place_order`, `submit_order`, `execute_trade`, `private_key`, `apiKey`, `.withdraw(`, `.transfer(` appears in non-test source). Run `.../tests/test_architecture.py -q` — expect PASS on the code from Tasks 1-9.
- [ ] **Step 2: `agent.yaml`:** copy A015's key set; `id: A013`, `name: "Arbitrage Detection Intelligence"` (must equal the registry and AGENTS.md names), `status: partial`, `trust.level: 1`, `invariants: {execution_enabled: false, reports_deviation_only: true}`, `tools: [http.get, store.read]`, `memory: {reads: [], writes: []}`, `evidence.detectors: [{id: DET-ARB-XEX-01, maturity: implemented, ceiling: 0.60, note: "muted; first measured number is the share of episodes still profitable on the confirm book"}]`, `coverage_required_for_absence: true`, `charter` (facts not advice; unverified is never traded; "cannot be determined" outranks a guess).
- [ ] **Step 3: `AGENTS.md`** — one `Edit` with `old_text` ``| `T01` | Smart Binance Intelligence | substantial |`` (pure ASCII; the file has encoding artefacts elsewhere, so edit nothing else) and `new_text` = the A013 row followed by the same T01 text: ``| `A013` | Arbitrage Detection Intelligence | partial | Cross-exchange spot gaps: verified same-coin, open-wallet routes recorded with signal and confirm order books; 6 exchanges; read-only |``.
- [ ] **Step 4: `desktop/main.js`** — add `["A013", null, "python", ["-m", "agents.A013_Arbitrage_Detection_Intelligence.cli", "run"], ROOT], // refuses a 2nd instance` after the A005 line in `SERVICES`; add `"A013"` to the `startServices([...])` call that starts T01, A005 and the dashboard; add `A013` to the Quit menu label text.
- [ ] **Step 5: Verify everything:**
  `python -m pytest agents/A013_Arbitrage_Detection_Intelligence/tests -q` — all pass;
  `python -m security.sentinel scan --agent A013` — A013 PASS on every check; `python -m security.sentinel scan` — no new FAIL against the fleet;
  `python -m pytest security/sentinel/tests -q` — pass (if a test hard-codes the fleet size, update that number and say so in the commit).
- [ ] **Step 6: Live proof (network, 3 minutes):** `python -m agents.A013_Arbitrage_Detection_Intelligence.cli run --cycles 40`, then `... cli report --hours 1` and `... cli history --coins 3 --days 1`. Expect: `data/arb/live.json` exists with `as_of` within 10 s of now; the report shows a coverage line for each of the 6 exchanges and at least one rejection reason; three history files exist under `data/arb/history/`. Record the real numbers (episodes, rejection counts) in `BUILD_LOG.md`.
- [ ] **Step 7: Docs:** append a `BUILD_LOG.md` section (what was built, the live-proof numbers, a self-critique listing what is fragile, assumed and untested, and open questions for the operator); overwrite the A013 bullet in `PROJECT_STATE.md`. Self-critique must include: taker fees come from ccxt market data; the USDT/coin transfer fees are not measured here; the network alias list has one entry; binance/okx remain unverified.
- [ ] **Step 8: Commit** `A013: register, auto-start, docs (MINOR-FIX)`. Then stop: the recorder must run for at least 24 h before the review described in the spec.
