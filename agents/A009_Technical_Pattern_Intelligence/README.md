# A009 — Technical Pattern Intelligence (flow view built, rest specified)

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

## Rules it keeps
- Measurements, not advice. Taker flow is partly caused by the price move, and the 2026-12-02 whale study found no predictive value: it is context for a human, never a signal.
- Only finished candles count (the forming hour would understate the last hour). A coin with a shorter history than a window has no number for that window.
- A weight guard on Binance's own counter (`x-mbx-used-weight-1m`) stops requests when half the minute is used.
- Tests: `python -m pytest agents/A009_Technical_Pattern_Intelligence/tests -q` (offline, recorded responses in `tests/fixtures/`).

## Not built
Pattern detectors, zones, the UP/DOWN board, OI change next to price, the Coinbase premium, the placebo study. Each needs the operator's answers listed in the design.
