# order-bit-block (agent A009) — crypto "order block + liquidity" board, paper/read-only — design (2026-12-19, rev. 2)

> Status: written for operator review. **Nothing is built.** No profit is promised. A "no edge over placebo"
> result is a valid, useful result of this work.
> Source material: `docs/research/order-block-com/` (public pages of order-block.com, captured 2026-12-19). Rev 2 adds the MIT-licensed open-source Market Lab (github.com/heysanjeevv/market-lab, NSE) as a second reference, a live flow snapshot (`docs/research/order-bit-block/`), the product name **order-bit-block**, and the fixes from a post-design gap hunt (§13).
> Every rule below is tagged **STATED** (the vendor says it), **INFERRED** (reasoned from what they say) or
> **MINE** (my call for crypto, unmeasured). Nothing here copies their code, UI or data — we never had any.

## Seedha nateeja (Hinglish)

- order-block.com NSE F&O stocks ke liye ek "board" hai: har minute 200+ stocks ko ek formula se rank karta hai
  (aaj ki ek-tarfa move ÷ stock ki normal daily move), top 20 UP aur top 20 DOWN dikhata hai, aur unpar 5-minute
  chart se "order block" zone + liquidity levels khinchta hai. Formula khud unhone publish kiya hai; order-block rules
  words me bataye hain, code me nahi.
- Hum yahi idea Binance USDT perpetuals par laga sakte hain: **A009 "Technical Pattern Intelligence"** (khali slot, A-series,
  read-only). Crypto me hume unse **zyada** data milta hai (OI, funding, liquidations, order book), aur 24/7 market hai,
  isliye "session open" ki jagah ek UTC-din anchor chunna padega.
- **Sabse zaroori sach:** order block ka koi proven edge nahi hai. Ek controlled test (31 runs, BTC/EURUSD/ES) me real order
  blocks placebo levels se behtar nahi nikle; LuxAlgo khud likhta hai "no reliable universal hit rate"; order-block.com koi
  track record publish nahi karta; 026 ke apne tests (T03 lab 2520 ideas, boom detector) bhi "no edge" the. Isliye yeh build
  **ek naapne wala instrument** hai: pehle board (descriptive, "kahan dekhna hai"), saath me shadow ledger jo har pick ka
  nateeja likhta hai, aur offline placebo-test. "Edge" shabd tab tak nahi jab tak naapa na ho.
- Operator manually trade karta hai (2026-12-16 ka faisla: agents data dete hain, wo decide karta hai); yeh board "Radar" ka kaam karega — signal nahi, jaanch.

## 1. Intent and why

The operator trades by hand and wants the agents to feed him data. A tool like OrderBlock answers the first
question of a trading day — "which coins are actually moving, which way, and where is the nearest reaction zone
with its invalidation level?" — in one screen. 026 has per-coin feeds (A005, T01 desk) but nothing that ranks the whole
liquid perpetual universe by clean one-directional strength or marks structure levels. This build adds that, **and**
the thing the vendor lacks: a built-in measurement of whether the zones beat random levels.

Standing goal honoured: learn from an internet project, licence-safe (ideas and published formulas only; Terms of
order-block.com forbid scraping/bots/reverse-engineering *the service*, so we use only its public pages and a
generic, openly documented concept — see §3 sources).

## 2. What OrderBlock does — reverse-engineered pipeline

| # | Stage | What it does | Source tag |
|---|---|---|---|
| 1 | Universe | Every F&O stock, 200+. Prices from exchange data via vendors; split/bonus/special-dividend adjusted history | STATED |
| 2 | Clock | NSE session 09:15–15:30 IST; first minutes are noise, strength reading restarts after ~09:20; holidays show last closing board | STATED |
| 3 | Strength | `strength = one-directional move from the open ÷ stock's average daily move` (50 calendar days, fixed shortly after open) | STATED; "average daily move" = a normal day's *range* is corroborated by Market Lab (`disp = from_open / daily range`) |
| 4 | One-sidedness | A move counts only if distance on one side of the open > 2× distance on the other; else score 0 ("choppy stocks score zero") | STATED |
| 5 | Boards | Top 20 per side (Bullish / Bearish), ranked each minute; rank-change markers; rank shown as percentile `p99.8 · #1/130` (bearish read from the other end) | STATED |
| 6 | Picks | 3 strongest per side → 6 picks; max 2 per sector; "event-risk" stocks (unusually large fall) excluded, shown amber, get no levels | STATED |
| 7 | Market picture | Every stock as a dot at its day-move, UP above / DOWN below the line, counts per side, leading/lagging sector, breadth bar | STATED |
| 8 | Sector flow | Sectors ranked by average strength of member stocks; one cell per stock | STATED |
| 9 | Candles | Order blocks use **finished 5-minute candles only** (zones change at most every 5 min); levels refreshed every minute vs live price, "two seconds after the candle closes" | STATED |
| 10 | Order block | Last opposite-colour candle before a forceful move that *closes* beyond a recent swing high/low (or the first-15-minute range); the move must leave a gap or travel ≥ one average candle; zone drawn forward; broken when a finished 5 m candle closes beyond the far edge; first retest is the cleanest | STATED |
| 11 | Levels | `Z` zone level, `S1` just beyond the far edge ("where the setup is wrong"), `R1`,`R2` liquidity ahead (swing highs not yet closed beyond, day high, opposing block), amber `S2–S4` levels met on the way, VWAP, `R:R = room Z→R2 ÷ risk Z→S1` | STATED (exact buffer sizes UNKNOWN) |
| 12 | Liquidity score | FAQ: "tracks OI, momentum and strength; choppy stocks score zero" — **but** the published formula is price-only | STATED / contradicted by `/disclosures` — treat OI role as UNKNOWN |
| 13 | History on chart | Each day's earlier zones stay on the chart where they formed, unlabelled; only the current setup is labelled | STATED |
| 14 | Playbook | Read market (~09:20) → choose side → shortlist from board → wait for price at the zone → size from Z–S1 and log. 4-point alignment: stock, sector, breadth, VWAP (4/4 full, 3 smaller, ≤2 pass) | STATED |
| 15 | Business layer | One yearly plan ₹7,999, journal, videos, community, guest login | STATED — **not copied** |

**What stays unknown:** exact swing-pivot width, the "average candle" definition, zone bounds (wick vs body),
how `Z` is chosen, buffer on `S1`, how R1/R2 are picked, the event-risk threshold, whether OI is used. We choose
our own values (MINE), fix them before any test, and say so.

## 3. Evidence about the idea itself (read before trusting the board)

- **No credible evidence of an edge was found.** The only controlled test found: *algolego, "Order Block (OB) Statistics:
  Real Win Rate vs Random Levels"* (TradingView, 18 Aug 2026, open source): 31 runs over EURUSD, BTCUSDT, ES1!, several
  timeframes/barriers/definitions — **no configuration showed a reliable difference between real order blocks and matched
  placebo levels**, none repeated on other instruments; pooled estimate slightly below zero with a CI containing zero. Its
  baseline for "levels with no meaning" ranged 47.3–52.3 % (43.3–54.6 % per direction): a 54 % hit rate can be *worse* than random.
- LuxAlgo Library: order blocks "locate real, repeatable structure … but plenty get traded straight through, and no
  reliable universal hit rate exists"; conventions (wick vs body, merging) "are not standardized: treat the rules as
  filters to test, not laws."
- Uncontrolled sources: an MQL5 blog audit of 213 BTCUSD-daily blocks (72 % "reaction before break", no control group);
  a broker blog (fxnx) reporting 43.1 % rebound on 1,000 FX trades (methodology unchecked, conflict of interest).
- order-block.com: no backtest, no hit rate; its own disclaimer calls examples "illustrative, frequently hypothetical".
- 026's own record: T03 Idea Lab, 2520 ideas → `NO EDGE FOUND` twice; boom detector failed unseen coins; T01 vote ≈ 0 before
  fees; only a daily SMA50 trend rule beat holding. A new TA-style rule starts from a prior of "probably nothing".

**Consequence for design:** the product is a *scanner with a proof panel*. The scanner (strength board, structure levels)
is descriptive and useful for "where to look" even if the zones have no edge; the zones are labelled *candidate levels,
unmeasured* until the placebo test says otherwise. The test design (§7) is adopted from the controlled study above
(placebo levels, confirmation-bar timing, censored/ambiguous outcomes), implemented by us.

## 4. Goals, non-goals, anti-goals

**Goals**
- G1 A live board over the liquid Binance USDT-perpetual universe: UP and DOWN top-20 by one-sided strength, refreshed every 60 s.
- G2 For the 40 board coins, origin zones + liquidity levels (`Z`,`S1`,`R1`,`R2`, R:R, VWAP) from finished 5 m candles, with the lifecycle in §5.6.
- G3 Market picture + sector flow + 4-point alignment (crypto version, §5.5).
- G4 A **shadow ledger**: every board entry and every zone formed is written immutably at the moment it was visible, with matched control coins from the same minute, and resolved later — so forward evidence accumulates from day 1.
- G5 An **offline placebo-controlled study** of the zone rule and the strength board, pre-registered and run once on a holdout.
- G6 A `proof` command that always shows the measured numbers (or "insufficient") next to every board feature.
- G7 Fleet-law compliance: A009 manifest, trust 1, read-only, `execution_enabled: false`, deviation-only wording, sentinel PASS, tests incl. architecture.

**Non-goals**
- No orders, keys, signing, or anything the sentinel's banned primitives list matches. No T-series consumer in this plan (a later ADR + sentinel gate decides that).
- No alerts above `implemented`; no push notifications; no Telegram (unreachable here anyway).
- No ML, no LLM, no new dependency for the live path (stdlib + `pyyaml`; `numpy`/`pandas` allowed only under `evaluation/`).
- No clone of the vendor's journal, videos, community, pricing or visuals. The Trader Desk journal belongs to the app plan.
- No NSE / equities / forex in v1.
- No UI in this plan: JSON + CLI first; the screen is a separate, picture-first step (operator rule from the 2026-12-17 app redesign: he approves a PNG of every design piece before it is built).

**Anti-goals (failure even if it runs)**
- Language that implies hidden "institutional/big-money" knowledge the data cannot show.
- Advice-shaped output (`bullish`, `bearish`, `buy`, `sell`, `go long`…) — A009 says `UP`/`DOWN`, `origin zone`, `level`.
- A zone drawn or counted before its break-of-structure candle has *closed* (lookahead).
- Counting 100 coins that all moved with BTC in the same hour as 100 independent samples.
- Choosing the anchor, swing width or thresholds after seeing holdout results.
- A ledger that records only winners, or one that is edited after the fact.
- A board that nudges chasing: the popup must show R:R at the current price next to R:R at the zone.
- Starving the 3.9 GB laptop or exhausting Binance's 2400 weight/min shared by A005, A013, A015 and T01.

## 5. The crypto rules (all values in `config/a009.yaml`)

### 5.1 Universe (MINE, informed by a 2026-12-19 probe)
Binance USDT-M perpetuals, `status = TRADING`, `contractType = PERPETUAL`, `underlyingType = COIN`; listed ≥ 60 days (`onboardDate`);
24 h quote volume ≥ **$20 M**; top **100** by volume; drop pegged/stable-like coins (24 h range/last < 0.5 %); drop anything with an
A015 risk flag (`data/risk/pause_flags.json`, read as a data file, never imported). Probe: 517 perps trading; top-50 ≥ $73.4 M,
top-100 ≥ $22.9 M, top-200 ≥ $6.0 M. Refreshed hourly. **Sector** = first tag in `underlyingSubType` that is not `Crypto`/`Alpha`
(DeFi 98, Infrastructure 53, Layer-1 47, AI 34, Meme 33, Gaming 22, Layer-2 17, PoW 15 …), else `Other`.

### 5.2 Clock (MINE — operator may change)
Crypto has no open. **Day = UTC day; day-open = first price of the UTC day (00:00 UTC = 05:30 IST).** Warm-up `warmup_min: 15`
(00:00–00:15 UTC: no strength, mirrors their opening noise; funding settles at 00:00/08:00/16:00 UTC). `adm` is fixed at 00:15 UTC.
A rolling-24 h variant is computed in parallel *as a shadow column only* and may not replace the UTC day after results are seen.

### 5.3 Strength (STATED formula, INFERRED details)
- `adm` = mean over the last **50 completed UTC days** of `(high − low)/open` (range, corroborated by the open-source Market Lab, whose `disp = move-from-open ÷ a normal day's range`; `|close−open|/open` stored as a variant column). `None` if < 50 days → coin unscored ("cannot be determined").
- `move = (last − open)/open`; `up = (day_high − open)/open`; `down = (open − day_low)/open`.
- One-sided: UP needs `move > 0` and `up > 2·down`; DOWN needs `move < 0` and `down > 2·up`; otherwise `strength = 0`.
- `strength = |move| / adm` if one-sided else 0; signed (+ UP, − DOWN).
- `percentile` = percentile of the **signed** strength among all scored coins (strongest UP ≈ p99, strongest DOWN ≈ p0), `100·(#below + 0.5·#equal)/N`.
- `prices` come from one `ticker/price` call per minute; day high/low = max/min of finished 5 m candle extremes since 00:00 UTC and every polled last price.

### 5.4 Board, picks, event risk
Top **20** per side by `|strength|`; rank-change vs previous minute. **Picks** = top 3 per side, ≤ 2 per sector, event-risk excluded.
**Event risk** (MINE): `|move| ≥ 4 × adm` (both directions — crypto pumps are as news-driven as dumps), or A015 flag, or listing < 60 days
(excluded from the universe anyway). Event-risk coins stay visible in amber with **no levels**. `doctor` reports how many coins were flagged so the
threshold can be judged after a week.

### 5.5 Market picture and alignment
Counts of UP/DOWN coins, dot-plot data (every coin's `move`), leading/lagging sector (mean `move`, with `participation` = share of its coins on the same side), breadth bar.
Crypto addition (MINE, informational, not scored): `btc` = BTC's own side and strength, since most coins co-move with it.
**4-point alignment** for a coin on a side: (1) it is in that side's top 20; (2) its sector's mean move has the same sign **and** participation ≥ 0.6; (3) breadth leans the same way (larger side ≥ **0.6** of UP+DOWN); (4) last price is on the same side of the UTC-day **VWAP** (from 5 m candles). 4/4 = "aligned", 3 = "mostly", ≤ 2 = "weak".

### 5.6 Origin zone (the "order block") — finished 5 m candles only
- `swing_n = 3`: a swing high/low is a candle whose high/low exceeds the 3 candles on each side; it exists 3 bars after it forms.
- **Break of structure (BOS)**: a candle **closes** beyond the most recent *unbroken, confirmed* swing, or beyond the extreme of the first **15 min** after 00:00 UTC. Close only, never a wick. Each break is labelled `BOS` (with the running trend) or `CHOCH` (against it), as Market Lab does; the label is recorded and used in H3.
- **Displacement** (STATED): the leg leaves a fair-value gap (3-candle gap) **or** the BOS candle's close is beyond the origin candle's far extreme by ≥ one average candle (`ATR(20)` of 5 m candles).
- **Origin candle** (`origin_rule: base`, default): the last opposite-colour candle at or before the **start** of the leg — scanned back from the leg's swing low/high (`leg_start_idx`, inclusive) up to `origin_lookback = 3` bars (UP leg → last down candle; DOWN leg → last up candle); none found → no zone. This is the "base of the move" the vendor and LuxAlgo describe. Variant `origin_rule: last_before_break` = Market Lab's code: scan back from the break candle up to 15 bars and take the first opposite-colour candle, which can be a pullback candle in the middle of the leg. Both are computed and tested (H2, H2b); the default may not change after results are seen. Zone = its full high-low range (wick-to-wick; body variant recorded).
- `Z` = near edge (zone high for an UP leg, zone low for a DOWN leg). `S1` = far edge ± `0.1·ATR` (the invalidation level; for DOWN legs it is called `R1` above price, same logic mirrored). `R1`,`R2` = the two nearest liquidity levels beyond `Z` in the leg's direction (§5.7) at least `0.5·ATR` apart. `rr = (R2 − Z)/(Z − S1)` and `rr_now = (R2 − price)/(price − S1)` shown together (anti-chase).
- **Visibility:** the zone exists for the user only from the close of the BOS candle. Nothing between the origin candle and that close is "tradeable".
- **Lifecycle:** `formed` → `retest_1` (a candle's wick enters the zone) → `retest_n` (each later visit) → `broken` (a finished 5 m candle closes beyond the far edge) → `expired` (age > 24 h). A wick through the far edge is a touch, not a break.
- Gaps: a missing 5 m candle freezes that coin's zones until the history is repaired; zones are never inferred across a hole.

### 5.7 Liquidity levels
Candidates beyond `Z`: (a) swing highs/lows no candle has closed beyond yet, (b) equal highs/lows (two swings within `0.1·ATR` — a "stop pool"), (c) UTC-day and previous-UTC-day high/low, (d) open fair-value gaps.
Amber ladder: up to three more levels the other way (`S2–S4` for UP) — swings never closed back through, the day open, open gaps.
Crypto-only context facts, **recorded but not scored in v1** (hypotheses for H4/H5): (a) **net taker flow** = `2·taker_buy_quote − quote_volume` per candle — free, it is already in every kline row — summed over the origin candle and the leg ("flow at the zone") and over 1 h/4 h/24 h for the coin; (b) 1 h change of open interest (`openInterestHist`, 5 m); (c) funding rate; (d) Binance top-trader **account** long/short ratio against the **all-accounts** ratio (same definition on both sides — comparing the *position* ratio with the *account* ratio is a bug found and fixed in the live snapshot); (e) optional large-trade net flow and liquidation clusters from a recorder (plan Task 13b) and A005's order-book walls. These are what the vendor's equity data cannot give. Wording rule: they are *net taker flow* and *ratios*, never "whales bought".

### 5.8 Wording rules
Fields and text use `UP`/`DOWN`, `origin zone`, `level`, `candidate`, measured numbers. No `bullish/bearish/buy/sell/long/short` outside the app's own display layer, and no module under `decision/`, `reporting/`, `interfaces/` (the sentinel's deviation scan dirs). Every output carries `evidence: {maturity: "implemented", placebo_edge_pp: <null|number>, n: <int|null>}`.

### 5.9 Flow view (`cli flow`) — "who is buying / selling the top 20?"
Operator question (2026-12-19): which of the top-20 cryptos are the big players buying most and selling most, then the top 3 of each. Public data cannot identify institutions, whales or "smart money"; it shows **proxies**, and the view is labelled that way. Universe: top 20 by **market cap** that have a Binance USDT perpetual (stable, wrapped and non-crypto tokens skipped; fallback = top 20 by volume if the market-cap fetch fails). Per coin, all measured, none combined by weights:
- net taker flow in USD, futures 1 h/4 h/24 h (from the 5 m kline rows) and spot 4 h/24 h — **lead with dollars**, show the ratio `net / total` beside it, and flag coins under $100 M of 24 h volume as thin (the ratio is noise there);
- OI change 4 h/24 h next to the 4 h price change (taker buying while OI *falls* means shorts closing, not new longs; taker selling while OI falls means longs closing);
- top-trader position-ratio trend, top-trader **account** ratio vs all-accounts ratio, funding;
- Coinbase premium (Coinbase USD vs Binance USDT × USDT/USD) as an institutional-demand proxy;
- institutional context as text only where a public source is reachable (CoinShares weekly fund-flow headline); Farside's ETF tables are bot-blocked (HTTP 403) and are not scraped.
The top 3 "net buying" and top 3 "net selling" are listed **twice**: by futures net taker dollars (4 h) and by agreement of five proxies (sign votes with fixed dead-bands: ±2 % taker ratio for futures and for spot, OI +1 % with the price direction, ±5 % top-trader trend, ±10 % top-vs-crowd). The dead-bands are unmeasured; if the two lists disagree the view says so, and a second snapshot minutes later marks ranks that moved.
Prior caution: 026's own whale study (2026-12-02) found whale features added nothing for prediction, and taker flow is partly *caused* by the price move. The flow view is context for a human, not a signal; it enters the placebo study only as H4/H5.
## 6. Where it lives

**A009 Technical Pattern Intelligence** — the existing empty scaffold `agents/A009_Technical_Pattern_Intelligence/` (its README already says "fleet-wide, read-only pattern engine").
It keeps the **A-series id** so the sentinel's `[AT]\d+` fleet regex needs no change; it fetches Binance public data itself, so by the four-question rule in `docs/teams/README.md` it is a collector+analyst and stays A; the proposed R-rename (ADR-0006) is the operator's separate decision.
Imports nothing from other agents. Reads other agents only through data-file contracts (`data/risk/pause_flags.json`).

```
Binance REST (public)            A009 (read-only)                               operator
 ticker/price  every 60 s  ──►  strength → board ─┐
 klines 5m     every 5 min ──►  structure → zones → levels ──► data/patterns/board.json ──► CLI now, app screen later
 klines 1d     daily       ──►  adm                           ──► data/patterns/a009.db  (shadow ledger, immutable)
 openInterestHist 5m (ctx) ──►  context facts                 ──► `proof` (placebo numbers or "insufficient")
```

Shared-limit budget (measured 2026-12-19: limit 2400 weight/min; `klines limit<500` weight 2; `1d×50` ≈ 2–3; `ticker/24hr` all = 40 and took 15 s on this network):
per minute 2 (`ticker/price`) + per 5 min ≈ 100 × 2 (candle refresh, `limit=3` after backfill) → ≈ 45 weight/min average, hourly universe refresh ≈ 45. Guard: stop calling when `x-mbx-used-weight-1m` > **50 %** of the limit.

## 7. Validation design (pre-registered; `evaluation/PREREG.md` is written and hashed **before** any data is downloaded)

**Data.** Binance USDT-M 5 m klines, 12 months, the 100-coin universe; coins split by a hash of the symbol into discovery (20) / validation (30) / holdout (50); time split 60/20/20 chronological with an embargo of 288 bars (as T03's lab). The holdout is evaluated **once**.
Downloading needs the operator's explicit OK (file source, count, size stated at the gate).

**Unit of analysis.** An *occasion* = a 4 h UTC bucket. All coins' events in a bucket are one cluster; standard errors come from a cluster bootstrap over occasions — never over coins or events.

**Tests (fixed list → `n_trials = 6`, Holm correction)**
- **H1 board continuation:** forward 1 h and 4 h return of the top-20 UP/DOWN coins (sign-adjusted) vs matched-volatility non-board coins at the same timestamps. Two-sided: continuation *or* reversal is reported.
- **H2 zone vs placebo (the controlled-study design):** from the BOS-close bar, first touch of `Z` on the *next* bar; barrier outcome — target `k·R` before stop `1·R` (`k ∈ {1,2}`, `R = ATR(20)` at confirmation) within **48 bars**; ambiguous bars (both barriers in one bar) count against the hit rate; neither barrier = *censored*, reported separately. Placebo = same coin, same side, same height and distance from price, at bars with no BOS event within ±12 bars, same one-bar delay. Primary number = **real − placebo in percentage points**, z, 95 % CI; secondary = net expectancy in R after costs (taker 0.05 % + slippage 0.02 % per side).
- **H2b origin-rule variant:** H2 with `origin_rule: last_before_break` (Market Lab's rule) instead of `base`.
- **H3 sweep-qualified zones:** H2 restricted to zones whose origin candle swept an equal high/low or the previous-day extreme, vs unqualified zones.
- **H4 alignment/context:** H2 split by 4-point alignment (4/4 vs ≤ 2), and by OI-change sign.
- **H5 flow at the zone:** H2 split by whether net taker flow over the origin candle + leg agrees with the zone's side (flow-confirmed vs not); large-trade flow too if the plan's Task 13b recorder has ≥ 30 days. Low prior: the 2026-12-02 whale study found nothing.

**Calibration (T03 lab style).** Run the whole H2 pipeline on block-shuffled candles; the false-positive rate must be within its expected band before any real number is read. Plant a known effect in synthetic data; the pipeline must find it.

**Pass rule for the words "measured edge"** (needs **all**): real − placebo ≥ **+2.0 pp** with CI lower bound > 0 on validation **and** holdout; positive in ≥ **60 %** of coin groups; ≥ **300 occasions** per cell; net expectancy > 0 on the holdout after costs; survives Holm. Passing only *allows* the operator to promote a detector to `validated` (his decision, as with A015). Failing is written up as `NO EDGE OVER PLACEBO (diff, CI, n, occasions)` and the board keeps running as a descriptive scanner.

**Forward evidence.** The shadow ledger (G4) runs from day 1: for each board entry and zone it also stores 3 matched control coins (same minute, nearest `adm`, not on the board). After ≥ 30 days and ≥ 300 occasions the `proof --forward` command repeats H1/H2 on forward data — the cleanest holdout there is.

## 8. Operator surface
- `python -m agents.A009_Technical_Pattern_Intelligence.cli board` — both boards, picks, market picture, alignment, evidence line.
- `... cli popup SYMBOL` — zone, `Z`/`S1`/`R1`/`R2`, ladder, `rr` and `rr_now`, VWAP, alignment, context facts.
- `... cli proof [--forward]` — the measured numbers or "insufficient".
- `... cli doctor [--live]`, `... cli run` (single instance, OS lock).
- `data/patterns/board.json` (atomic) is the contract for the app. Sketch of the later Radar tile:

```
UP board (20)                          DOWN board (20)            market: UP 71 · DOWN 22 · BTC +0.9% (1.1x)
 1 SOLUSDT  +4.1%  s=1.8  p99.5  ▲2    1 PEPEUSDT −5.2%  s=1.6   leading: AI +2.3% (82% of coins)
   zone 141.20–141.90 · Z 141.90 · S1 141.05 · R2 147.30 · rr 6.2 (now 1.3!) · aligned 4/4
   evidence: zones = implemented, placebo edge: not measured yet
```
(A mockup PNG is required before any screen is built.)

## 9. Approaches considered
- **A — New agent A009 with its own ingestion (recommended, my call).** Fits the fleet (`A009` slot exists), keeps A005 untouched, no cross-agent imports. Cost: a second set of Binance REST calls (budgeted above) and one more process.
- **B — Add the board to A005.** Reuses its feed, but A005 keeps full data for ~5 coins and a light feed for 50; the board needs 5 m candle history for 100 and mixes an unvalidated analysis into the market-data agent.
- **C — Feed the zones into T01's vote / T03 scanner.** Puts an unvalidated rule on the paper-money path, against "agents feed data, he decides" and T01's own no-edge history. Rejected.
- **D — Offline study only, no board.** Cheapest answer to "is there an edge", but gives the operator nothing to look at. Kept as Phase D of the plan inside A009.
- Data transport inside A: REST polling (chosen, simple, restart-safe) vs WebSocket `!miniTicker@arr` (v2 if the 60 s price lag matters).

## 10. Constraints
- Python 3.14.7; live path stdlib + `pyyaml` only; `pandas 3.0.5`/`numpy 2.5.2` only in `evaluation/` (installed; T03 pins older ones — A009 does not import T03).
- RAM budget ≤ **150 MB** for the daemon (laptop has 3.9 GB); measured, not assumed.
- Runtime data in `data/patterns/` (git-ignored): `board.json`, `a009.db`, `a009.lock`, `eval/`. Raw ticks are never persisted; the ledger stores features at `known_at` only.
- Work in a new worktree/branch `feat/a009-order-block-board` (the main checkout has another session's uncommitted A013 edits — untouched).
- Tests run from `F:\026` as `python -m pytest agents/A009_Technical_Pattern_Intelligence/tests -q`.

## 11. Open questions for the operator (his calls — each has my default)
1. **Anchor:** UTC-day open (05:30 IST) — or IST midnight / 09:15 IST / rolling 24 h? Default UTC day, fixed before testing.
2. **Universe:** top-100 by volume ≥ $20 M (default) vs top-50 (A005 parity) vs everything.
3. **Download permission** for ~12 months of 5 m futures klines (est. 85–170 MB gz) — asked again at the Phase D gate with exact sources.
4. **Labels in the app:** keep `UP/DOWN` everywhere (default) or show "Bullish/Bearish" only in the app's display layer?
5. **Id:** register as `A009` now (default) or wait for the R-series rename.
6. **Always-on:** run `cli run` as its own process (default; ≤150 MB) or only as a supervisor job every 5 min?
7. **Money boundary:** confirm that no T-series consumer is planned until measured evidence exists.
8. **Top-20 definition for the flow view:** by market cap (default, CoinGecko's public list) or by Binance 24 h volume?
9. **Name:** `order-bit-block` is the product name in docs, README, CLI banner and `board.json` (`product`); the agent id stays `A009`. OK?
10. **Licence:** Market Lab is MIT. We copy no code; if any is ever copied, its copyright notice goes in that file's header.

## 12. Assumptions and what could be wrong
- The vendor's rules are read from marketing/education pages; their real engine may differ (swing width, "average candle", `Z`). We do not need to match it — we need rules that are fixed, causal and testable.
- "Average daily move" read as day range; if it is `|close−open|`, scores shift but ranks mostly survive (both are stored).
- UTC-day anchor may be the wrong "open" for crypto; a rolling window removes the artificial reset but loses the "from the open" meaning. Both are computed, one is pre-registered.
- 60 s `ticker/price` polling misses intra-minute wicks; day extremes are rebuilt from 5 m candles at each close.
- Crypto coins co-move with BTC; occasions-as-clusters is the guard, but effective sample size will be far smaller than the event count.

## 13. Gap hunt after the design (rev 2, 2026-12-19) — questions asked of this design, what was found, what changed
Operator rule (2026-12-19): after building, ask yourself questions, gather what is missing, then fix it.

| # | Question | Found | Fix |
|---|---|---|---|
| 1 | Do spec and plan say the same thing about the origin candle? | No: the spec said "before the leg", the plan scanned `[leg_start, break)` — the last candle before the *break*. Market Lab's code does the latter; the vendor and LuxAlgo describe the former | `origin_rule: base` default + `last_before_break` variant, both pre-registered (H2/H2b); §5.6; plan Task 7 |
| 2 | Is "average daily move" really the day range? | Only inferred in rev 1 | Corroborated by Market Lab (`disp = from_open / daily range`); the 2x one-sidedness filter is vendor-only |
| 3 | Is BOS vs CHoCH distinguished? | No | Label recorded (Market Lab does it); H3 uses it |
| 4 | Does the design use what crypto gives for free? | Taker-buy volume is in every kline row and was unused | `Candle` gains `quote_volume`, `taker_buy_quote`; flow at the zone (H5) |
| 5 | Can "who is buying the top 20" be answered by a board of zones? | No | §5.9 flow view, plan Task 11b; prototype run kept in `docs/research/order-bit-block/` |
| 6 | Is the live prototype itself correct? | Two defects: the top-trader **position** ratio was compared with the all-accounts **account** ratio (different definitions, nearly every coin got +1); and "top 20" was by volume and included small speculative coins | Fixed (account vs account; universe by market cap); the earlier runs are kept and labelled |
| 7 | Could any output claim identity ("whales", "institutions")? | Wording risk | Wording rule + test in plan Task 11 and Task 11b |
| 8 | Are the trials counted honestly? | H2b and H5 add trials | `n_trials = 6`, Holm over 6 |
| 9 | Is the gap hunt itself part of the plan? | No | Global Constraint + plan Task 21 step; findings and fixes go to BUILD_LOG "Gaps found and fixed" |

**Still open (cannot be fixed from here):** real institutional flow (ETF tables are bot-blocked; CoinShares gives only weekly headlines); large-trade flow needs a recorder running for weeks; whether any of this beats placebo.
