# A005 — Market Data Intelligence

> **Status: partial** — live feed, snapshot, derived events, CLI and tests exist
> (`status: partial` in `agent.yaml`). Read-only, trust level 1, `execution_enabled: false`.
> Detectors are `implemented` (unmeasured) — they record, nothing acts on them.

**Layer:** Data / Ingestion · **Markets:** crypto spot (Binance public data)

## What it does
Holds one Binance WebSocket for the Top-20 USDT pairs by 24 h quote volume plus
`data/market/watchlist.json`, using `<pair>@kline_1s` and `<pair>@depth20@1000ms`.
Once a second it derives per-symbol microstructure features (order-book imbalance,
spread and its 15 min median, volatility, taker flow, volume z-score), overwrites the
live snapshot, and records two derived events on state **entry** only:

- `a005.market.volatility_burst` (`DET-MKT-BURST-01`)
- `a005.market.liquidity_thin` (`DET-MKT-THIN-01`)

Events carry the numbers they were built from (`measured`) and make no claim beyond them.

## Run
```
python -m agents.A005_Market_Data_Intelligence.cli run        # daemon (single instance, OS lock)
python -m agents.A005_Market_Data_Intelligence.cli doctor     # config, Binance REST and live.json freshness
python -m agents.A005_Market_Data_Intelligence.cli snapshot   # print the current live snapshot
```

## Files
| Path | Role |
| --- | --- |
| `data/market/live.json` | live snapshot, **overwritten** every second (never appended) |
| `data/market/watchlist.json` | **read** only — operator-chosen extra symbols |
| `data/market/a005.lock` | single-instance lock (never written to) |
| `memory/event_log/` | durable derived-event log (events only; raw ticks are never persisted) |
| `config/a005.yaml` | thresholds, windows, cooldown |

## Honest limits
- Detector thresholds are unmeasured placeholders; no backtest has put either detector at `validated`.
- "1 s" means about once a second: the snapshot tick is best-effort, and a stale snapshot
  (`as_of` older than 5 s) must be treated as no data.
- Binance public streams only; no private endpoints, keys, orders or wallets exist in this agent
  (enforced by `tests/test_architecture_a005.py`).
- `runtime_verified` stays `false` in the registry until a live run is verified.
