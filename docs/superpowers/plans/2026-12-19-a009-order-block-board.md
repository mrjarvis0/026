# order-bit-block (A009) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A read-only agent, A009, that ranks the liquid Binance USDT-perpetual universe by clean one-directional strength every minute, marks origin zones and liquidity levels on the board coins from finished 5-minute candles, records every board entry and zone in an immutable shadow ledger with matched controls, and measures — against placebo levels — whether any of it beats random. Product name: **order-bit-block** (agent id stays A009).

**Architecture:** One process polls Binance public REST (`ticker/price` every 60 s, 5 m klines every 5 min, daily klines once a day), computes strength → board → zones → levels with pure functions, writes `data/patterns/board.json` atomically, and appends to a SQLite shadow ledger. All network code sits in `core/market.py`; the zone logic is causal and is **the same code** the offline replay runs, so the study tests what the board shows. Offline evaluation lives in `evaluation/` (pandas/numpy allowed there only).

**Tech Stack:** Python 3.14.7, stdlib (`urllib`, `sqlite3`, `json`, `gzip`, `concurrent.futures`), `pyyaml`, `pytest`; `numpy 2.5.2` / `pandas 3.0.5` in `evaluation/` only. No new dependency.

**Spec:** `docs/superpowers/specs/2026-12-19-a009-crypto-order-block-board-design.md` (read it first; its §5 values are copied below). Research: `docs/research/order-block-com/`.

## Global Constraints

- Read-only: manifest `execution_enabled: false`, `reports_deviation_only: true`, trust level 1, id `A009`, no keys, no order/transfer/signing call, no banned primitive from `security/policies/sentinel.yaml`.
- An agent imports nothing from another `agents.*` package; absolute imports `agents.A009_Technical_Pattern_Intelligence.*`. Other agents are read only through data files (`data/risk/pause_flags.json`).
- Output words: `UP`/`DOWN`, `origin zone`, `level`, `candidate`. Never `bullish`, `bearish`, `buy`, `sell`, `go long`, `go short` in `agents/A009*/` outside `tests/` and `docs`; no modules named `decision/`, `reporting/`, `interfaces/`. Every output carries `evidence: {maturity: "implemented", placebo_edge_pp: null|float, n: null|int}`. Outputs never state identity as fact ("whale", "institution", "smart money"); they say "net taker flow", "ratio", "proxy".
- Numbers (all in `config/a009.yaml`, validated on load): universe top 100 by 24 h quote volume, min `20000000` USD, min listing `60` days, `underlyingType = COIN`; day = UTC day; `warmup_min 15`; `adm_days 50`; `one_sided_ratio 2.0`; `board_size 20`; `picks_per_side 3`; `picks_per_sector 2`; `event_risk_mult 4.0`; `swing_n 3`; `opening_range_min 15`; `atr_len 20`; `sl_buffer_atr 0.1`; `eq_tol_atr 0.1`; `min_level_gap_atr 0.5`; `zone_max_age_h 24`; `breadth_lean 0.6`; `sector_participation 0.6`; `refresh_s 60`; `candle_s 300`; `stale_price_s 120`; `weight_budget_frac 0.5` of 2400/min; `universe_refresh_min 60`.
- Study numbers: barrier `k ∈ {1, 2}`, `R = ATR(20)` at confirmation, horizon `48` bars, fee `0.0005` + slippage `0.0002` per side, min `300` occasions per cell, edge threshold `+2.0` pp, coin groups positive `≥ 0.6`, occasion = 4 h UTC bucket, `n_trials = 6`, Holm correction, split 60/20/20 with embargo `288` bars.
- Origin rule: `origin_rule: base` (scan back from the leg start, inclusive, `origin_lookback: 3`); variant `last_before_break` (scan back from the break candle, 15 bars). Flow view: top 20 by market cap that have a Binance USDT perp; dead-bands ±2 % taker ratio (futures and spot), OI +1 % with price direction, ±5 % top-trader trend, ±10 % top-vs-crowd (account vs account); thin coin = 24 h volume < $100 M.
- Gap-hunt rule (operator, 2026-12-19): at the end of every phase, write a list of questions about the design and the code (what did I assume, what is untested, what would a reviewer find), gather the missing information, fix what is fixable, and record questions, findings and fixes in BUILD_LOG under "Gaps found and fixed".
- Percent fields are in percent (`4.1` = 4.1 %); times are epoch milliseconds unless the name ends `_s`.
- Runtime data lives in repo-root `data/patterns/` (already git-ignored): `board.json`, `a009.db`, `a009.lock`, `eval/`. Raw ticks are never persisted.
- Daemon RAM ≤ 150 MB and Binance weight ≤ 50 % of 2400/min, both **measured** in Task 12.
- Work in a new worktree `F:\026\.claude\worktrees\a009-order-block-board`, branch `feat/a009-order-block-board` (the main checkout holds another session's uncommitted A013 edits — never touch them). Commit steps run only after the operator approves executing this plan; tag each commit `(BUILD-NEW)` or `(MINOR-FIX)` (AGENTS.md §9). Run tests from the worktree root as `python -m pytest agents/A009_Technical_Pattern_Intelligence/tests -q`.

## Review Focus

1. A kline row whose `close_ms` is not in the past (the candle is still forming) is never used for structure, ADM or strength. *(Task 1)*
2. A zone is invisible until the **close** of its break-of-structure candle; the zones found on a prefix of the history equal those found on the full history. *(Task 7, Task 16)*
3. A coin with fewer than 50 completed UTC days, a zero/`None` ADM, or a zero day-open is *unscored* ("cannot be determined"), never ranked and never a division by zero. *(Task 4)*
4. UTC midnight: day open/high/low and ADM reset, the 15-minute warm-up suppresses the board, yesterday's zones age instead of breaking; a hole in a coin's 5 m history freezes its zones. *(Task 4, 7, 10)*
5. A partial network failure (some symbols error, a stale price older than 120 s, weight above budget) yields a board labelled `observed N of M` — never ranked as if complete — and the daemon keeps running. *(Task 2, 10, 12)*

## File Structure

All under `agents/A009_Technical_Pattern_Intelligence/` unless noted.

| File | Responsibility |
|---|---|
| `agent.yaml`, `README.md`, `__init__.py` | manifest (spec §6), human description |
| `config/a009.yaml`, `core/config.py` | every number; validated `Cfg`; paths |
| `core/types.py`, `core/candles.py` | `Candle`, `Coin`, `DayStats`, `Row`; kline parsing, forming-candle drop, hole detection |
| `core/market.py` | the **only** network module (public REST, weight guard, thread pool, injectable fetch) |
| `core/universe.py` | universe filters, sector, A015 flag reader |
| `core/strength.py` | UTC day, ADM, one-sided strength, percentile |
| `core/board.py` | boards, picks, event risk, market picture, alignment |
| `core/structure.py` | ATR, swings, break of structure, opening range |
| `core/zones.py` | origin zone detection (causal) and lifecycle |
| `core/levels.py` | liquidity levels, R:R, VWAP, break-even win rate |
| `core/ledger.py` | SQLite shadow ledger, controls, resolution |
| `core/cycle.py`, `core/live.py`, `core/lock.py` | one cycle, atomic `board.json`, single instance |
| `core/report.py` | text formatting for the CLI |
| `cli.py` | `doctor`, `board`, `popup`, `proof`, `run` |
| `evaluation/{data,replay,placebo,stats,run}.py`, `evaluation/PREREG.md` | offline study |
| `tests/` | one file per module, `fakes.py`, `fixtures/`, `test_architecture_a009.py`, `test_manifest_a009.py` |

---

### Task 0: Worktree, manifest, registry, architecture guard

**Files:**
- Create: `agents/A009_Technical_Pattern_Intelligence/{agent.yaml,__init__.py,config/a009.yaml,core/__init__.py,tests/__init__.py,tests/test_manifest_a009.py,tests/test_architecture_a009.py}`
- Modify: `agents/A009_Technical_Pattern_Intelligence/README.md`, `config/agents/registry.yaml`, `AGENTS.md` (fleet row), `docs/manual/06-agents.md` (row)

**Interfaces:**
- Produces: manifest with detectors `DET-PAT-STRENGTH-01`, `DET-PAT-ZONE-01`, `DET-PAT-LEVEL-01`, all `maturity: implemented`; registry entry `A009` (`status: partial`, `trust: 1`, `enabled: true`, `kernel_wired: false`, `runtime_verified: false`, `execution_agent: false`).

- [ ] **Step 1:** `git worktree add .claude/worktrees/a009-order-block-board -b feat/a009-order-block-board` from `main`; work only there.
- [ ] **Step 2: Write failing tests.** `test_manifest_a009.py`: `test_manifest_is_read_only` (`execution_enabled is False`, `reports_deviation_only is True`, `trust.level == 1`), `test_detectors_are_muted` (every detector `maturity == "implemented"`), `test_registered` (registry has `A009` with `kernel_wired is False`). `test_architecture_a009.py`: `test_no_other_agent_imports` (no line in the package matches `from agents\.(?!A009)` / `import agents\.(?!A009)`), `test_no_banned_primitives` (none of the `execution.banned_primitives` words in non-test `.py`), `test_no_advice_words` (regex `bullish|bearish|\bbuy\b|\bsell\b|go long|go short` absent from non-test `.py`/`.yaml`), `test_live_path_stdlib_only` (modules outside `evaluation/` do not import `numpy`, `pandas`). Model on `agents/A013_*/tests/test_architecture.py` and `A005/tests/test_manifest_a005.py`.
- [ ] **Step 3:** Run `python -m pytest agents/A009_Technical_Pattern_Intelligence/tests -q` — expect FAIL (no manifest).
- [ ] **Step 4:** Write `agent.yaml` per spec §6 (copy A005's manifest shape; `tools: [http.get]`; `memory.writes: []`; charter: facts not advice, "cannot be determined" outranks a guess, read-only public data, raw ticks never persisted), `config/a009.yaml` with the Global Constraints numbers, registry entry modelled on A013's, one fleet row in `AGENTS.md` and `docs/manual/06-agents.md`; rewrite `README.md` (what it is, run commands, evidence status "nothing measured").
- [ ] **Step 5:** Tests pass; `python -m security.sentinel` (use the repo's documented sentinel command from `docs/manual/04-security.md`) shows A009 PASS and no new fleet FAIL. Commit `(BUILD-NEW) A009: manifest, registry, architecture guard`.

### Task 1: Types and candle parsing

**Files:** Create `core/types.py`, `core/candles.py`, `tests/test_candles.py`

**Interfaces:**
- Produces: `Candle(open_ms:int, open:float, high:float, low:float, close:float, volume:float, close_ms:int, quote_volume:float, taker_buy_quote:float)` NamedTuple; `Coin(symbol:str, sector:str, onboard_ms:int)`; `DayStats(open:float, high:float, low:float, last:float)` frozen dataclass; `parse_klines(rows:list[list], now_ms:int) -> list[Candle]`; `holes(candles:list[Candle], step_ms:int=300_000) -> list[int]` (open_ms values missing between first and last).

- [ ] **Step 1: Failing tests.** `test_forming_candle_dropped` (rows `[open_ms=0,…,close_ms=299999]` and `[300000,…,599999]` with `now_ms=450000` → 1 candle); `test_closed_exactly_at_now_is_dropped` (`close_ms == now_ms` → dropped); `test_values_are_floats` (strings from Binance become floats); `test_out_of_order_raises` (`ValueError`); `test_holes_finds_missing_bar` (open_ms 0, 300000, 900000 → `[600000]`); `test_holes_empty_when_contiguous`. Also `test_taker_fields_parsed` (row indexes 7 and 10 → `quote_volume`, `taker_buy_quote` as floats).
- [ ] **Step 2:** Run `pytest tests/test_candles.py -v` — FAIL (module missing).
- [ ] **Step 3:** Implement as signed. Binance row layout: `[open_time, o, h, l, c, v, close_time, …]`.
- [ ] **Step 4:** PASS. Commit `(BUILD-NEW) A009: candle types and parsing`.

### Task 2: Market client (the only network module)

**Files:** Create `core/market.py`, `tests/fakes.py`, `tests/test_market.py`

**Interfaces:**
- Produces: `class Market(fetch=None, clock=time.time, workers=8, budget_frac=0.5)` with `exchange_info() -> dict`, `tickers_24h() -> list[dict]`, `prices() -> dict[str,float]`, `klines(symbol:str, interval:str, limit:int, start_ms:int|None=None) -> list[list]`, `klines_many(symbols:list[str], interval:str, limit:int) -> dict[str, list[list] | None]` (`None` = failed), `open_interest_hist(symbol:str, period:str="5m", limit:int=13) -> list[dict]`, `weight_used() -> int|None`, `budget_ok() -> bool`. `fetch(path:str, params:dict) -> tuple[object, dict]` returns (decoded JSON, response headers); default uses `urllib` against `https://fapi.binance.com` with a 30 s timeout and `User-Agent: Mozilla/5.0`. `tests/fakes.py::FakeFetch` serves canned JSON per path and records calls/headers.

- [ ] **Step 1: Failing tests.** `test_weight_header_tracked` (header `x-mbx-used-weight-1m: 1500` → `weight_used()==1500`, `budget_ok()` is False at `budget_frac=0.5`); `test_budget_ok_when_unknown` (no header yet → True); `test_klines_many_marks_failures_none` (one symbol raises → value `None`, others present); `test_klines_many_skips_when_over_budget` (returns `{}` for not-yet-fetched symbols and sets `skipped=True` attribute readable via `last_skipped`); `test_prices_parses_symbol_to_float` (`[{"symbol":"BTCUSDT","price":"1.5"}]` → `{"BTCUSDT":1.5}`); `test_retry_once_on_network_error` (first call raises `OSError`, second succeeds → one retry, result returned; second failure raises).
- [ ] **Step 2:** Run — FAIL.
- [ ] **Step 3:** Implement with `ThreadPoolExecutor`; endpoints `/fapi/v1/exchangeInfo`, `/fapi/v1/ticker/24hr`, `/fapi/v1/ticker/price`, `/fapi/v1/klines`, `/futures/data/openInterestHist`. Budget check before each submitted call. No other module may open a socket (architecture test: grep `urllib|socket|requests|websockets` only in `market.py`/`evaluation/data.py`).
- [ ] **Step 4:** PASS. Commit `(BUILD-NEW) A009: public market client with weight guard`.

### Task 3: Universe

**Files:** Create `core/universe.py`, `tests/test_universe.py`, `tests/fixtures/exchange_info_small.json`, `tests/fixtures/tickers_small.json`

**Interfaces:**
- Consumes: `Coin`, `Cfg` (Task 0/Task 4 config).
- Produces: `sector_of(sub_types:list[str]) -> str`; `read_flags(path:Path) -> set[str]` (base assets under an unexpired flag; keys look like `market:binance:GLMR/USDT` — match on the base asset before `/`); `build_universe(info:dict, tickers:list[dict], flagged_bases:set[str], now_ms:int, cfg) -> list[Coin]` sorted by quote volume desc, truncated to `top_n`.

- [ ] **Step 1: Failing tests.** `test_sector_skips_generic_tags` (`["Meme","Crypto","Alpha"]→"Meme"`; `["Crypto"]→"Other"`; `["Alpha","Crypto"]→"Other"`); `test_filters` on the small fixtures: non-PERPETUAL, non-TRADING, quote≠USDT, `underlyingType≠COIN`, onboard < 60 days, volume < 20 M, pegged (24 h range/last < 0.005), and a flagged base are each excluded, one clean coin is kept; `test_sorted_and_truncated` (`top_n=2` keeps the two highest volumes); `test_read_flags_ignores_expired` (`expires_at` in the past → not flagged; `null` → flagged); `test_missing_flags_file_is_empty_set`.
- [ ] **Step 2–4:** FAIL → implement → PASS. Commit `(BUILD-NEW) A009: universe filters and sectors`.

### Task 4: Config and strength

**Files:** Create `core/config.py`, `core/strength.py`, `tests/test_config.py`, `tests/test_strength.py`

**Interfaces:**
- Produces: `Cfg` frozen dataclass (one field per key in `config/a009.yaml`); `load_config(path:Path|None=None) -> Cfg` raising `ValueError` naming the key for out-of-range values; `utc_day_open_ms(now_ms:int) -> int`; `adm(days:list[Candle], n:int=50) -> float|None` (mean of `(high-low)/open` over the last `n` **completed** days, `None` if fewer than `n` or any `open <= 0`); `day_stats(today:list[Candle], last:float) -> DayStats|None` (`open` = first candle's open; `high`/`low` include `last`; `None` if no candles or `open <= 0`); `strength(stats:DayStats, adm_:float|None, ratio:float=2.0) -> float` (signed); `percentiles(scores:dict[str,float]) -> dict[str,float]`, `pct = 100*(below + 0.5*equal)/N` with `equal` counting the coin itself.

- [ ] **Step 1: Failing tests (exact numbers).**
  - `test_up_strength`: `DayStats(100,103,99.5,102.5)`, `adm=0.04` → `strength == pytest.approx(0.625)`.
  - `test_choppy_is_zero`: `DayStats(100,103,97,101)`, `adm=0.04` → `0.0`.
  - `test_down_strength`: `DayStats(100,100.4,96,96.5)`, `adm=0.05` → `-0.7` (approx).
  - `test_none_adm_is_zero_and_flagged`: `strength(stats, None) == 0.0`; `test_zero_adm_does_not_divide`: `adm_=0.0 → 0.0`.
  - `test_percentiles`: `{a:3,b:2,c:2,d:1}` → `a 87.5`, `b 50.0`, `c 50.0`, `d 12.5`; a 250-coin universe's top coin → `99.8`.
  - `test_adm_needs_50_days`: 49 daily candles → `None`; 50 → mean of ranges; the **current (incomplete) day is excluded**.
  - `test_utc_day_open`: `1797693370840 → 1797638400000` (that instant's UTC midnight; compute the literal in the test from `datetime`).
  - `test_midnight_rollover`: `day_stats` for candles that straddle 00:00 UTC raises `ValueError` (callers must pass only today's candles) — the guard that keeps yesterday's high out of today.
  - `test_config_rejects`: `one_sided_ratio: 0.5`, `weight_budget_frac: 1.5`, `swing_n: 0` each raise `ValueError` naming the key; `test_default_config_loads`.
- [ ] **Step 2–4:** FAIL → implement → PASS. Commit `(BUILD-NEW) A009: config and one-sided strength`.

### Task 5: Board, picks, market picture, alignment

**Files:** Create `core/board.py`, `tests/test_board.py`

**Interfaces:**
- Consumes: `Coin`, `strength`, `percentiles`, `Cfg`.
- Produces: `Row` frozen dataclass `(symbol, sector, side:"UP"|"DOWN"|None, strength:float, move_pct:float, adm_pct:float|None, percentile:float|None, rank:int|None, rank_change:int|None, event_risk:bool, reason:str|None)`; `Picture` `(up:int, down:int, leading:str|None, lagging:str|None, sectors:dict[str,dict], btc:dict|None, observed:int, universe:int)`; `Board` `(up:list[Row], down:list[Row], picks_up:list[str], picks_down:list[str], picture:Picture)`; `build_board(rows:list[Row], prev_ranks:dict[str,int], cfg) -> Board`; `alignment(row:Row, picture:Picture, vwap_side:int|None, cfg) -> dict` returning `{"stock":bool,"sector":bool,"breadth":bool,"vwap":bool|None,"count":int,"label":"aligned"|"mostly"|"weak"}`.

- [ ] **Step 1: Failing tests.**
  - `test_top20_per_side_by_abs_strength` (30 UP coins → 20 on the board, descending); `test_zero_strength_never_on_board`.
  - `test_picks_max_two_per_sector` (top 3 UP all `AI` → picks are the first two `AI` plus the next-best other-sector coin); `test_event_risk_excluded_from_picks_and_marked` (`|move| ≥ 4×adm` → `event_risk True`, not in picks, still on the board).
  - `test_rank_change_vs_previous` (`prev_ranks` 5 → now 2 → `rank_change == 3`).
  - `test_picture_counts_and_sectors` (counts UP/DOWN; leading sector = highest mean `move_pct`; `participation` = share of its coins with the same sign as the mean).
  - `test_alignment_counts` (stock in board ∧ sector mean same sign with participation ≥ 0.6 ∧ UP ≥ 0.6×(UP+DOWN) ∧ `vwap_side` matches → `count 4`, `"aligned"`; 3 → `"mostly"`; ≤ 2 → `"weak"`; `vwap_side None` → that point `None`, not counted).
  - `test_partial_observation_is_labelled` (`observed < universe` → `picture.observed/universe` carried through).
- [ ] **Step 2–4:** FAIL → implement → PASS. Commit `(BUILD-NEW) A009: board, picks, picture, alignment`.

### Task 6: Structure — ATR, swings, break of structure

**Files:** Create `core/structure.py`, `tests/test_structure.py`

**Interfaces:**
- Consumes: `Candle`.
- Produces: `atr(candles:list[Candle], length:int=20) -> float|None`; `Swing(kind:"H"|"L", idx:int, price:float, confirmed_idx:int)`; `swings(candles, n:int) -> list[Swing]` (a swing exists only from `idx+n`); `opening_range(candles, day_open_ms:int, minutes:int=15) -> tuple[float,float]|None` (high, low of candles opened in the first `minutes`; `None` until all are closed); `Bos(idx:int, side:"UP"|"DOWN", kind:"swing"|"opening_range", ref_price:float, leg_start_idx:int, trend_break:"BOS"|"CHOCH")`; `bos_events(candles, swing_list, or_range) -> list[Bos]` — a candle **closing** beyond the most recent *unbroken, already-confirmed* swing high (UP) or low (DOWN), or beyond the opening-range extreme; `leg_start_idx` = index of the swing low (UP) / swing high (DOWN) that began the leg. `trend_break` = "CHOCH" when the break is against the running trend (the previous break went the other way), else "BOS".

- [ ] **Step 1: Failing tests (hand-built candles).**
  - `test_swing_high_confirmed_after_n_bars`: highs `[1,2,5,2,1]`, `n=2` → swing H at idx 2, `confirmed_idx == 4`; with only 4 candles → none.
  - `test_equal_high_is_not_a_swing` (strictly greater required).
  - `test_close_beyond_swing_is_bos`: after the swing at 5, a candle closes 5.1 → `Bos(side="UP", kind="swing")` at that idx.
  - `test_wick_only_is_not_bos`: high 5.2, close 4.9 → no BOS.
  - `test_swing_counts_once`: after the break, the same swing cannot break again.
  - `test_unconfirmed_swing_cannot_break`: candle closes beyond a swing before `confirmed_idx` → no BOS from it.
  - `test_opening_range_break`: candles after the first 15 min closing above the range high → `kind="opening_range"`; `opening_range` is `None` with only 2 of 3 five-minute candles.
  - `test_atr_none_when_short`; `test_atr_value` (known TR series).
  - `test_choch_vs_bos` (an UP break after a DOWN break → `trend_break == "CHOCH"`; a second UP break in a row → `"BOS"`).
- [ ] **Step 2–4:** FAIL → implement → PASS. Commit `(BUILD-NEW) A009: swings and break of structure`.

### Task 7: Zones — detection and lifecycle (causal)

**Files:** Create `core/zones.py`, `tests/test_zones.py`

**Interfaces:**
- Consumes: `Candle`, `atr`, `swings`, `bos_events`, `opening_range`, `Cfg`.
- Produces: `Zone` frozen dataclass `(side, origin_idx, low, high, z, s1, formed_idx, formed_close_ms, displacement:"fvg"|"range", state:"formed"|"retest_1"|"retest_n"|"broken"|"expired", retests:int, broken_idx:int|None)`; `find_zones(candles:list[Candle], cfg, day_open_ms:int|None=None) -> list[Zone]` — all zones formed in `candles`, each with its lifecycle state **as of the last candle**; deterministic and causal (a zone's fields other than `state/retests/broken_idx` depend only on candles up to `formed_idx`).
- Rules (spec §5.6): origin per `cfg.origin_rule`: `base` = last opposite-colour candle scanning back from `leg_start_idx` inclusive, at most `origin_lookback` bars; `last_before_break` = first opposite-colour candle scanning back from `bos.idx − 1`, at most 15 bars; zone = its high–low; `z` = high (UP) / low (DOWN); `s1` = far edge ∓ `sl_buffer_atr × ATR` (UP: `low − buf`; DOWN: `high + buf`); displacement valid only if a 3-candle gap exists inside the leg **or** `close(bos) − far_extreme(origin) ≥ ATR(20)`; no origin candle or no displacement → no zone; lifecycle: wick into `[low,high]` → `retest_1` (then `retest_n`), finished close beyond the far edge → `broken`, age > `zone_max_age_h` → `expired`; zones are not created or advanced across a hole (`holes()` non-empty after `formed_idx` → state frozen).

- [ ] **Step 1: Failing tests (fixture `tests/fixtures/leg_up.json`: 12 hand-made candles — falling, a last red candle O, a three-candle up-leg leaving a gap, a close above the prior swing high).**
  - `test_origin_is_last_red_candle_before_leg`; `test_up_zone_edges` (`z == high(O)`, `s1 == low(O) − 0.1×ATR`); `test_down_zone_mirrored` (same fixture inverted).
  - `test_zone_invisible_before_bos_close`: `find_zones(candles[:bos_idx])` is empty; `find_zones(candles[:bos_idx+1])` has the zone with `formed_idx == bos_idx`.
  - `test_prefix_consistency` (**the lookahead guard**): for every `k`, each zone from `find_zones(candles[:k])` equals the same zone from the full result on `(side, origin_idx, low, high, z, s1, formed_idx)`.
  - `test_no_displacement_no_zone` (leg without gap and with `close − far < ATR`).
  - `test_wick_through_far_edge_is_retest_not_break`; `test_close_beyond_far_edge_is_broken` (`broken_idx` set).
  - `test_expired_after_24h` (289+ five-minute candles after formation → `expired`); `test_hole_freezes_state` (missing candle after formation, later close beyond far edge → still not `broken`).
  - `test_event_after_midnight_uses_new_opening_range` (day_open_ms moved → different BOS reference).
  - `test_origin_rules_differ` (fixture with a pullback candle in the middle of the leg: `base` picks the candle at the swing low, `last_before_break` picks the pullback candle; both zones follow the same lifecycle rules).
- [ ] **Step 2–4:** FAIL → implement → PASS. Commit `(BUILD-NEW) A009: origin zones and lifecycle`.

### Task 8: Levels, R:R, VWAP

**Files:** Create `core/levels.py`, `tests/test_levels.py`

**Interfaces:**
- Consumes: `Zone`, `Candle`, `atr`, `swings`.
- Produces: `Levels(r1:float|None, r2:float|None, ladder:list[float], pools:list[float], rr:float|None, rr_now:float|None)`; `liquidity_levels(candles, zone, price:float, cfg, prev_day:tuple[float,float]|None=None) -> Levels`; `rr(z:float, s1:float, target:float) -> float|None` = `(target − z)/(z − s1)` (mirrored for DOWN by sign; `None` if risk ≤ 0); `breakeven_win_rate(risk:float, room:float) -> float` = `risk/(risk+room)`; `vwap(today:list[Candle]) -> float|None` (typical price × volume; `None` if zero volume).
- Rules (spec §5.7): candidates beyond `z` in the zone's direction: swings never closed beyond, equal highs/lows (two swings within `eq_tol_atr×ATR` → also listed in `pools`), UTC-day high/low, previous-day high/low, open 3-candle gaps; `r1`,`r2` = nearest two at least `min_level_gap_atr×ATR` apart; `ladder` = up to three more levels the other way; `rr_now` uses current `price` instead of `z`.

- [ ] **Step 1: Failing tests.**
  - `test_rr_blog_example`: `rr(842.10, 839.70, 848.60) == pytest.approx(2.708, abs=1e-3)`; `rr_now` at price `846.00` with `s1=839.70`, `r2=848.60` → `0.413` (room 2.60 / risk 6.30).
  - `test_breakeven`: `breakeven_win_rate(6.30, 2.60) == approx(0.708, abs=1e-3)`; `breakeven_win_rate(2.40, 6.50) == approx(0.270, abs=1e-3)`.
  - `test_unswept_swing_high_is_r1`; `test_swept_swing_is_not_a_level` (a later close above it removes it); `test_equal_highs_listed_as_pool` (two swing highs within tolerance → one level in `pools`).
  - `test_levels_min_gap` (two candidates 0.2×ATR apart → only one used); `test_down_zone_mirrors`; `test_no_candidates_gives_none_not_invented` (`r1 is None`, `rr is None`).
  - `test_vwap_known_value`; `test_vwap_zero_volume_is_none`.
- [ ] **Step 2–4:** FAIL → implement → PASS. Commit `(BUILD-NEW) A009: liquidity levels, R:R, VWAP`.

### Task 9: Shadow ledger

**Files:** Create `core/ledger.py`, `tests/test_ledger.py`

**Interfaces:**
- Produces: `Ledger(path:Path)` with `record_entry(known_at_ms:int, symbol:str, side:str, rank:int, strength:float, controls:list[str], features:dict) -> int`, `record_zone(known_at_ms:int, symbol:str, zone:Zone, controls:list[str], features:dict) -> int`, `pending(now_ms:int, horizon_ms:int) -> list[sqlite3.Row]`, `resolve(row_id:int, outcome:dict) -> None`, `coverage(now_ms:int, observed:int, universe:int) -> None`, `counts() -> dict`; `pick_controls(universe:list[Row], board_symbols:set[str], target_adm:float, k:int, seed:int) -> list[str]` (k non-board coins with the nearest `adm_pct`, tie-break by a seeded hash).
- Tables: `entries`, `zones`, `controls`, `outcomes`, `coverage`. Rows are append-only: no `UPDATE`/`DELETE` on `entries`/`zones` (architecture test greps for them); `resolve` inserts into `outcomes`.

- [ ] **Step 1: Failing tests.** `test_entry_is_immutable` (second `record_entry` with the same key creates a new row, never overwrites); `test_controls_from_same_minute_not_on_board` (`k=3`, none in `board_symbols`, nearest by ADM); `test_controls_deterministic_with_seed`; `test_pending_waits_for_horizon` (row 59 min old, horizon 1 h → not pending; 61 min → pending); `test_resolve_writes_outcome_once` (second resolve for the same row/horizon raises or is ignored — pick "ignored, returns False"); `test_coverage_row_written_even_when_empty` (a cycle that observed 0 coins still leaves a coverage row — absence is provable); `test_losers_are_recorded` (entry whose later outcome is negative is still present and counted).
- [ ] **Step 2–4:** FAIL → implement (stdlib `sqlite3`, WAL, `PRAGMA user_version`) → PASS. Commit `(BUILD-NEW) A009: append-only shadow ledger`.

### Task 10: Cycle, live file, lock

**Files:** Create `core/cycle.py`, `core/live.py`, `core/lock.py`, `tests/test_cycle.py`, `tests/test_live.py`, `tests/fixtures/cycle_universe.json`

**Interfaces:**
- Consumes: Tasks 1–9.
- Produces: `State` (in-memory: `coins`, `daily:dict[str,list[Candle]]`, `m5:dict[str,list[Candle]]`, `prev_ranks`, `universe_at_ms`, `daily_at_ms`); `run_cycle(market:Market, ledger:Ledger, cfg, state:State, now_ms:int) -> dict` (the `board.json` object: `as_of`, `observed`, `universe`, `warmup:bool`, `up`, `down`, `picks_up`, `picks_down`, `picture`, `popups:{symbol:{…zone, levels, alignment, context, evidence}}`, `evidence`); `write_board(path:Path, obj:dict) -> None` (temp file + `os.replace`); `Lock(path)` single-instance OS lock (copy the pattern of A005's `core/lock.py`, do not import it).
- Cycle order: refresh universe if older than `universe_refresh_min`; refresh daily candles if the UTC day changed; refresh 5 m candles every `candle_s` (backfill 288 on first sight, then `limit=3`); `prices()`; `day_stats` per coin; `strength`; `build_board`; zones/levels for board coins that are not event-risk; one ledger entry per **new** board entry and per **new** zone (dedup by `(symbol, formed_idx)`), each with 3 controls; resolve pending.

- [ ] **Step 1: Failing tests (all with `FakeFetch`).**
  - `test_warmup_suppresses_board`: `now_ms` = 00:07 UTC → `warmup True`, `up == [] and down == []`, ledger has no entries.
  - `test_partial_failure_is_labelled`: 2 of 10 symbols' klines `None` → `observed == 8`, `universe == 10`, board built from 8; ledger coverage row says 8/10.
  - `test_stale_price_excluded`: a price older than 120 s (fake `clock`) → coin unscored.
  - `test_new_zone_recorded_once`: two consecutive cycles with the same zone → one `zones` row.
  - `test_event_risk_has_no_popup_levels`: flagged coin appears with `event_risk True` and no `popups` entry.
  - `test_midnight_rollover_resets_day`: cycle at 23:59:30 then 00:00:30 UTC → day open/high/low come from the new day only; yesterday's zone is still listed with its age.
  - `test_write_board_atomic` (a reader never sees a partial file: write while a second thread reads in a loop, every read parses); `test_second_lock_refuses`.
  - `test_cycle_never_raises_on_one_bad_symbol` (one coin's candles corrupt → that coin skipped, `errors` count in the output).
- [ ] **Step 2–4:** FAIL → implement → PASS. Commit `(BUILD-NEW) A009: cycle, atomic board file, single-instance lock`.

### Task 11: CLI and report text

**Files:** Create `cli.py`, `core/report.py`, `tests/test_cli.py`, `tests/test_report.py`

**Interfaces:**
- Produces: `python -m agents.A009_Technical_Pattern_Intelligence.cli` subcommands `doctor [--live]`, `board`, `popup SYMBOL`, `proof [--forward]`, `run [--cycles N]`; `report.format_board(obj) -> str`, `report.format_popup(obj, symbol) -> str`, `report.format_proof(summary) -> str`. `doctor` checks config, manifest, writable `data/patterns/`, and with `--live` one public call each (`ticker/price`, `klines`), the weight header, universe size, flagged-coin count; it must print `OK`/`FAIL` lines and exit non-zero on FAIL. `board`/`popup` read `board.json` and print "stale" when `as_of` is older than 180 s; `proof` prints "insufficient" until Task 18 supplies numbers.

- [ ] **Step 1: Failing tests.** `test_board_output_has_evidence_line` (contains `evidence: zones = implemented`); `test_popup_shows_rr_and_rr_now_together`; `test_no_advice_words_in_output` (regex from Global Constraints on every formatted string); `test_unknown_symbol_says_so`; `test_stale_board_is_labelled`; `test_doctor_fails_on_bad_config` (exit code 1); `test_proof_says_insufficient_without_numbers`.
- [ ] **Step 2–4:** FAIL → implement (`argparse`) → PASS. Commit `(BUILD-NEW) A009: CLI and text reports`.

### Task 11b: Flow view — who is buying and selling the top 20 (`cli flow`)

**Files:** Create `core/flow.py`, `tests/test_flow.py`; Modify `core/market.py` (add top-trader account/position ratio, all-accounts ratio, market-cap list), `core/report.py`, `cli.py`, `config/a009.yaml` (`flow:` block)

**Interfaces:**
- Consumes: `Candle` (with `quote_volume`, `taker_buy_quote`), `Market`.
- Produces: `net_taker(candles:list[Candle], n:int) -> tuple[float, float|None]` = (`2·Σtaker_buy_quote − Σquote_volume` in USD, that divided by `Σquote_volume`); `flow_row(symbol:str, fut_5m:list[Candle], spot_5m:list[Candle]|None, oi_usd:list[float], top_acc:float|None, global_acc:float|None, top_pos:list[float], funding_pct:float|None, cb_premium_pct:float|None, vol24_usd:float) -> dict` with `fut_net_{1h,4h,24h}`, `spot_net_{4h,24h}`, `oi_chg_{4h,24h}`, `votes:{fut_flow,spot_flow,oi_with_price,top_trend,top_vs_crowd}`, `vote_sum`, `thin:bool`, `note:str|None`; `rank_flow(rows:list[dict]) -> dict` returning `by_dollars:{buy:[3], sell:[3]}`, `by_votes:{buy:[3], sell:[3]}`, `agree:bool`; `universe_by_mcap(coingecko_rows:list[dict], perps:dict[str,str], n:int=20) -> list[str]` (skips symbols with no perp; falls back to volume order when `coingecko_rows` is empty).

- [ ] **Step 1: Failing tests (numbers from the 2026-12-19 prototype, `docs/research/order-bit-block/flow_snapshot.py`).** `test_net_taker_known_value` (3 candles with `quote_volume` 100 and `taker_buy_quote` 60 → net `+60`, ratio `0.2`); `test_votes_deadband` (ratio 0.019 → 0, 0.021 → +1, −0.021 → −1; OI +0.9 % → 0, OI +1.1 % with price up → +1); `test_top_vs_crowd_is_account_vs_account` (top account 2.40 vs all-accounts 1.84 → ratio 1.30 → +1; `flow_row` has no parameter that accepts a position ratio for this vote — the defect found on 2026-12-19); `test_taker_buying_with_falling_oi_is_flagged` (net > 0 and OI −0.8 % → `note == "shorts closing, not new longs"`; net < 0 and OI falling → `"longs closing"`); `test_thin_coin_flagged` (24 h volume $20 M → `thin True`); `test_rank_flow_lists_both_and_flags_disagreement`; `test_universe_skips_stables_and_no_perp` (`USDT`, `USDC`, a coin with no perp are skipped, 20 returned); `test_universe_falls_back_to_volume_when_mcap_empty`; `test_output_never_claims_identity` (formatted text has no `whale|institution|smart money` except in the fixed line `proxies, not identities`).
- [ ] **Step 2–4:** FAIL → implement (reuse the formulas in the prototype; every network call inside `Market`) → PASS.
- [ ] **Step 5:** Run `cli flow` live twice, 2 minutes apart; the view marks ranks that changed between the two. Commit `(BUILD-NEW) order-bit-block: flow view`.

### Task 12: Live smoke and measurement (runs on the real network)

**Files:** Modify `agents/A009_*/README.md`, `PROJECT_STATE.md`; record in `BUILD_LOG.md`.

- [ ] **Step 1:** `python -m agents.A009_Technical_Pattern_Intelligence.cli doctor --live` — expect all `OK`; note universe size (expect ≈ 100) and flagged count.
- [ ] **Step 2:** `... cli run --cycles 10` (≈ 10 minutes). Record: wall time of the first cycle (backfill), later cycle time, peak RSS (`psutil` if installed, else Task Manager reading — say which), `x-mbx-used-weight-1m` max, number of coins ranked, number of zones, and whether the board looked sane (top UP/DOWN coins vs Binance's own gainers/losers list).
- [ ] **Step 3:** Compare against budgets: RSS ≤ 150 MB, weight ≤ 1200/min. If violated, stop and report to the operator — do not tune around it silently.
- [ ] **Step 4:** Spot-check one popup against a chart (Binance web or the app's Desk): the origin candle, `Z`, `S1` must match what the operator sees; record any mismatch as a defect.
- [ ] **Step 5:** Write measured numbers (not estimates) into the README "Measured" section and BUILD_LOG. Commit `(BUILD-NEW) A009: live smoke measurements`.

### Task 13: Forward resolution and `proof --forward`

**Files:** Modify `core/ledger.py`, `core/cycle.py`, `cli.py`; Create `core/forward.py`, `tests/test_forward.py`

**Interfaces:**
- Produces: `resolve_pending(ledger:Ledger, m5:dict[str,list[Candle]], now_ms:int, cfg) -> int` (writes outcomes: forward return at 1 h and 4 h, sign-adjusted; for zones also the barrier outcome of Task 16's `outcome()` — implement the barrier function once in `core/forward.py` and have `evaluation/placebo.py` import it); `forward_summary(ledger:Ledger, now_ms:int, cfg) -> dict` with, per hypothesis (H1, H2), `n_events`, `occasions`, `real`, `control`, `diff_pp`, `status: "insufficient"|"measured"`.

- [ ] **Step 1: Failing tests.** `test_no_lookahead_in_resolution` (resolution uses only candles with `open_ms ≥ known_at` and closed by `now`); `test_forward_return_sign_adjusted` (DOWN entry, price falls 2 % → `+2.0`); `test_barrier_outcomes` (hit / stop / ambiguous when one bar spans both / censored after 48 bars — each with a hand-built series); `test_insufficient_under_300_occasions`; `test_controls_resolved_the_same_way` (control coin's forward return computed by identical code); `test_occasion_is_4h_bucket` (two entries 3 h apart share an occasion).
- [ ] **Step 2–4:** FAIL → implement → PASS. Commit `(BUILD-NEW) A009: forward resolution and proof summary`.

### Task 13b (optional, only after Task 12's measurements): large-trade and liquidation recorder

**Files:** Create `core/whales.py`, `tests/test_whales.py`; Modify `core/market.py` (the only socket user), `agent.yaml` (`tools: [http.get, ws.read]`)

**Interfaces:** Produces `aggregate(trades:list[dict], threshold_usd:float=100_000) -> dict` (`{large_buy_usd, large_sell_usd, n_large}` for one coin and one 5 m window; Binance `aggTrade` field `m: true` means the aggressor was a seller) and `class TradeRecorder` that feeds the public `aggTrade` stream for the flow-view coins and `!forceOrder@arr`, and keeps **only** per-coin per-5-minute aggregates `{large_buy_usd, large_sell_usd, n_large, liq_long_usd, liq_short_usd}` — raw trades are never stored.

- [ ] **Step 1: Failing tests.** `test_aggregate_threshold` (trades of $99k and $101k → only the second counts); `test_buyer_maker_flag_gives_side`; `test_raw_trades_not_persisted` (no per-trade table in the store); `test_reconnect_does_not_double_count` (same trade id twice → counted once).
- [ ] **Step 2–4:** FAIL → implement → PASS.
- [ ] **Step 5 (GATE):** measure CPU and RSS on the laptop with 20 coins for 10 minutes; if the daemon exceeds 150 MB or CPU is noticeable, stop and tell the operator — it does not ship as always-on. Commit `(BUILD-NEW) order-bit-block: large-trade recorder`.

### Task 14: Daemon integration decision (needs operator's answer to open question 6)

**Files:** Modify `desktop/main.js` (or `live/supervisor.py`) per the operator's choice; `docs/manual/06-agents.md`

- [ ] **Step 1:** Ask the operator: own process (default) or supervisor job. Do not start any always-on process before the answer (laptop RAM).
- [ ] **Step 2:** Own process: add one auto-start line in `desktop/main.js` modelled on the A013 line (a service exiting with code 0 is not restarted — see `desktop/restart-policy.js`); run `node --check desktop/main.js` and `node desktop/restart-policy.check.js`. Supervisor job: add an `a009` lane every 5 min modelled on the `a015` job; run the supervisor tests.
- [ ] **Step 3:** Run 24 h; record RSS, weight, restarts, hole count, ledger rows (`cli proof --forward` shows counts). Commit `(MINOR-FIX) desktop/supervisor: start A009`.

### Task 15: Offline study — pre-registration and data (GATE: operator permission)

**Files:** Create `evaluation/PREREG.md`, `evaluation/data.py`, `tests/test_eval_data.py`

**Interfaces:**
- Produces: `PREREG.md` containing the Global Constraints study numbers, H1–H5 definitions (spec §7), the coin-group rule `group = sha1(symbol) mod 100 → <20 discovery, <50 validation, else holdout`, the time split, and the line "holdout is evaluated once"; its SHA-256 is written into every run manifest. `evaluation/data.py`: `cache_path(symbol)->Path` (`data/patterns/eval/klines/<SYMBOL>_5m.csv.gz`, header `ts,Open,High,Low,Close,Volume`, UTC ISO-8601 `Z`), `load(symbol)->pandas.DataFrame`, `continuity(df)->dict`, `download(symbols, months, fetcher)->None` (resumable, atomic writes, corrupt tail dropped, holes reported never filled — same format and rules as `T03/core/lab/data.py`, reimplemented, not imported).

- [ ] **Step 1:** Write `PREREG.md` and commit it **before** any data exists.
- [ ] **Step 2 (GATE):** Tell the operator exactly what will be downloaded — source (`data.binance.vision` futures-um monthly klines, or REST `/fapi/v1/klines` if he prefers), 100 symbols × 12 months of 5 m bars, estimated 85–170 MB gzipped, destination folder — and wait for a clear yes. No download before it.
- [ ] **Step 3: Failing tests (offline).** `test_cache_roundtrip_is_deterministic`, `test_corrupt_tail_dropped_and_resumed`, `test_holes_reported_not_filled`, `test_group_assignment_is_stable` (known symbols → known groups; never changes between runs).
- [ ] **Step 4:** FAIL → implement → PASS → run the download after the yes; print `continuity` per symbol. Commit `(BUILD-NEW) A009: study pre-registration and data cache`.

### Task 16: Replay (same code as the board) and placebo

**Files:** Create `evaluation/replay.py`, `evaluation/placebo.py`, `evaluation/stats.py`, `tests/test_eval_replay.py`, `tests/test_eval_placebo.py`, `tests/test_eval_stats.py`

**Interfaces:**
- Produces: `replay_events(candles:list[Candle], cfg) -> list[Event]` where `Event(symbol, side, formed_idx, z, s1, atr, zone_height)` — implemented by calling `find_zones` on **growing prefixes** (or an equivalent single pass proven equal by test) so the study runs the production logic; `core.forward.outcome(candles, entry_idx, side, level, r, k, horizon) -> "hit"|"stop"|"ambiguous"|"censored"`; `placebo_levels(candles, event, rng, exclude_radius=12) -> list[Level]` (same side, same `zone_height`, same distance from price at the entry bar, at bars with no BOS within ±12 bars, same one-bar delay); `edge(real:list[bool], control:list[bool], clusters:list[int], seed:int, n_boot:int=2000) -> Edge(diff_pp, z, ci_low, ci_high)` — a **cluster bootstrap over occasion ids** (4 h UTC buckets); `holm(pvalues:list[float]) -> list[float]`; `block_shuffle(candles, block:int, rng)`.

- [ ] **Step 1: Failing tests.**
  - `test_replay_equals_prefix_consistency` (events from `replay_events(full)` equal the events a stepwise run would have seen; no event has `formed_idx` greater than its confirmation bar).
  - `test_placebo_matches_height_and_distance` (every placebo has the same height and distance from price as its real zone; none within ±12 bars of any BOS).
  - `test_ambiguous_counts_against_hit` (bar containing both barriers → not a hit).
  - `test_edge_zero_on_random_walk` (synthetic Brownian candles, 200 occasions → `ci_low < 0 < ci_high` in ≥ 90 % of 20 seeds).
  - `test_edge_detects_planted_effect` (synthetic: real zones hit 60 % vs 50 % placebo, 400 occasions → `ci_low > 0`).
  - `test_cluster_bootstrap_wider_than_naive` (100 events in 5 occasions → CI wider than the naive binomial CI).
  - `test_holm_monotone_and_bounded`.
- [ ] **Step 2–4:** FAIL → implement → PASS. Commit `(BUILD-NEW) A009: study replay, placebo, cluster-bootstrap edge`.

### Task 17: Study runner and report

**Files:** Create `evaluation/run.py`, `tests/test_eval_run.py`

**Interfaces:**
- Produces: `python -m agents.A009_Technical_Pattern_Intelligence.evaluation.run --segment discovery|validation|holdout [--holdout-confirm]`; writes `data/patterns/eval/<run_id>/manifest.json` (config values, PREREG SHA-256, symbol list, data file SHA-1s, git commit, segment bounds) and `report.md`. Verdict line format: `NO EDGE OVER PLACEBO (observed: <n_events> events, <occasions> occasions, <n_symbols> symbols, <date range>)` or `EDGE CANDIDATE (…, diff_pp=…, CI=[…])`. Runs H1–H5, the shuffled-candle calibration (false-positive rate must fall inside its expected band or the run aborts with `CALIBRATION FAILED`), and the planted-effect check first. `--segment holdout` refuses to run unless `--holdout-confirm` is given **and** no holdout manifest exists yet.

- [ ] **Step 1: Failing tests.** `test_holdout_runs_once` (second holdout run refused, exit code 2, message names the first manifest); `test_calibration_failure_aborts`; `test_manifest_contains_hashes`; `test_verdict_line_format` (regex on both verdicts); `test_insufficient_cell_is_reported_not_hidden` (a cell with < 300 occasions prints `insufficient`, no diff).
- [ ] **Step 2–4:** FAIL → implement (small synthetic dataset in `tmp_path`) → PASS. Commit `(BUILD-NEW) A009: study runner with one-shot holdout`.

### Task 18: Run the study, publish the result (honest, whatever it says)

**Files:** Create `docs/research/a009-order-block-study-<date>.md`; Modify `agent.yaml` (evidence notes only), `README.md`, `PROJECT_STATE.md`, `BUILD_LOG.md`

- [ ] **Step 1:** Run `discovery` (may inform nothing that changes PREREG; any parameter change is a new PREREG version, committed before the next run and counted in `n_trials`).
- [ ] **Step 2:** Run `validation`. Read H1–H5 with their CIs. Do not open the holdout yet.
- [ ] **Step 3:** If — and only if — validation shows `diff_pp ≥ 2.0`, `ci_low > 0`, ≥ 60 % of coin groups positive, ≥ 300 occasions: run `holdout --holdout-confirm` once. Otherwise skip it and record why.
- [ ] **Step 4:** Write the result document: every number with n, occasions, CI; the verdict line; limits (one 12-month regime, correlated coins, ticker-price fills ignore queue position, funding not charged). Wire `proof` to print these numbers and set `evidence.placebo_edge_pp` / `n` in `board.json`. **Do not** change any detector's `maturity`; promotion is the operator's decision.
- [ ] **Step 5:** Update manifest evidence notes with the measured result; run all A009 tests + sentinel; commit `(BUILD-NEW) A009: study result`.

### Task 19: Bus wiring (only if the operator asks after seeing Task 18 and ≥ 7 live days)

**Files:** Create `bootstrap/adapters/a009.py`, `bootstrap/relays/a009.py`, `config/events/a009.pattern.zone_formed.v1.yaml`, `config/events/a009.pattern.board_entry.v1.yaml`; Modify `bootstrap/wire.py`, `config/agents/registry.yaml`, manifest `produces:`

- [ ] **Step 1:** Read `docs/superpowers/specs/2026-10-28-phase1-event-bus-design.md` and A005's relay; write tests first for: relay publishes at most one event per `(symbol, formed_idx)`; events carry `maturity: implemented` so the librarian records but nothing acts; schema files exist for every `produces` entry (sentinel `contracts` check).
- [ ] **Step 2:** Implement per the A005 pattern; set `kernel_wired: true`; run platform tests and the sentinel. Commit `(BUILD-NEW) A009: bus relay and adapter`.

### Task 20: Screen — pictures first (separate approval)

- [ ] **Step 1:** Using `data/patterns/board.json`, make PNG mockups of the Radar tile and the zone popup on the chart (render headless Edge to PNG; send with `SendUserFile` — HTML does not open for the operator) in the app's black-and-white style.
- [ ] **Step 2:** Wait for the operator's yes on the pictures. Then write a **separate** plan for the app screen (worktree `feat/app-bw` or whatever is merged by then). Nothing in `app/` or `dashboard/` is touched by this plan.

### Task 21: Close-out

- [ ] **Step 1:** Overwrite `PROJECT_STATE.md` (A009 status, measured numbers, what is not done); append `BUILD_LOG.md` (goal, files with tags, verification by execution, self-critique: fragile / assumed / untested, open questions, where the next session starts); update `docs/manual/06-agents.md` for every file that gained a role.
- [ ] **Step 2:** Final full run: A009 tests, platform tests (`bootstrap`, `security`, `architecture`, `orchestrator`), sentinel. Report pass/fail counts as measured.

- [ ] **Step 3 (gap hunt, operator standing rule):** write the list of questions about this phase's design and code, gather the missing information (run the thing, read the source, ask the operator), fix what is fixable, and append "Gaps found and fixed" with the questions, findings and fixes to `BUILD_LOG.md`. Anything not fixable goes into the open-questions list.

## Self-review notes (done before handing over)
- Spec coverage: §5.1→T3, §5.2/5.3→T4, §5.4/5.5→T5, §5.6→T6–7, §5.7→T8, G4→T9/13, §7→T15–18, §8→T11/20, §6 wiring→T0/14/19, §10 budgets→T12/14, §11 questions→T14/15/20. Wording rules → T0 architecture test + T11.
- Names checked across tasks: `Candle`, `Coin`, `DayStats`, `Row`, `Board`, `Picture`, `Zone`, `Levels`, `Ledger`, `State`, `Cfg`, `parse_klines`, `holes`, `day_stats`, `strength`, `percentiles`, `build_board`, `alignment`, `atr`, `swings`, `bos_events`, `opening_range`, `find_zones`, `liquidity_levels`, `rr`, `breakeven_win_rate`, `vwap`, `outcome` (defined once in `core/forward.py`, imported by `evaluation/placebo.py`; Task 13 before Task 16).
- Known soft spot: Tasks 12, 14, 15, 18 are gates that depend on the operator and on real data — their steps say what to measure, not what the answer will be.
- Rev 2 (2026-12-19): origin rule made explicit with a pre-registered variant (Task 7), CHoCH label (Task 6), taker fields on `Candle` (Task 1), flow view (Task 11b), optional large-trade recorder (Task 13b), `n_trials = 6`, gap-hunt rule. Spec §13 lists the questions asked and what changed.
