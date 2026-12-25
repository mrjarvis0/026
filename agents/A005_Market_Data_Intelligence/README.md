# A005 — Market Data Intelligence

> **Status: partial** — read-only, trust level 1, `execution_enabled: false`.
> Detectors are `implemented` (error rate never measured): they record, nothing acts on them.

**Layer:** Data / Ingestion · **Markets:** crypto spot + USDT perpetual futures (Binance public data)

## What it does
Two tiers, once a second into `data/market/live.json`:

| Tier | Which coins | What |
| --- | --- | --- |
| **Light** (`light`) | Top 50 USDT pairs by 24 h volume | price, 1 min and 24 h change, direction, 24 h high / low / volume |
| **Full** (`symbols`) | BTC (benchmark) + the coin selected on `/market` + T01's coins, at most 5 besides BTC | 1 s klines and order book: spread, imbalance, volatility, taker flow, volume z-score, strength vs BTC |
| **Futures** (`futures`) | USDT perpetual of the same coins | light: mark, index, basis, funding; full: also order book, liquidations (5 min), open interest, long/short account ratio |

A coin changes tier on the open connection (subscribe / unsubscribe), without losing the others' history.

Full-tier coins also carry:
- `flow`: aggressive buys minus sells (1 min, 5 min, running up to 15 min) and orders of $100k or more.
  Binance trade ids are consecutive, so one missed trade restarts it.
- `depth_profile`: the largest resting orders and the USD within 0.2 % and 1 % of mid, from a
  1000-level book polled every 20 s. A band the book does not reach is `null`.

### Turbulence meter (full-tier coins, field `turbulence`)
Size of movement only, never a direction.
- **Number:** range (high / low - 1) of the last 24 closed 1 h candles (public REST klines).
- **Level:** against the coin's own last 730 days: calm (< 50 %), normal (50-80 %), high (80-95 %),
  very high (>= 95 %).
- **Record shown with it:** after hours at this level, how often a move of `meter_move_pct` (3 %) either
  way came within 4 h, and how often it comes after any hour. Under 90 days of history: no meter. A level
  seen on fewer than 20 separate days: no frequency.
- **Checked** (`research/improve/meter_check.py`, 10 big coins, 2023-2026, each year measured with the
  730 days before it): levels rose in order every year and high-and-above beat calm in 40 of 40
  coin-years. The stated percentage drifts: "very high" had said 75.7 % before 2023 and 53.5 % happened
  (2024: 57.8 / 54.9, 2025: 43.4 / 45.6, 2026: 49.2 / 43.2). That data had been looked at before, and
  other coins in the Top-50 were not checked.
- It is the plain rule no model in `research/` beat. It raises no event and nothing acts on it.

### Crowding (every perpetual, field `crowding`)
How unusual three values are **for this coin**: funding (last 90 days), the 24 h change of open interest and the long/short
ratio of all accounts (last 30 days). `above_pct` = share of the coin's own past below the present value; `high` / `low` = at
least 95 % of it below / above. Read once an hour from Binance's public lists, no key.
- **Measured** (`research/positioning/REPORT.md`, 24 coins, two years): only a jump of open interest has a sequel. The next
  day is bigger than usual in 47 of 100 cases, against 38 after any hour. No state says up or down.
- So only that one is an event; the others are shown and claim nothing.
- From the dropped agent A017 (its plan is in git before 2026-12-25). Not built: a "cascade risk" flag (no free history of
  liquidations to measure it with), other exchanges (`api.bybit.com` is not reachable here).

`overview` summarises the Top-50: coins up / down over the last minute, median 24 h change, how many
do better than BTC, biggest movers.

Three derived events, recorded on state **entry** only:
- `a005.market.volume_burst` (`DET-MKT-BURST-01`), full-tier coins
- `a005.market.liquidity_thin` (`DET-MKT-THIN-01`), full-tier coins
- `a005.market.open_interest_jump` (`DET-MKT-OIJUMP-01`), every perpetual; about 3 per coin and month

Each carries the numbers it was built from (`measured`) and `observed_window_s`.

## What "unknown" means here
A value is `null` rather than old or guessed:
- a stream silent for 5 s hides its own values (klines and order book separately);
- a gap longer than 5 s restarts the 1 s window, so volatility needs 60 s and volume z 5 min again;
- light prices are unknown while the feed is down, or after 60 s of silence (Binance pushes the ticker
  only on change);
- liquidations are reported with `observed_s` and `lower_bound` (Binance pushes at most one per second);
- a coin with no USDT perpetual has no futures row;
- `crowding` is `null` until its first hourly reading and after 3 h without one; each part is `null` with less than 20 days
  of past (funding: 30).

## Run
```
python -m agents.A005_Market_Data_Intelligence.cli run                    # daemon (single instance, OS lock)
python -m agents.A005_Market_Data_Intelligence.cli doctor                 # config, REST, each spot and futures stream, live.json
python -m agents.A005_Market_Data_Intelligence.cli doctor --require-live  # ... and fail if the daemon is not delivering
python -m agents.A005_Market_Data_Intelligence.cli snapshot               # full coins, Top-50 overview, futures
python -m agents.A005_Market_Data_Intelligence.cli replay --data <folder> # measure the burst detector on 1 s kline zips
```
Dashboard: `/market` (`dashboard/frontend/app/market/`) — click a coin to give it full data.

## Files
| Path | Role |
| --- | --- |
| `data/market/live.json` | live snapshot, **overwritten** every second (never appended) |
| `data/market/selected.json` | read; written by the `/market` page |
| `data/market/watchlist.json` | read; written by T01 (its symbol and open positions) |
| `data/market/a005.lock` | single-instance lock (never written to) |
| `memory/event_log/` | derived events only; `bootstrap/prune.py` deletes relayed files older than 14 days |
| `config/a005.yaml` | tier sizes, futures on/off, detector thresholds |

## Honest limits
- No detector is `validated`. THIN's thresholds are unmeasured; BURST was measured once (below).
- Events cover only full-tier coins, so far fewer than before the two tiers.
- A stale snapshot (`as_of` older than 5 s) must be treated as no data, whatever `feed.state` says.
- Light 24 h change uses the stream's own 24 h open. Binance REST reports a slightly different one
  (up to about 0.2 points on BTC, 0.7 on a fast coin, seen 2026-12-03).
- Large orders of $100k+ list only the newest 10.
- Contracts listed as `1000XXXUSDT` are shown per coin (price, book sizes, open interest); other
  multipliers are not mapped.
- Resting orders can be cancelled at any moment: `depth_profile` is not support or resistance.
- BURST replayed on real history (2026-12-04: 1 s klines, BTC ETH SOL XRP DOGE, 2026-10-29..11-27;
  threshold chosen on the first 21 days, judged on the last 9). "Hit" = volatility of the next 60 s above
  the trailing hour's 95th percentile (about 6.2 % of all seconds).
  - Live setting `burst_z: 5`: 15.0 % of 3,693 events hit (12-20 % per coin), about 82 events per coin
    per day.
  - Chosen on train, `z >= 20`: 22.6 % of 469 events hit, about 10 per coin per day. Beats the base rate.
  - So 77-85 % of events are followed by nothing unusual. It was not compared with a plain
    recent-volatility rule, so much of the lift may just be volatility clustering. Median / MAD z was
    worse (8.4 %). It stays `implemented`; the threshold is unchanged.
- THIN cannot be replayed (no public spot order-book history was found).
- Public endpoints only; no keys, orders or wallets exist in this agent
  (`tests/test_architecture_a005.py`).
- The daemon is started by the desktop app or by hand; nothing else keeps it alive.
- `runtime_verified` stays `false` in the registry: see `BUILD_LOG.md` for what is still unverified.
