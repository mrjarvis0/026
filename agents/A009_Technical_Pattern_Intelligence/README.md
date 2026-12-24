# A009 — Technical Pattern Intelligence (flow view and structure marks built, rest specified)

> **Status: partial.** Only the **flow view** exists (2026-12-22). Chart patterns, order-block zones and the board are
> in the design (`docs/superpowers/specs/2026-12-19-a009-crypto-order-block-board-design.md`) but not built.
> A-series, read-only: public market data only, no key, no order path (`tests/test_a009_architecture.py` proves it).

## What is built
`python -m agents.A009_Technical_Pattern_Intelligence.cli flow` (the supervisor runs it every 30 minutes) writes two files for the app's Home screen:

| File | Contents |
|---|---|
| `data/home/flow.json` | Net taker dollars (taker buys minus taker sells) for the top 200 Binance USDT spot coins over 1 h, 4 h, 24 h and 7 d, from finished hourly candles only; bought / sold totals, coin counts, three market-cap tiers (top 20, 21 to 100, 101 to 200), a 24-point running total per coin, and which coins failed. |
| `data/home/toptraders.json` | Binance futures `topLongShortPositionRatio` (the top traders' long share of positions) per coin that has a USDT perpetual, plus a plain mean over the top 20 coins. A **proxy**: never validated. |

Sources: Binance public REST (`data-api.binance.vision`, fallback `api.binance.com`; `fapi.binance.com` for the perpetuals), CoinGecko's keyless markets list for the market-cap rank. If CoinGecko does not answer, tiers fall back to 24 h volume and the file says so.

## Structure marks (2026-12-22)
`python -m agents.A009_Technical_Pattern_Intelligence.cli structure BTCUSDT 1h` (15m, 1h, 4h, 1d; add `perp` for the USDT perpetual) prints JSON for the
last 300 finished candles: fair value gaps with their state (open, touched, half, filled), swings (HH LH HL LL), trend,
breakouts (a close, not a wick) and the 50 / 61.8 % lines of the last leg. Code: `structure.py`, shared with the backtest.

**Measured (`research/fvg/REPORT.md`):** price returns to a gap as often as to a fake zone with no gap (1h: 75 % in 10
candles, 88 % in 50). Fibonacci adds nothing. A broken level holds a retest about 30 % of the time (15m: 3 points above
a fake level). Shown on the app's Market screen (switch "FVG").

## Liquidity marks (2026-12-23)
The same command also prints `liquidity`: yesterday's and last week's high and low (UTC, finished periods only), equal
highs and lows, the three nearest untouched swings on each side, and sweeps (a wick past a level that closes back on that
or the next candle). Code: `liquidity.py`, shared with the backtest; rules: `docs/rules/02-liquidity.md`. One extra
request for 60 daily candles; if it fails the other marks stay and `liquidity_note` says what is missing.

**Measured (`research/liquidity/REPORT.md`, 200 coins, 2 years):** trading sweeps loses after fees on 1h and 4h and does no
better than the same candle without a level; the full setup (sweep, fast break, gap) is about zero. No detector, nothing
may alert. Shown on the Market screen (switch "Liquidity", on by default).

## The rule engine (2026-12-23)
`rulebook/` turns docs/rules (379 rules) into code: 252 rules speak, the other 127 have a reason in
`config/rules/rules.json`. `python -m agents.A009_Technical_Pattern_Intelligence.cli rules BTCUSDT 1h [perp]` asks them all
about one coin (public candles, BTC beside it, funding on the perpetual).

- `series.py` one coin on one timeframe and the shared arithmetic; `rules_price.py` shapes (S L Z V G C P W E H M);
  `rules_math.py` formulas (I J O K Q N D F B X); `engine.py` the reading, the verdicts and the permission.
- A rule is a function from candles to +1, -1 or 0 per candle. None may look ahead: a test cuts the chart at four places
  on three timeframes and compares every rule.
- **Permission.** `engine.may_trade(rule, timeframe)` works out the pass rule again from the exam's numbers
  (`research/rules/results.json`). There is no flag to edit. Without a pass a rule is a witness, nothing more.
- No key, no network, no file writing, no order in `rulebook/` (a T01 test reads the source for it).
- Who uses it: the app's Rules tab, and T01, which writes the witnesses into each paper trade's diary
  (`backend/safety/rule_book.py`). It is a library call, like T01's T03 veto, not a message on the bus.
- New rule: write it in docs/rules, code it with the same id, run the exam (`research/rules/exam.py`), then
  `research/rules/publish.py` for `docs/rules/STATUS.md`.
The operator's name for this strategy is **FVG** (elsewhere: the Smart Money Concepts fair value gap retest).

**Traded (part 2 of the report):** entry at the gap, stop beyond it, target 2R, loses after fees on every timeframe on
14 coins (-0.06 to -0.44 R a trade; about zero before fees). Two coins never seen (HOMEUSDT, 龙虾USDT) say the same
except 42 daily trades, too few to count. The "beats a fake zone" rule also passes on random prices
(`check_random.py`), so it is not evidence.

## Rules it keeps
- Measurements, not advice. Taker flow is partly caused by the price move, and the 2026-12-02 whale study found no predictive value: it is context for a human, never a signal.
- Only finished candles count (the forming hour would understate the last hour). A coin with a shorter history than a window has no number for that window.
- A weight guard on Binance's own counter (`x-mbx-used-weight-1m`) stops requests when half the minute is used.
- Tests: `python -m pytest agents/A009_Technical_Pattern_Intelligence/tests -q` (offline, recorded responses in `tests/fixtures/`).

## Not built
Alerting detectors, order-block zones, the UP/DOWN board, OI change next to price, the Coinbase premium, the placebo study. Each needs the operator's answers listed in the design.
