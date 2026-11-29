# A005 Market Data: audit, research aur chunked plan

- **Date:** 2026-11-29 · **Status:** draft, operator approval pending · **Code changes:** abhi kuch nahi
- **Pichla spec:** [A005 feed + T01 wiring](2026-11-04-a005-market-feed-and-t01-wiring-design.md)

## 1. Intent

Operator ne kaha: A005 par proper kaam shuru karo; docs padho, kamiyan check karo, enhancement karo, research ke saath chunked plan banao.

**Maqsad (meri samajh, galat ho to batao):** A005 ka data aur events itne bharosemand hon ki T01 aur aage ki R-team unpar tik sake.

**Non-goals:** koi order/key path, LLM, T01 ke entry rules me badlav, bina measurement ke detector ko `validated` bolna.

**Anti-goal:** naye features add ho jayein par data kabhi-kabhi jhooth bolta rahe.

## 2. Aaj ki haalat (2026-11-29 ko verify kiya)

| Cheez | Haalat |
| --- | --- |
| Code | `main` me merged; ~700 lines (core + CLI); Binance spot, Top-20 + watchlist |
| Tests | `pytest agents/A005_Market_Data_Intelligence` = **84 passed** |
| `doctor` | Binance REST HTTP 200; `live.json` **STALE ~20 din**; phir bhi `doctor: OK` |
| Daemon | Aakhri snapshot `2026-11-09T07:04Z`, usme `feed.state` abhi bhi `"live"` |
| Event log | 227 files, 246 events (196 burst, 50 thin), 7 aur 8 Nov ke |
| Registry | `partial`, `runtime_verified: false` |

## 3. Kamiyan

### P0: data ya claim galat ho sakta hai

| # | Kami | Saboot | Jagah |
| --- | --- | --- | --- |
| G1 | Disconnect ke gap ko "zero volume, same price" bars se bhar diya jata hai (900 s tak). Jo dekha hi nahi, wo observed ban jata hai | Probe: steady data par z=0.43; 290 s outage ke baad **bilkul normal** volume par z=**6.47** (threshold 5, yani jhootha burst). Saath me `vol_1m=0.0`, `ret_1m=0.0` | `core/state.py::on_kline` |
| G2 | Staleness kline aur depth ke liye ek hi hai. Depth band ho aur kline chale to purani book "fresh" dikhegi | Code padhkar (live reproduce nahi kiya) | `core/state.py`, `core/snapshot.py` |
| G3 | Relay har event par `coverage.complete: True` hard-code karta hai, reconnect ke turant baad bhi | Code | `bootstrap/relays/a005.py::to_envelope` |
| G4 | Naam `volatility_burst`, measurement **volume** burst ka z-score | Code + manifest note | `core/events.py`, `config/events/` |
| G5 | `realized_vol` adhoori window par bhi value deta hai; `rel_strength_vs_btc_1m` BTC ki staleness nahi dekhta | Pichli review me deferred, ab bhi code me | `core/features.py`, `core/snapshot.py` |

### P1: signal quality aur operations

| # | Kami | Saboot |
| --- | --- | --- |
| G6 | BURST threshold unmeasured aur mean/std par, jabki volume heavy-tailed hota hai | 196 me se 22 events z>20, 9 z>100, max **8877**. Itne bade z ki wajah abhi confirm nahi (shayad lagbhag-flat history) |
| G7 | THIN ek-do tick ke spread par fire hota hai; koi absolute floor nahi | 50 me se **40** events me spread 1 bps se kam |
| G8 | A005 sirf Electron app se chalta hai; band ho to pata nahi chalta | 20 din se band |
| G9 | `doctor` stale data par bhi exit 0 | Aaj ka run |
| G10 | `memory/event_log/` kabhi prune nahi hota (aapka rule: bharta rehne wala store nahi) | supervisor ka `prune` sirf bus ka hai; pichle sample se andaza ~700 files/din |
| G11 | Ek hi endpoint (`stream.binance.com`), koi fallback nahi | Code |
| G12 | Network-cut test, 600 s re-run, live paper exit baaki | BUILD_LOG 2026-11-06 |

### P2: docs aur consumers

| # | Kami |
| --- | --- |
| G13 | `docs/teams/` (4 files, gap register G-A-01/02) abhi bhi A005 ko "README-only" kehte hain |
| G14 | `PROJECT_STATE.md` "NOT merged" kehta hai, jabki branch `main` me hai |
| G15 | `sources/README.md` me S002 (Binance API) "⬜" hai, jabki use ho raha hai |
| G16 | Events ko librarian file karta hai, **use koi nahi karta**. R-team ko OHLCV history chahiye jo A005 nahi deta |

## 4. Research

| Sawal | Jawab | Plan par asar |
| --- | --- | --- |
| Gap REST se bhar sakte hain? | Haan. `interval=1s` klines `api.binance.com` aur `data-api.binance.vision` dono se is machine par HTTP 200 | Backfill possible |
| Bina trade wale second par bar aata hai? | REST me haan (volume 0, trades 0). WS par yahi hota hai, ye **assume** hai, C1 me check | Missing second = shayad unobserved |
| Burst ko history par test kar sakte hain? | Haan. `data.binance.vision` par 1s kline zips hain (BTCUSDT, 1 din = 2.3 MB). 2025 se spot timestamps **microseconds** me | C4 offline ho sakta hai |
| Thin ko history par? | Nahi mila. Spot `bookDepth` URL 404; official repo me spot ke liye klines/trades/aggTrades hi listed | THIN sirf aage ke live data se measure hoga |
| WS limits | Connection 24 h me katta hai; 1024 streams tak. Market-data-only host `data-stream.binance.vision` | Hum 40 streams par, theek; G11 ka fallback mil gaya |
| Volume anomaly ka method | Median/MAD heavy-tailed data ke liye aam hai; din ke time-pattern ko hatane ki salah. Crypto par mean/std se behtar hone ka **koi seedha saboot nahi mila** | Andha switch nahi; C4 me dono compare |

Disk: F: par 134 GB khali.

Sources: [Spot WS streams](https://developers.binance.com/docs/binance-spot-api-docs/web-socket-streams) · [Market-data-only URLs](https://developers.binance.com/docs/binance-spot-api-docs/faqs/market_data_only) · [binance-public-data](https://github.com/binance/binance-public-data/) · [MAD outlier use, arXiv 2510.00669](https://arxiv.org/pdf/2510.00669) · [Over-flagging in crypto, arXiv 2503.08692](https://arxiv.org/abs/2503.08692) · [Jump seasonality, Springer](https://link.springer.com/article/10.1007/s42521-024-00116-1)

## 5. Approaches

| | Kya | Fayda | Nuksaan |
| --- | --- | --- | --- |
| **A. Pehle sach, phir measure, phir failao (recommended)** | G1-G12 fix, detectors measure, uske baad consumers | Chhote diffs, existing code reuse, har claim ke peeche number | Naya "feature" der se dikhega |
| B. Pehle expand | Multi-exchange, equities/FX, history store, zyada features | Zyada data jaldi | Jhoothe gap data par imarat; consumer abhi hai hi nahi |
| C. Library par rewrite (cryptofeed / ccxt pro) | Feed layer badlo | Multi-exchange sasta | Chalta code phenkna, nayi dependency, A005 ka architecture test `ccxt` ban karta hai |

**Meri pick: A.** Approval pending.

## 6. Chunks

Har chunk alag session aur alag commit: test pehle (RED, GREEN), phir docs + BUILD_LOG. Har chunk shuru karne se pehle uska step-by-step implementation plan banega.

### C1: Data sach bole (G1, G2, G5) · sabse pehle
- 5 s se bada gap: us symbol ke bars aur spread history clear, features `None` jab tak window dobara na bhare. REST backfill tabhi, jab ye ~5 min ki chuppi sach me chubhe.
- Kline aur depth ka alag timestamp; depth stale to book fields `None`.
- Adhoori window par `None`; BTC stale to relative strength `None`.
- 10 minute live WS par check: bina trade wale second ka message aata hai ya nahi (5 s wali limit isi par tiki).
- **Done:** upar wala probe regression test bane (outage ke baad koi burst nahi); T01 ke tests waise hi pass (`live.json` schema 1 rahe).

### C2: Event ka claim imaandaar (G3, G4) · C1 ke baad
- Event me `observed_window_s` aur input numbers (recent volume, baseline mean/sd, sample count); relay `complete` isi se tay kare.
- `a005.market.volatility_burst` ko `a005.market.volume_burst` karna (relay, schema, manifest, librarian test). Purane bus events jaise hain waise rahen.
- **Done:** adhoori window wala event `complete: false`; ek event ko sirf uske numbers se dobara calculate kiya ja sake.

### C3: Chalu rahe aur khud bataye (G8-G12) · C1 ke saath bhi ho sakta hai (files alag)
- `doctor --require-live` stale par exit 1.
- `bootstrap/prune.py` me event_log retention: 14 din se purana **aur** relay cursor se peeche wali files hi.
- Connect fail ho to `data-stream.binance.vision` try karo.
- Autostart (decision D3).
- Network-cut test, 600 s measurement, live paper exit; sab pass ho to `runtime_verified: true`.
- **Done:** measured numbers BUILD_LOG me; internet band-chalu karke recovery dekhi gayi.

### C4: Detectors measure karo (G6, G7) · C1, C2 ke baad
- Replay harness: 1s kline zips, wahi `features.py` aur `EventDetector` (duplicate logic nahi).
- Run se **pehle** label likho: "burst ke baad agle 60 s ki realized vol, usi symbol ke trailing 95th percentile se upar".
- Mean/std vs median/MAD; threshold train hisse par chuno, holdout par ek hi baar parkho; base rate ke saamne hit rate, per symbol.
- THIN: absolute spread floor add karo; label aur forward-measurement alag se, tab tak `implemented`.
- **Done:** error-rate report. Edge na mile to wahi likho; detector muted rahe ya hata diya jaye.

### C5: Docs sahi, phir agla consumer (G13-G16) · docs wala hissa kabhi bhi
- Teams docs, gap register, PROJECT_STATE, sources registry, A005 README update.
- G16 par alag design: R02/R05 banate waqt OHLCV chahiye hoga; pehle T03 `core/lab/data.py` downloader reuse karne par socho, A005 me doosra store mat banao.

**Order:** C1 → C2 → C4, aur C3 parallel/baad me; C5 docs saath-saath.

**Abhi nahi:** multi-exchange (jab A013 bane), equities/FX (alag feed, alag agent-level faisla), A005 events par T01 ka action (pehle validated detector).

## 7. Operator ke faisle

| # | Sawal | Meri default salah |
| --- | --- | --- |
| D1 | Approach A theek? | Haan |
| D2 | `volatility_burst` → `volume_burst` rename? | Haan, abhi consumer sirf librarian |
| D3 | A005 app ke bina bhi chale? Windows Task Scheduler (at logon) system setting badalta hai | Pehle sirf app + `doctor --require-live`; scheduler aapke haan par |
| D4 | C4 ke liye public data download: 5 symbols × 30 din, andaza 400 MB se kam | Haan; download se pehle exact list dikhaunga |

## 8. Risks aur assumptions

- `main` par A003 ka uncommitted kaam pada hai, kuch shared docs (`PROJECT_STATE.md`, `BUILD_LOG.md`, `docs/teams/`) samet. A005 ka kaam shuru karne se pehle wo commit ho, warna conflict.
- G1 se pehle ke 246 events me se kitne gap-fill se bane, pata nahi; unhe calibration data **mat** maano.
- 5 s gap limit aur 14 din retention starting values hain, measured nahi.
- G2 aur G11 live reproduce nahi kiye.
- C4 ka label ek choice hai; doosra label doosra result de sakta hai.
