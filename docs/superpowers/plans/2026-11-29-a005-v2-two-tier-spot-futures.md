# A005 v2: Top-50 spot + futures, selected coin ka full data

## Context
Operator chahta hai ki A005 Top-50 coins ka live market data chalaye (spot, futures), lekin
**sab ka full data ek saath nahi**: jo coin select ho sirf uska poora data, baaki ka sirf zaruri
(price, up/down). Aur batana tha ki agent me kya behtar ho sakta hai. Aaj A005: Binance spot,
Top-20 + watchlist, har coin ka full (`kline_1s` + `depth20`), koi futures nahi, aur audit me
data-truthfulness bugs mile (`docs/superpowers/specs/2026-11-29-a005-hardening-design.md`).

## Design: do tier
| Tier | Kaun | Kya | Kaise |
|---|---|---|---|
| **Light** | Top-50 (24h volume) | price, 24h % change, 1m up/down, 24h high/low/volume; futures: mark price, funding rate | sirf 50 coins ke `<symbol>@miniTicker` / `@markPrice` (poore market ka `!miniTicker@arr` nahi, network bachane ko) |
| **Full** | selected coin + T01 ke coins (watchlist), max 5 | spot: 1s kline, order book 20, trades (buy/sell flow); futures: book, mark/index price, funding, liquidations, open interest (REST), long/short ratio (REST) | per-symbol streams, connection khula rakhkar `SUBSCRIBE`/`UNSUBSCRIBE` |

- Coin select: dashboard ka naya `/market` page (list me click). Wahi `data/market/watchlist.json`
  likhta hai, jo A005 already har second dekhta hai (`core/symbols.read_watchlist`).
- `live.json` ke maujooda fields waise hi (T01 schema 1 padhta hai); naye fields sirf add honge
  (`light`, `futures`).
- Futures WS ab routed hai: `fstream.binance.com/market/...` aur `/public/...`; purana path
  23 April 2026 se band.
- Public data only: koi key, order, wallet nahi. Architecture test waisa hi rahega.

## Binance connectivity (is machine se, 2026-11-29)
- REST OK: `fapi` premiumIndex, 24h ticker, long/short ratio (HTTP 200). `openInterest` ek baar timeout.
- WebSocket (har ek par **ek hi** koshish):

| Endpoint | Nateeja |
|---|---|
| `stream.binance.com:9443` (**A005 abhi yahi use karta hai**) | FAIL, 15 s me handshake nahi hua |
| `stream.binance.com:443` | OK, par handshake 13.2 s (A005 ka default timeout 10 s) |
| `data-stream.binance.vision` | OK, 5.1 s |
| futures `fstream.binance.com/market` | OK, 6.0 s |

  Matlab aaj A005 jaisa hai waisa shayad connect hi na kar paye. Network dheema/flaky hai (sab
  coins ka 1.9 MB ticker download 11 s), isliye B0 sabse pehle aur data halka rakhna hai.
- `openInterest` do koshish me timeout; B3 me dobara verify, na mile to `openInterest` "unknown"
  dikhega ya `/futures/data/openInterestHist` try hoga (abhi untested).

## Build chunks (confirm ke baad, har chunk: test pehle, phir code, phir docs)
| # | Kaam | Mukhya files |
|---|---|---|
| B0 | Connectivity: `data-stream.binance.vision` pehle, `stream.binance.com:443` fallback, handshake timeout 20 s, `doctor` WS bhi check kare | `core/feed.py`, `core/symbols.py`, `cli.py` |
| B1 | Data sach bole (audit G1, G2, G5): gap par bars clear, kline/depth alag staleness | `core/state.py`, `features.py`, `snapshot.py` |
| B2 | Do tier spot: Top-50 light + selected full, live subscribe/unsubscribe | `core/feed.py`, `daemon.py`, `symbols.py`, `config/a005.yaml` |
| B3 | Futures (USDT perpetual): light + selected full | nayi `core/futures.py`, `snapshot.py` |
| B4 | Dashboard `/market`: Top-50 table, click se full view (book, chart, funding, OI) | `app/market/`, `components/MarketView.tsx`, `Nav.tsx`; `app/desk/t01/route.ts` wala allowlist-proxy pattern, `TradeChart.tsx` reuse |
| B5 | Ops + events (audit G3, G4, G7-G10): sahi naam/coverage, `doctor`, log cleanup, thin floor | `events.py`, `bootstrap/relays/a005.py`, `bootstrap/prune.py` |
| B6 | Measurement: 50 coins par CPU/RAM/lag, network-cut test; docs; `runtime_verified` | BUILD_LOG, manuals |

Detector backtest (audit C4) iske baad alag.

## Add-ons (aap chuno; default me sirf "Meri salah: haan" wale baad me banenge)
| # | Feature | Fayda | Meri salah |
|---|---|---|---|
| E1 | Multi-timeframe candles (1m, 5m, 15m, 1h, 4h, 1d) + EMA/RSI/VWAP selected coin ke | trading view ka asli base | haan |
| E2 | Market overview: top gainers/losers, kitne coin up/down, BTC ke saamne strength | ek nazar me market ka mood | haan, sasta (light data se) |
| E3 | CVD (kharid-bech ka running farq) + bade trades (whale prints) selected coin par | dabav kis taraf | haan |
| E4 | Order book walls aur depth | support/resistance jaisi deewaren | haan |
| E5 | Futures basis + funding/OI/liquidation alerts | leverage ka khatra | data haan; faisla/alert A017 ka kaam |
| E6 | User ke price alerts (desktop notification) | screen dekhte rehna nahi padega | baad me |
| E7 | 1m candle history disk par (limit ke saath) | backtest, R-team | baad me; "bharta rehne wala store nahi" rule |
| E8 | Doosre exchanges (Bybit, OKX) | arbitrage, cross-check | abhi nahi |

## Seema (jo ye nahi karega)
Buy/sell salah nahi, koi order nahi. "Up/down" = naapa hua badlav, bhavishyavani nahi.
Stocks/forex nahi. Coin-M futures, options, margin nahi (sirf spot + USDT perpetual).

## Verification
- `python -m pytest agents/A005_Market_Data_Intelligence bootstrap security tests/test_architecture.py agents/T01_Smart_Binance_Intelligence/tests -q`
- Fake-socket tests: subscribe/unsubscribe, tier badalna, gap, futures parse.
- Live 10 min run: 50 light + 1 full, `live.json` rate, CPU, RAM; coin badalne par full data
  kitne second me aaya.
- Browser pane me `/market` click-through + screenshot.

## Risks
- Is laptop (i3, 3.9 GB, HDD) par 50 coins ka load naapa nahi gaya.
- `main` par A003 ka uncommitted kaam hai; build alag worktree/branch me, shared docs baad me merge.
- Binance India me kabhi-kabhi block/slow; tab A005 "down" bolega, data nahi banayega.

## Built 2026-11-29: where it differs from the plan above
- The dashboard writes `data/market/selected.json`, not `watchlist.json`: T01 rewrites the latter and would erase the choice.
- One click selects exactly one coin (BTC stays full as the benchmark, T01's coins stay full).
- No separate trade stream: buy/sell flow comes from the taker-buy volume inside the 1 s klines.
- Light price unknown after 60 s of silence (not 10 s): quiet top-50 coins went 43 s without an update.
- Add-ons E1-E8 are not built.

Later the same day: E2, E3, E4 built and E1 confirmed in the reused chart (BUILD_LOG, second 2026-11-29 entry).
