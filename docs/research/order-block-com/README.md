# order-block.com — everything the public site says

> Captured 2026-12-19 from the **public, logged-out** pages only (sitemap + footer links).
> The member area (`/app`, `/api/`, `/auth/`) is `Disallow`ed in robots.txt and needs a Google /
> WhatsApp login — **not opened, not scraped**. So this file describes what the site *claims*;
> nothing below was tested against a live account.
> Raw text of every page is in [`pages/`](pages/) (one `.txt` per URL, `SOURCE:` on line 1).

## 1. What it is (one paragraph)

**OrderBlock** is a subscription web terminal for **Indian intraday / F&O traders (NSE)**. Every
minute it scans all **200+ F&O stocks**, ranks them by a one-directional "strength" score, shows a
**Bullish board** and a **Bearish board** (top 20 each), and on those 40 stocks draws an **order-block
zone** and **liquidity levels** on a 5-minute chart. It says it is *data, not calls* — no buy/sell
advice. Runs in a browser on phone / tablet / desktop (nothing to install).

## 2. Company

| | |
|---|---|
| Product | OrderBlock (`order-block.com`) |
| Owner | **Options Oracle**, Gujarat, India (also runs the journal, videos, community) |
| Contact / grievance | orderblock.helpdesk@outlook.com (replies "within one working day"; grievance ack 24 h, resolve 15 days) |
| Regulatory | **Not SEBI-registered** (not an investment adviser, research analyst, portfolio manager or broker). Analytics software only; no trade execution, no access to trading accounts, no custody |
| Founders / team | Not named on the site. Blog byline is "OrderBlock Team" |
| `/bio` page (link-in-bio) | Shows "4.8/5 rating" and links to a Telegram channel `t.me/shubhamtradingcoach` and a Sensibull verified-P&L profile (`web.sensibull.com/verified-pnl/hatted-mozanite`). The site never says whose they are — **do not assume** an identity |
| Launch | v1.0 live **30 Mar 2026**; latest changelog v2.9 on **7 Oct 2026** |

## 3. Product — what members get

1. **Order Block charts** — order-block zone + liquidity levels on the strongest stocks; popup chart per stock.
2. **Liquidity Board** — Bullish and Bearish boards, ranked, refreshed every minute; rank-change markers.
3. **Market X-Ray / market picture** — every F&O stock as a dot at its day move, bullish above the line, bearish below; counts; leading/lagging sector; breadth bar.
4. **Sector flow panel** — sectors ranked by average strength, one coloured cell per stock.
5. **Trading journal** — log trades (symbol, side, qty, entry, exit, From/To dates, note, setup tag), P&L calendar heatmap, P&L by setup.
6. **Learning videos** (progress saved) and **Community** (moderated; AI screens posts for spam).
7. **Guest preview** — sign in with a WhatsApp number + 4-digit code (no Google account) to look first.
8. Light / dark theme. Board live **09:15–15:30 IST** on trading days; on holidays/weekends it shows the last session's closing board; Muhurat sessions handled.

### How the numbers are made (published on `/disclosures`)

- **strength = today's one-directional move from the open ÷ the stock's average daily move**
  (average over completed sessions of roughly the last 50 calendar days, fixed shortly after the open).
- A move counts only if it is clearly one-sided: distance on one side of the open must be **more than 2×**
  the distance on the other side, else score = **0** ("choppy stocks score zero").
- Recomputed every minute from 1-minute prices. Same formula for every stock and user; no paid placement.
- Historical prices are adjusted for splits/bonuses/special dividends before the range is calculated (fix in v1.3).
- **Order block** (from blog): the last opposite-colour candle before a forceful move that **closes** beyond a
  recent swing high/low (break of structure) or the first-15-minute range; the move must leave a gap or travel
  more than an average candle. Built **only from finished 5-minute candles** (so zones change at most every 5 min);
  broken when a finished 5-min candle closes beyond the far edge. Levels are refreshed every minute against live price,
  "two seconds after the candle closes".
- **Levels on every popup:** `Z` zone level · `S1` just beyond the far edge = **where the setup is wrong**
  · `R1`, `R2` = liquidity ahead (old swing highs, day high, opposing block) · amber `S2–S4` = levels met on the way
  · dashed **VWAP** · **R:R** = room Z→2nd level ÷ risk Z→S1. Bearish charts are mirrored (`R1` is the invalidation).
- **Rank** shown as percentile + position, e.g. `p99.8 · #1/130`. **Picks** = 3 strongest per side (6 total),
  max 2 from one sector, event-risk stocks (unusually large fall, shown amber) excluded and get no levels.
- Opening 09:15–09:20 is noise; the strength reading restarts after it. Funnel: 200+ stocks → 40 contenders → 6 picks → 1 zone.

## 4. Pricing (as shown on the home page)

| | |
|---|---|
| Single plan | **Yearly — ₹7,999 / 12 months** (strike-through ₹28,999, "Save 72%"), marketed as **₹22/day**, "6 Months + 6 Free" |
| Includes | OrderBlock + Liquidity terminal, Community, Learning videos, Trading journal, phone + desktop |
| Terms | Prices in INR incl. GST; **no auto-renew**; GST invoice on request; payment via third-party gateway (they don't see card/UPI) |
| **Refunds** | **None.** "Every purchase is final" (digital product, instant access) |
| Account rules | One person per account; Google sign-in; limited simultaneous devices (new device may log out the oldest); sharing = suspension |

Checkout is at `/checkout?plan=yearly` — **not opened**.

## 5. Blog (8 posts, all by "OrderBlock Team")

| Date | Post | Gist |
|---|---|---|
| 12 Oct 2026 | Option Buying With Order-Block | Option buyers lose by arriving at the wrong *minute*; worked example: stock +3.15 %, call ₹12.05→₹36.55, late buyer paid ₹19.00 and gave up at −37 %. Time decay; zone = when, R1/R2 = how far, S1 = where wrong. Cites SEBI: ~9 in 10 option buyers lost money in FY26 |
| 12 Oct 2026 | Order Block For Indian Traders | "You are the liquidity": stops cluster under equal lows; price sweeps them, then the order block turns it. Why one chart can't tell real vs lookalike (needs volume, strength, market side, liquidity, strict rules). Chart app vs OrderBlock scorecard |
| 7 Oct 2026 | What is an order block? | Beginner guide. Definition, why they form (fund can't fill 10 lakh shares at once), bullish vs bearish, 3-step find, validity checks, timeframes (daily trend / 15 m context / **5 m zones** / 1 m noisy), 5 mistakes, 200+ stocks × 75 candles = 15,000+ candles/day, **order block vs FVG** and **vs supply/demand zone**; replay Bajaj Finance 24 Mar 2026 |
| 24 Sep 2026 | Consistency is a number | Position sizing from the zone (1 % of capital ÷ Z−S1 → whole lots), break-even win-rate table (R:R 1:0.5→67 %, 1:1→50 %, 1:1.5→40 %, 1:2→33 %, 1:3→25 %), drawdown recovery (10→11 %, 30→43 %, 50→100 %), daily loss limit ~2 %, no size-ups after a loss, journal loop |
| 18 Sep 2026 | Let the zone come to you | Chasing turns 1:2.7 into 1:0.4; zone life-cycle (impulse → marked → first retest → later retests weaker → broken); judge on 5-min closes; session rhythm (09:20–11:30 busy, 11:30–13:30 slow, 13:30–15:00 returns, after 15:00 square-off noise) |
| 11 Sep 2026 | Read the market before the stock | Breadth counts, three market shapes (one-sided bull / two-way / one-sided bear), sector participation, **4-point alignment check**: stock + sector + breadth + VWAP (4/4 full size, 3 smaller, ≤2 pass); re-check ~11:30 and 13:30 |
| 8 Sep 2026 | How to read an Order Block popup in 10 seconds | Row-by-row legend (Rank, Rule, OB, Z/S1, R1/R2, R:R, VWAP) and the 10-second read |
| 2 Sep 2026 | The OrderBlock daily playbook | 5 steps: read market (~09:20) → choose side → shortlist from board → wait at zone → size & log. Good day = 1–3 trades, sometimes zero |

## 6. Changelog highlights

v1.0 launch (30 Mar) · v1.1 faster open fill (14 Apr) · v1.2 sector flow panel (29 Apr) · v1.3 corporate-action fix (14 May) ·
v1.4 journal (3 Jun) · **v2.0 redesign, themes, engine recalculates within seconds of each minute (24 Jun)** · v2.1 rank-change markers (16 Jul) ·
v2.2 videos + community (6 Aug) · v2.3 holidays/special sessions (27 Aug) · v2.4 breadth bar (18 Sep) · v2.5 full mobile terminal + Guest Login (25 Sep) ·
v2.6 bearish board parity, journal date range (26 Sep) · v2.7 whole-market dot picture (28 Sep) · v2.8 every zone kept on chart where it formed (30 Sep) ·
v2.9 up to three extra liquidity levels in popup charts, hover/tap preview on Home (7 Oct). Page says "last updated 4 Dec 2026".

## 7. Social proof

Homepage: **4.9 average, 60 reviews**, "Join 2000+ traders". `/bio`: "4.8/5". 60 named testimonials (name · role · city) on `/testimonials`;
they say they don't publish testimonials claiming specific profits. Recurring themes: faster morning shortlist, less chart-hopping,
bearish board, sector flow, mobile use, journal, "decision-support not tips".

## 8. Legal / privacy in short

- **Terms:** 18+; limited personal licence; **forbidden: reselling/sharing data, scraping, bulk-download, recording or redistributing rankings (incl. as "tips"), bots/scripts/automated access, reverse-engineering, building a competing product**; liability capped at 3 months' fees; Indian law/courts.
- **Privacy (DPDP Act 2023):** collects Google name/email/photo, WhatsApp number, subscription data, journal/community content, usage + IP; no PAN/Aadhaar/bank/trading creds; no sale of data; processors = cloud host, payment gateway, Google, email/video delivery, an AI service for community spam screening; Google Fonts loaded; account data erased within 30 days of deletion; payment records up to 8 years; usage logs 12 months.
- **Disclaimer:** not advice; cites SEBI studies — 9 of 10 individual F&O traders lost money in FY22 (avg ≈ ₹50,000 net loss, +28 % extra in costs), and ~93 % lost money over FY22–FY24; examples are "illustrative, frequently hypothetical … not a track record".
- **Conflicts:** team may trade the same stocks personally; no payment from listed companies; no broker referral fees (yet).

## 9. Honest read — what is and isn't verified

- **No performance evidence anywhere.** No backtest, hit-rate, or live track record is published; the site itself says examples are hypothetical. "Institutional level", "where big money sits" is inference from candle shape + volume — an *interpretation*, not a measured fact.
- **Mismatch to check:** the FAQ says the liquidity score tracks "OI, momentum and strength", but the published formula on `/disclosures` is price-only (move from open ÷ 50-day average move). Open interest isn't in the disclosed formula.
- Rating differs by page (4.9 homepage vs 4.8 `/bio`); "2000+ traders" is unsourced; testimonials are curated by the vendor.
- The strength formula is simple and fully reproducible from 1-minute prices — the *only* novel part is their order-block rule set, which is described in prose, not code.

## 10. What 026 can take from it (licence-safe: ideas only)

- Do **not** scrape or mirror the product (Terms forbid it; it is also NSE equities, 026 is Binance crypto).
- Ideas that are public and generic: strength = one-sided move ÷ normal range with a 2× one-sidedness filter; order block = last opposite candle before a close-beyond-swing break on **finished** candles; invalidation = close beyond far edge; R:R and sizing-from-the-zone arithmetic; breadth + sector alignment check.
- Per the fleet laws any such detector would start **muted / IMPLEMENTED** and need a measured backtest before it may alert — OrderBlock itself offers no such evidence to copy from.

## 11. Second pass (2026-12-19) — extra evidence collected for the crypto design

- **UI as seen on the home page:** dark terminal; a grid of per-stock tiles (symbol, % move, mini chart) — green half = Bullish board, red half = Bearish board, shown on two phone mockups; five 'testimonial' videos of traders; light/dark toggle. No product screenshots beyond these were reachable without a login.
- **`/bio` page** links to a Telegram channel and a Sensibull verified-P&L profile (owner never named on the site).
- **Standard definition (LuxAlgo Library, free with attribution):** an order block is the last opposing candle before a *displacing* move that breaks structure (ideally leaving a fair value gap); conventions differ (wick vs body, merging, mitigation/invalidation, breaker blocks) — "treat the rules as filters to test, not laws"; "no reliable universal hit rate exists".
- **Only controlled test found:** algolego, *Order Block (OB) Statistics: Real Win Rate vs Random Levels* (TradingView, 18 Aug 2026, open source): 31 runs on EURUSD, BTCUSDT, ES1!; no configuration showed a reliable difference between real order blocks and matched placebo levels; baseline hit rate for meaningless levels 47.3–52.3 %. Method (placebo levels, confirmation-bar timing, censored and ambiguous outcomes) adopted in the A009 design.
- **Binance probe (public, read-only, 2026-12-19):** 517 USDT perpetuals trading; futures REST limit 2400 weight/min; `klines limit<500` weight 2; `ticker/24hr` (all) weight 40 and 15 s on this network; top-50 24 h volume ≥ $73.4 M, top-100 ≥ $22.9 M, top-200 ≥ $6.0 M; `exchangeInfo.underlyingSubType` gives sector tags (DeFi 98, Infrastructure 53, Layer-1 47, AI 34, Meme 33 …); `openInterestHist` 5 m works.
- **Result:** design `docs/superpowers/specs/2026-12-19-a009-crypto-order-block-board-design.md`, plan `docs/superpowers/plans/2026-12-19-a009-order-block-board.md`.
