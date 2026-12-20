# order-bit-block — research notes (2026-12-19)

> Product name chosen by the operator for the crypto version of the order-block idea (agent id stays `A009`).
> Design: `docs/superpowers/specs/2026-12-19-a009-crypto-order-block-board-design.md` · Plan: `docs/superpowers/plans/2026-12-19-a009-order-block-board.md`.
> First reference: `docs/research/order-block-com/` (the commercial NSE product).

## 1. Market Lab — the open-source reference (github.com/heysanjeevv/market-lab)

Read with the public GitHub API and `raw.githubusercontent.com` (view only; nothing cloned, installed or run).

| | |
|---|---|
| What | "NSE market dashboard you run on your own computer": Smart Money board, Sector Map, charts with order blocks / fair-value gaps / structure / liquidity, minute-by-minute Replay, plain-language research notes, Swing Lab (23 swing strategies, backtest you run yourself) |
| Licence | **MIT** (copy allowed with the copyright notice; we copy nothing) |
| Size / activity | 59 files, Python (numpy, pandas, tzdata, websocket-client); 411 stars, 172 forks; created 2026-11-03, last push 2026-12-18 |
| Data | NSE public site, Yahoo Finance, Google News RSS, Wikipedia; optional 12 Indian broker APIs with the user's own keys (stored locally, "contains no code that places orders") |

**Why it matters:** it is a working open-source cousin of order-block.com, so its code shows how the same ideas are implemented and where they differ.

| Topic | Market Lab (`sm/`) | order-block.com (stated) | Our choice (order-bit-block) |
|---|---|---|---|
| Strength | `disp = (ltp/open − 1)·100 ÷ a normal day's range` (default 2.0 % if unknown); bull = move > 0 sorted by `disp`, bear = the rest; **no 2× one-sidedness filter** | same formula **plus** a 2× one-sidedness filter (else 0) | vendor formula + filter, day range as ADM |
| Swings | fractal pivot, `n = 3`, equal highs count, known `n` bars later (`confirmed_at`) | not stated | `n = 3`, strict, known `n` bars later |
| Break | close beyond the last confirmed swing, each swing used once; **BOS** with the trend, **CHoCH** against it | close beyond swing or first-15-min range | same + opening range; label recorded |
| Order block | for each break, walk back ≤ 15 bars from the break candle to the **first opposite-colour candle** (may be a mid-leg pullback); tested / broken flags; **no displacement or gap requirement** | last opposite candle before a forceful move; the move must leave a gap or travel ≥ one average candle | `base` rule default, `last_before_break` variant, displacement required — both pre-registered |
| Liquidity | previous-day high/low and opening-range sweeps, VWAP by day; `buyers_pct` = share of volume on up-candles (crude) | swings not yet closed beyond, day high, open gaps | adds equal-high pools; **real taker flow** replaces the crude `buyers_pct` |
| Evidence | none published; Swing Lab backtests are for the user to run | none published | placebo-controlled study + forward shadow ledger |
| Replay | rebuilds any saved day from 5-minute bars, frames cached | — | offline replay runs the **same** zone code as the live board |

Things worth borrowing as *ideas* (not code): the replay-as-a-frame idea, structure reads only for the 40 board coins (≈ 25 ms per stock), sector chips that light up member stocks, honest "tested with a real account: not yet" labelling.

## 2. Live "who is buying / selling the top 20" prototype

`flow_snapshot.py` (this folder; stdlib only, public read-only endpoints, no keys) builds per coin: net taker flow (futures 1 h/4 h/24 h, spot 4 h/24 h), OI change, top-trader long/short ratios, funding, Coinbase premium, and five sign votes. Snapshots kept as JSON: `snapshot-…-volume-top20.json` (top 20 by Binance volume) and `snapshot-…-marketcap-top20.json` (top 20 by market cap with a Binance USDT perp). A first run (16:10 UTC) is superseded: it compared the top-trader *position* ratio with the all-accounts *account* ratio, which are different measures.

**What it cannot do:** identify institutions, whales or smart money. Taker flow = aggressive buyers minus aggressive sellers on **Binance only**; every trade has both a buyer and a seller; flow is partly a *result* of the price move; the top-trader ratio is Binance's own top accounts by margin. 026's own whale study (2026-12-02) found whale features added nothing for prediction. Farside's ETF tables returned HTTP 403 (bot protection) and were not scraped; CoinShares' fund-flow page shows only headline numbers (weekly flows ≈ +$1.03 B, Bitcoin ≈ +$790 M, YTD ≈ $188 B — page text, last-update date not shown).

**Reading at 2026-12-19 16:14 UTC (market-cap top 20, 4 h window, futures net taker):**
- Most net buying in dollars: ETH +$24.9 M, SOL +$6.8 M, DOGE +$1.9 M. Most net selling: BTC −$17.5 M, HYPE −$6.2 M, NEAR −$3.1 M.
- Caution on the first two: ETH and SOL taker buying came with spot taker *selling* (−$3.6 M, −$1.1 M) and flat-to-falling OI — derivative-led, possibly shorts closing. BTC taker selling came with a steady price and rising 24 h OI (selling absorbed).
- Multi-signal agreement: only DOGE scored +4 (futures and spot flow positive, OI +1.3 % with price up, top accounts more long than the crowd); the most negative coins scored −1. No coin showed a strong multi-signal "selling" read.
- 24 h futures net taker: ETH +$97 M, BTC +$43 M, SOL +$32 M; HYPE −$11.5 M, BNB −$4.5 M, NEAR −$3.9 M, UNI −$3.6 M.
- Coinbase premium near zero (BTC −0.09 %, ETH −0.02 %): no unusual US-spot demand signal. Funding ≈ +0.01 % (the neutral baseline) on the majors.
- Stability: DOGE ranked first in all three runs 2–4 minutes apart; dollar leaders/laggards (ETH, SOL / BTC, HYPE, NEAR) repeated; the lower ranks reshuffled.
- Thin coins (TRX, XAUT, CC: under $100 M of 24 h volume) show large ratios on tiny dollars — ignore the ratio there.

Not investment advice; a snapshot of public proxies for a human to look at.
