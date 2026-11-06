# Idea Lab — test thousands of trading ideas honestly (sub-project 2) — design

- **Date:** 2026-11-06 · **Status:** draft, awaiting operator review · **Path:** architectural
- **Builds on:** sub-project 1 (A005 + T01 wiring, branch `feat/a005-market-feed`), `agents/T03_Strategy_Intelligence_Hub/core/backtest` and `core/train`
- **Governing law:** [`AGENTS.md`](../../../AGENTS.md) §0 (evidence standard, maturity gates, no fabricated data), §10 (a detector reaches `VALIDATED` only after a labelled-window backtest)

## 1. Intent

Operator (2026-11-04/06): "test thousands of ideas to make trading better"; "everything real, real data"; later, a learning loop that improves from its mistakes. Decisions taken for this slice: the lab answers **"does any idea have an edge on unseen data after fees, given that thousands were tried?"** before anything learns from it. Timeframes: **15m + 1h** (Top-20 USDT pairs, about 2 years) and **1m only for a few coins over about the last 90 days**. A valid answer is "no edge found".

Why first: with thousands of ideas, some look great by luck. A learning loop built on a selection-biased winner learns noise. The lab is also the validator the learning loop (sub-project 3) will call before it may change anything.

## 2. Where it lives, and what stays out

Inside T03 (`agents/T03_Strategy_Intelligence_Hub/core/lab/`, CLI `scripts/lab.py`): T03 already owns the vectorized backtester (next-bar execution, commission on turnover) and walk-forward; agents must not import each other, so a new package inside T03 reuses it. Not a new R-series agent (the sentinel fleet parser reads only `A`/`T` rows; ADR-0006 is still proposed).
**Out of scope:** any change to T01; A005; the learning loop; shorts/futures; ATR-style stops (the engine is position-based; the report states this limit); real orders. No new third-party dependency (numpy, pandas, stdlib `math`/`statistics.NormalDist`; gzip CSV, not parquet).

## 3. Components

| File | Job |
|---|---|
| `lab/data.py` | `ensure_klines(symbol, tf, start, end) -> Path`: Binance public klines via the existing T03 connector pattern, cached as `data/research/klines/<SYMBOL>_<tf>.csv.gz` (T03 `data/` is git-ignored); resumable (continues from the last cached bar); continuity report (missing bars are counted and listed, never filled); `load(symbol, tf) -> DataFrame` (Open/High/Low/Close/Volume, UTC index). Top-20 list is taken once per run (24 h quote volume, same exclusion rules as A005: pegged assets out) and frozen in the run manifest. |
| `lab/ideas.py` | Template registry: each template is `fn(df, **params) -> bool position series (long-only)` with a parameter grid. Templates: SMA/EMA cross, Donchian breakout, RSI and Bollinger mean-reversion, momentum, volatility and regime filters (ADX/trend), T03's 8 strategies wrapped long-only, T01's signal family. `generate(config) -> list[Idea]`; `Idea.id = sha1(template|sorted params)[:12]`. Target a few thousand ideas. |
| `lab/engine.py` | `backtest(position, df, fee, slippage) -> BarReturns`: position applied on the NEXT bar; cost = `(fee + slippage) * turnover` per side; returns per-bar strategy return series. Defaults fee 0.10 %, slippage 0.05 % per side (config, printed in every report). |
| `lab/stats.py` | `split(index, 0.6, 0.2, 0.2)` train/validation/final-holdout (chronological, holdout untouched until the end); `split_with_embargo(...)` = one anchored walk-forward (train rank -> validation confirm -> holdout) with an embargo of `max(lookback)` bars between segments, plus 3 validation sub-folds for stability (rolling multi-fold is a later upgrade); per-idea OOS metrics (net return, per-bar Sharpe, trades, hit rate, max drawdown); `deflated_sharpe(sr, n_trials, T, skew, kurt, var_sr_trials)` (Bailey & Lopez de Prado: expected-max-Sharpe benchmark from the cross-trial variance, `Phi` via `statistics.NormalDist`). |
| `lab/select.py` | Funnel (all thresholds in `config/lab.yaml`, starting values, unmeasured): (1) OOS net return > 0 and >= 30 OOS trades on a symbol; (2) positive on >= 60 % of symbols tested and positive pooled; (3) deflated Sharpe probability >= 0.95 with `n_trials` = ideas tried; (4) survivors are evaluated ONCE on the final holdout. |
| `lab/null.py` | Runs the identical funnel on null ideas: random entries matched in trade frequency, and block-shuffled returns. Reports how many null ideas pass each stage (empirical false-discovery rate). Edge is only reported when real survivors exceed the null pass rate by the configured margin. |
| `lab/report.py` | `data/research/runs/<run_id>/`: `manifest.json` (symbols, timeframes, date ranges, data file hashes, fee/slippage, thresholds, n_ideas, seed, git SHA), `results.csv` (one row per idea×symbol), `report.md` with the verdict line `EDGE FOUND (n survivors, null pass rate x %)` or `NO EDGE FOUND`. |
| `scripts/lab.py` | CLI: `fetch`, `run --config`, `null`, `report <run_id>`, `doctor`. Runs in the background with a progress line, in chunks; an interrupted run resumes from finished chunks. |

## 4. Honesty rules (from AGENTS.md)

- No fabricated data: only real Binance klines; the null and planted-edge tests use synthetic series but only inside tests of the statistics, never presented as market data.
- Every result carries provenance (data hashes + ranges + code SHA); a result without it is not written.
- A gap in the data is a reported gap, never interpolated. Coverage before absence: "no edge" is only printed together with what was observed (symbols, bars, period).
- The lab recommends nothing and trades nothing; it labels ideas `candidate` (survived the funnel, maturity `implemented`). Promotion to `VALIDATED` for any detector stays a human decision (AGENTS.md §10).

## 5. Verification (what "done" means)

Unit/integration tests (T03 `tests/`): a no-look-ahead test (a signal known only at bar t cannot earn on bar t); fee/slippage arithmetic on a hand-computed series; gap detection and resume of a cached download (fake fetcher); split/embargo has no overlap; deflated Sharpe against a worked example from the paper; **planted edge**: a synthetic series with a known predictable component is recovered by the funnel, and **pure noise** produces survivors at about the null rate; the funnel is deterministic for a seed. Measured on this machine (i3, 3.9 GB, HDD): download size/time for the Top-20 at 15m/1h, run time of a 2,000-idea 1h screening and a 15m deep pass, peak RAM. A real first run produces a report from real data; its verdict is whatever it is.

## 6. Risks and assumptions

- Compute: the full grid on 15m is the heavy part; mitigation = two stages (cheap 1h screen, then 15m on the promising ones), chunked and resumable. Run time is a hypothesis until measured.
- Round-trip cost of 0.3 % (fees + slippage) will kill most fast ideas; that is a real finding, not a defect.
- Thresholds (60 % symbols, 30 trades, 0.95 DSR, 60/20/20) are starting values with no measured error rate; they stay configurable and are recorded in each manifest.
- One regime: two years of one market. The report says so; no claim about other regimes.
- Position-based exits only: T01's ATR stops/targets are not modelled in v1.

## 7. Open questions for the operator

1. Coins: the Top-20 by volume at run time, plus any coins the bot trades (default yes).
2. If the real result is "no edge", the next step is the learning loop on a smaller, honest target (cost-aware exits, filters on the existing T01 signal) rather than new strategies — confirm that direction when the first report exists.
