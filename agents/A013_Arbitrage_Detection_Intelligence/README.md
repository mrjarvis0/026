# A013 — Arbitrage Detection Intelligence

> **Status: partial.** Recorder, verification, report and candle download are built and tested offline
> (78 tests) and `doctor --live` reached 6 of 6 verifiable exchanges. It has **not yet recorded a full day**,
> so no survival rate exists and the detector `DET-ARB-XEX-01` stays muted (`implemented`).
> A-series: read-only. It never trades; paper trading on its records is a separate agent (T05, not built).

**Design:** `docs/superpowers/specs/2026-12-06-cross-exchange-arbitrage-design.md` ·
**Plan:** `docs/superpowers/plans/2026-12-06-a013-arbitrage-recorder.md`

## What it does
Every 3 s it reads bulk prices from 6 verifiable exchanges (gate, kucoin, bitget, htx, poloniex, xt) and
screens every ordered exchange pair. A gap is only worth an order-book request if it is **proven real**:
the same contract address on a network where the buy side can withdraw and the sell side can deposit
(`core/verify.py`). Binance, OKX, Bitrue and Digifinex are watched only — they publish no usable wallet data
without a key — and their gaps are counted as `unverified`.

A verified gap at or above 0.3 % net (after both taker fees, on a $50 order-book walk) opens an
**episode**: the signal books are saved, and on the first cycle at least 2 s later the confirm books are
saved, whatever they show. One episode per gap; restarts do not duplicate it.

## Run it
```powershell
python -m agents.A013_Arbitrage_Detection_Intelligence.cli doctor          # config + data dir
python -m agents.A013_Arbitrage_Detection_Intelligence.cli doctor --live   # also: do the exchanges answer?
python -m agents.A013_Arbitrage_Detection_Intelligence.cli run             # record until stopped (one at a time)
python -m agents.A013_Arbitrage_Detection_Intelligence.cli report --hours 24
python -m agents.A013_Arbitrage_Detection_Intelligence.cli history --coins 30 --days 60
python -m pytest agents/A013_Arbitrage_Detection_Intelligence/tests -q
```
The desktop app starts `run` automatically (it refuses a second instance).

## Where things are
| Path | What |
|---|---|
| `config/arb.yaml` | every number and the exchange lists |
| `core/market.py` | the only network module (public ccxt, no keys); a dead exchange is retried after 60 s |
| `core/verify.py`, `core/books.py` | same-coin / open-wallet proof; order-book math |
| `core/cycle.py`, `core/episodes.py`, `core/store.py` | one cycle, one episode per gap, SQLite |
| `data/arb/arb.db`, `live.json`, `history/` | runtime output at the repo root (gitignored): episodes, tracked lanes with books, candles |

## Limits to know
- Taker fees come from ccxt market data; coin and USDT transfer fees are not measured here.
- One network alias is listed (`CKB`); other native coins stay `unverified_native` until added to `network_aliases`.
- A confirm book older than 120 s after its signal is stored as unmeasured, not as a confirm.
- Candles from `history` have no bid/ask, depth or wallet history: they shortlist coins, they never prove a profit.
