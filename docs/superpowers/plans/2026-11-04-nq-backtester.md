# NQ 1-minute data + cost-aware backtester Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Fetch ~15 years of 1-minute NQ futures bars from Databento and backtest strategies on them with fees and slippage charged on every fill.

**Architecture:** `research/nq/` is a standalone research package (no agent, no orders, no execution gate). `fetch.py` writes one parquet file per year; `engine.py` is a plain numpy loop over bars that fills at the next bar's open, charges `CostModel` costs, and flattens at every contract roll so roll gaps never become P&L.

**Tech Stack:** Python 3.14, pandas 3.0.5, numpy 2.5.2, pyarrow 25.0.1 (installed), `databento` (new; needed only by `fetch.py`).

**Spec:** `docs/superpowers/specs/2026-11-04-nq-backtester-design.md`

## Global Constraints

- Dataset `GLBX.MDP3`, schema `ohlcv-1m`, symbol `NQ.c.0`, unadjusted prices, 2010-06 to today.
- Key only from env `DATABENTO_API_KEY`; never a CLI arg, never logged. Download only after the exact cost is printed and `--yes` is given.
- Parquet at `data/market/nq_1m/year=YYYY.parquet` (`data/` is gitignored); columns `ts_event` (UTC), `open, high, low, close, volume, instrument_id`.
- NQ: tick 0.25, $20/point. MNQ: $2/point. Defaults: `fee_per_side=2.10` (assumption), `slippage_ticks=1.0`.
- Signal on bar t close, fill at open of bar t+1, slippage always against the trader, fee on every contract filled.
- On a contract change (`instrument_id`) the position is closed at the last bar's close of the old contract; P&L never spans contracts.
- Machine: 3.9 GB RAM, HDD: load one year at a time, no full-set frame in `fetch.py`.
- Tests are assert-based, run with `python -m research.nq.<test_module>` from the repo root (no new test framework). Existing T01-T03/A005 code is not modified.

## Review Focus

- Empty or 1-bar input: returns zero trades and zero P&L, does not crash (Task 2).
- Strategy returns wrong length or NaN: raises `ValueError`, never silently trades (Task 2).
- Long-to-short flip of 1 contract: charged as 2 contracts of fees and 2 slippage fills (Task 2).
- Position still open at the last bar: closed at final close and counted, not dropped (Task 2).
- Duplicate or out-of-order timestamps in stored parquet: loader sorts and drops duplicates (Task 4).

---

### Task 1: CostModel

**Files:**
- Create: `research/nq/__init__.py` (empty), `research/nq/costs.py`, `research/nq/test_engine.py`

**Interfaces:**
- Produces: `CostModel(fee_per_side: float = 2.10, slippage_ticks: float = 1.0, tick: float = 0.25, point_value: float = 20.0)` frozen dataclass with `fill_price(price: float, side: int) -> float` (side +1 buy, -1 sell), `fee(contracts: int) -> float`, and module constants `NQ = CostModel()`, `MNQ = CostModel(point_value=2.0)`.

- [ ] **Step 1: Write failing tests** in `test_engine.py` (with a `__main__` block that runs every `test_*` function and prints `OK`): `test_buy_fills_higher` (`NQ.fill_price(100.0, +1) == 100.25`), `test_sell_fills_lower` (`NQ.fill_price(100.0, -1) == 99.75`), `test_fee_scales_with_contracts` (`NQ.fee(3) == 6.30`, `NQ.fee(-2) == 4.20`), `test_mnq_point_value` (`MNQ.point_value == 2.0`).
- [ ] **Step 2: Run** `python -m research.nq.test_engine`. Expected: FAIL (ImportError).
- [ ] **Step 3: Implement** `costs.py` as specified; `fee` uses `abs(contracts)`.
- [ ] **Step 4: Run** again. Expected: `OK`.
- [ ] **Step 5: Commit** `git add research && git commit -m "feat(nq): CostModel with fees and slippage"`.

### Task 2: Backtest engine

**Files:**
- Create: `research/nq/engine.py`
- Modify: `research/nq/test_engine.py`

**Interfaces:**
- Consumes: `CostModel` (Task 1).
- Produces: `Strategy = Callable[[pd.DataFrame], np.ndarray]` (input bars with columns `open, high, low, close, instrument_id` on a UTC `DatetimeIndex`; returns signed int target contracts per bar, `target[t]` may use bars `<= t` only). `Result` dataclass: `trades: pd.DataFrame` (columns `entry_ts, exit_ts, side, contracts, entry_px, exit_px, gross, fees, slippage, net`; one row per flat-to-flat round trip), `equity: pd.Series` (cumulative net P&L in USD per bar, marked to market at close), `gross: float`, `fees: float`, `slippage: float`, `net: float`. `run(bars: pd.DataFrame, strategy: Strategy, costs: CostModel = NQ) -> Result`.

- [ ] **Step 1: Write failing tests** (helper `make_bars(open, close, instrument_id)` builds a 1-minute-indexed frame; strategy is `lambda b: np.array([...])`):
  - `test_round_trip_known_pnl`: 4 bars, opens `[100,100,105,110]`, closes equal to opens, one contract id, target `[1,1,0,0]` -> 1 trade, `gross == 200.0`, `slippage == 10.0`, `fees == 4.20`, `net == 185.80` (buy fills 100.25 at bar 1 open, sell fills 109.75 at bar 3 open).
  - `test_roll_gap_is_not_pnl`: 6 bars flat at 100 (contract 1, bars 0-2) then flat at 600 (contract 2, bars 3-5), target all `+1` -> 2 trades, `gross == 0.0`, `fees == 8.40` (4 fills), `slippage == 20.0` (4 fills x 0.25 x $20), `net == -28.40`. A phantom roll gap would show up as ~+10000 in `gross`.
  - `test_totals_reconcile`: 500-bar seeded random walk, EMA-style random target in `{-1,0,1}`; assert `trades.fees.sum() == result.fees`, `trades.slippage.sum() == result.slippage`, and `result.gross - result.fees - result.slippage == result.net == result.equity.iloc[-1]` (within 1e-6).
  - `test_flip_pays_two_contracts`: target `[1,1,-1,-1,0]` -> fees include 1 + 2 + 1 contracts = `4 * 2.10`.
  - `test_open_position_closed_at_end`: target all `+1` on one contract -> 1 trade whose `exit_ts` is the last bar.
  - `test_empty_and_single_bar`: 0 bars and 1 bar -> `len(trades) == 0`, `net == 0.0`.
  - `test_bad_strategy_output_raises`: wrong length or a NaN target -> `ValueError`.
- [ ] **Step 2: Run** `python -m research.nq.test_engine`. Expected: FAIL (ImportError).
- [ ] **Step 3: Implement `run`** in `engine.py`. Per bar `i`: first trade from current position to `target[i-1]` at `open[i]` (a signed delta fill via `CostModel.fill_price` and `fee`); then, if `i` is the last bar of its `instrument_id` run (or the last bar overall) and position is non-zero, close at `close[i]` with the same cost treatment. Track average entry price; realised P&L on reducing fills = `(exit_fill - entry_avg) * side * qty * point_value` using the slipped fills, with `gross` reported on unslipped prices and `slippage` as the difference. Equity per bar = realised net + open P&L marked at `close[i]`. Validate `target` (length, finite, integral) before looping.
- [ ] **Step 4: Run** tests. Expected: `OK`.
- [ ] **Step 5: Commit** `git commit -m "feat(nq): cost-aware backtest engine with roll-safe P&L"`.

### Task 3: Sample strategy, causality check, report CLI

**Files:**
- Create: `research/nq/strategies.py`, `research/nq/run.py`
- Modify: `research/nq/test_engine.py`

**Interfaces:**
- Consumes: `run`, `Result`, `Strategy` (Task 2); `CostModel`, `NQ`, `MNQ` (Task 1); `load_bars` (Task 4, imported lazily in `main` only).
- Produces: `ema_cross(fast: int = 20, slow: int = 100) -> Strategy`; `build_report(result: Result, costs: CostModel, bars: pd.DataFrame) -> str`; `main(argv: list[str] | None = None) -> int` with flags `--start`, `--end`, `--mnq`, `--fee`, `--slippage-ticks`, `--out`.

- [ ] **Step 1: Write failing tests:** `test_no_lookahead` (for cuts `[300, 400, 499]` on a seeded 500-bar frame, `ema_cross()(bars.iloc[:cut+1])[cut] == ema_cross()(bars)[cut]`); `test_report_lists_assumptions_and_year_table` (the string contains `fee_per_side`, `slippage_ticks`, `gross`, `net`, and one row per calendar year present).
- [ ] **Step 2: Run** tests. Expected: FAIL.
- [ ] **Step 3: Implement** `ema_cross` (target +1 when fast EMA > slow EMA of close, else -1, 0 until `slow` bars exist; pandas `ewm`, causal) and `build_report` (assumptions block first; gross, net, fees, slippage, trades, win rate, daily-P&L Sharpe annualised by sqrt(252), max drawdown from `equity`, per-year table). `main` loads bars, runs, writes `trades.csv`, `equity.csv`, `report.md` to `data/research/nq/<UTC timestamp>/` and prints the report.
- [ ] **Step 4: Run** tests. Expected: `OK`.
- [ ] **Step 5: Commit** `git commit -m "feat(nq): sample EMA-cross strategy and report CLI"`.

### Task 4: Databento fetch and loader

**Files:**
- Create: `research/nq/fetch.py`, `research/nq/test_fetch.py`
- Modify: `requirements.txt` (add `databento`)

**Interfaces:**
- Produces: `quote(client, start: str, end: str) -> dict` (keys `cost_usd, record_count, size_bytes` from `metadata.get_cost`, `get_record_count`, `get_billable_size`); `download(client, start: str, end: str, out_dir: Path) -> list[Path]` (one `timeseries.get_range(dataset="GLBX.MDP3", schema="ohlcv-1m", symbols="NQ.c.0", stype_in="continuous")` call per calendar year, `.to_df()`, written as `year=YYYY.parquet` with the Global Constraints columns); `coverage(out_dir: Path) -> pd.DataFrame` (bars per year, first/last ts, count of gaps > 3 days); `load_bars(out_dir: Path, start: str | None = None, end: str | None = None) -> pd.DataFrame` (concatenates only the needed years, sorts by index, drops duplicate timestamps); `main(argv)` with `--start`, `--end`, `--yes` (without `--yes` it prints the quote and exits 0 without downloading).

- [ ] **Step 1: Install and check the dependency.** Run `pip install databento`; then `python -c "import databento; print(databento.__version__)"`. Expected: a version prints. If Python 3.14 has no wheel, STOP and report to the operator (do not downgrade the interpreter).
- [ ] **Step 2: Write failing tests** with a `FakeClient` (records calls, returns a tiny seeded frame, no network, no key): `test_quote_returns_cost_without_download`; `test_download_writes_one_file_per_year` (range spanning 2 years -> 2 files with the exact columns); `test_main_without_yes_does_not_download`; `test_loader_sorts_and_drops_duplicate_timestamps` (write a parquet with a duplicated and an out-of-order row -> loaded index is unique and monotonic); `test_coverage_flags_gap`.
- [ ] **Step 3: Run** `python -m research.nq.test_fetch`. Expected: FAIL.
- [ ] **Step 4: Implement** `fetch.py`. `main` builds the real client from `os.environ["DATABENTO_API_KEY"]` (clear error if missing, key never printed), prints the quote, and downloads only with `--yes`.
- [ ] **Step 5: Run** tests. Expected: `OK`.
- [ ] **Step 6: Commit** `git commit -m "feat(nq): Databento fetch, cost quote and yearly parquet loader"`.

### Task 5: Real data run and docs (operator-gated)

**Files:**
- Modify: `PROJECT_STATE.md` (overwrite section), `BUILD_LOG.md` (append), `docs/manual/` (add the `research/nq/` entry where files and roles are listed)

**Interfaces:**
- Consumes: everything above.

- [ ] **Step 1: Gate check.** Confirm `DATABENTO_API_KEY` is set (`python -c "import os;print(bool(os.environ.get('DATABENTO_API_KEY')))"`). If False, stop and ask the operator to set it; do not proceed.
- [ ] **Step 2: Quote.** Run `python -m research.nq.fetch --start 2010-06-06 --end 2026-11-04`. Report the exact cost and record count to the operator and wait for an explicit yes.
- [ ] **Step 3: Download** the same command with `--yes`. Run `coverage`; report bars per year and gaps (a year with no bars is reported as unobserved, not as "no moves").
- [ ] **Step 4: Run the sample backtest** `python -m research.nq.run --start 2011-01-01`. Report gross vs net, fees, slippage and the per-year table with the assumptions stated (fee and slippage are defaults unless the operator supplied real numbers).
- [ ] **Step 5: Docs.** Overwrite the `PROJECT_STATE.md` entry, append to `BUILD_LOG.md` (tags `BUILD-NEW`; self-critique: fragile = `NQ.c.0` calendar roll vs real liquidity, assumed = fee $2.10 and 1-tick slippage, untested = real API path beyond the fake client and any strategy with intrabar exits; open questions from the spec; next session starts at: real strategy plugging or intrabar stops), and add the manual entry.
- [ ] **Step 6: Commit** `git commit -m "docs(nq): record NQ backtester in state, log and manual"`.

---

## Self-review notes

- Spec coverage: data (T4, T5), engine rules 1-6 (T2; session filtering is explicitly absent), outputs (T3), layout (T1-T4; `test_fetch.py` added as a second test module because the fetch tests need a different import set, a small deviation from the spec's single test file), tests 1-5 (T2, T4 plus causality in T3), risks/open questions (T5 log).
- Types: `Result` fields, `run` and `load_bars` names are identical wherever used.
