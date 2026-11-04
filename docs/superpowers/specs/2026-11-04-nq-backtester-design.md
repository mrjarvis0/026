# NQ 1-minute data + cost-aware backtester — design

- **Date:** 2026-11-04
- **Status:** design approved in chat by the operator; this spec awaits written review.
- **Tag:** BUILD-NEW (`research/nq/`). No existing file is modified.

## Goal

Give the operator (1) ~15 years of 1-minute Nasdaq-100 E-mini (NQ) futures bars and
(2) a backtester whose results are **net of fees and slippage**, with gross vs net
shown side by side. The strategy is pluggable; one simple sample strategy ships only
to exercise the engine.

## Non-goals (YAGNI, add on request)

Limit orders, intrabar stops/targets, portfolio/multi-symbol, parameter optimiser,
live/paper trading, any change to T01–T03 or A005. This is research tooling: it
places no orders and touches no execution gate.

## Data

- Source: Databento, dataset `GLBX.MDP3`, schema `ohlcv-1m`, symbol `NQ.c.0`
  (calendar-rolled continuous front month, **unadjusted** prices), 2010-06 to today.
  Rationale: real CME futures data; free sources do not provide 15 years of 1-minute
  futures (Yahoo ~7 days; Dukascopy is an index CFD, not futures).
- `fetch.py` calls `metadata.get_cost` first, prints the exact USD cost and bar count,
  and downloads only after explicit operator confirmation (`--yes`). The key is read
  from env `DATABENTO_API_KEY` only; never accepted on the CLI, never logged.
- Storage: `data/market/nq_1m/year=YYYY.parquet` (gitignored `data/`), columns
  `ts_event (UTC), open, high, low, close, volume, instrument_id`. One file per year so
  loading never needs the full set in RAM (machine: 3.9 GB RAM, HDD).
- Coverage report after fetch: bar count per year, gaps longer than the normal
  daily/weekend break, first/last timestamp. A negative claim ("no data") is only made
  where the window was observed.

## Engine rules

1. **No lookahead.** The strategy sees bars up to and including bar *t* and returns a
   target position (contracts, signed). The fill happens at the **open of bar t+1**.
2. **Slippage.** Each fill is moved `slippage_ticks` (default 1 tick = 0.25 pt) against
   the trader: buys fill higher, sells lower.
3. **Fees.** `fee_per_side` per contract (default **$2.10, an assumption**: commission +
   exchange + clearing + NFA; the operator's real broker rate replaces it). Charged on
   every contract filled, both sides.
4. **Roll safety.** `instrument_id` change = contract roll. The engine closes any open
   position on the last bar of the old contract and P&L is computed within one
   contract only, so the roll price gap can never become phantom profit or loss. Close
   and re-open each pay slippage and fees as normal fills.
5. **Contract spec.** NQ: tick 0.25, $20/point ($5/tick). MNQ via flag: $2/point.
6. **Sessions.** Bars are used as delivered (CME Globex ~23 h). No session filtering in
   v1; strategies can filter on timestamp themselves.

## Outputs (`run.py`)

Console + files under `data/research/nq/<run_id>/`: `trades.csv`, `equity.csv`,
`report.md`. Report: gross P&L, net P&L, total fees, total slippage cost, number of
trades, win rate, Sharpe (daily), max drawdown, per-year table, and the assumptions
used (fee, slippage, contract) printed at the top so a number is never separated from
the costs behind it.

## Layout

| File | Role |
|---|---|
| `research/nq/fetch.py` | cost quote, download, parquet write, coverage report |
| `research/nq/costs.py` | `CostModel(fee_per_side, slippage_ticks, tick, point_value)` |
| `research/nq/engine.py` | `run(bars, strategy, costs) -> Result` (numpy loop) |
| `research/nq/strategies.py` | sample EMA-cross strategy |
| `research/nq/run.py` | CLI, report writer |
| `research/nq/test_engine.py` | assert-based checks, runnable with plain `python` |

Dependencies: pandas, numpy, pyarrow (already installed); `databento` (new, needed
only by `fetch.py`; install deferred until the plan step, will be noted in BUILD_LOG).

## Tests (by execution)

1. One hand-computed round trip: known entry/exit, expected gross, fees, slippage, net.
2. Roll bar: a +500-point gap between contracts yields zero P&L from the gap.
3. Sum of per-trade fees + slippage equals the report totals.
4. No lookahead: changing bar t+1 or later never changes the signal at t.
5. Fetch is exercised against a recorded tiny sample, not the live API.

## Risks and assumptions

- Fee default ($2.10) and slippage (1 tick) are assumptions; real slippage varies with
  volatility and size. Reported as assumptions, not facts.
- `NQ.c.0` rolls on calendar rule, not volume; fills near rolls may differ from
  real liquidity.
- Databento cost is unknown until `get_cost` runs; the download is gated on it.
- Fills at next open ignore intrabar path; a fast move can fill worse than 1 tick.

## Open questions for the operator

- NQ vs MNQ for reporting (default NQ).
- Real broker fee per side (default $2.10 until told).
- `DATABENTO_API_KEY` must be set in the environment before the data step.
- Should the fetch code later move into A005 (Market Data Intelligence) once that
  agent is registered?
