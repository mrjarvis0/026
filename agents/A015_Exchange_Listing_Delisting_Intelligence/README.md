# A015 — Exchange Listing/Delisting Intelligence

> `partial` · trust 1 · read-only (`execution_enabled: false`) · no LLM · crypto CEX.
> One detector may alert: `DELISTING_ANNOUNCED`, on Binance only. All others are `implemented`.

## Purpose
Say, early and with its source, that a market is **arriving, leaving or being restricted** on a centralised
exchange, and measure what the price did afterwards. Facts only, never buy/sell.

## What it detects

| Detector | Fact | Seen from |
|---|---|---|
| `NEW_LISTING` / `DELISTING` | an asset appears on / leaves the spot market list | CCXT `fetch_markets()` diff |
| `STATUS_CHANGE` | a market moves into halt, break, suspend, delisted, untradable or offline | same list (each exchange's own state field) |
| `PAIR_CHANGE` | a listed asset gains or loses a pair | same |
| `DERIVATIVE_LISTING` / `DERIVATIVE_DELISTING` | a perpetual future appears or stops | same reply, separate snapshot |
| `DELISTING_ANNOUNCED` | spot removal announced | Binance, OKX, KuCoin, Bitget announcements |
| `LISTING_ANNOUNCED` | spot listing announced | Binance, OKX |
| `DELISTING_SCHEDULED` | the market record carries a future removal time | OKX `expTime`, Bitget `offTime`, Gate `delisting_time` |
| `RISK_TAG_CHANGED` | exchange risk tag added or removed | Binance Monitoring, Gate/KuCoin ST |
| `WALLET_STATUS_CHANGED` | deposit or withdrawal switched on/off | Binance, Gate, KuCoin, Bitget, Coinbase |
| `LISTING_SCHEDULED` | the market record carries a future open time | OKX, Bitget, Gate, KuCoin |
| `MAINTENANCE` | a maintenance window appears or changes status | Coinbase, Kraken, Gemini status pages, OKX, Binance |
| `ANNOUNCED_LISTING` (`pending` command only) | announced, not yet trading | announcements vs snapshots |

Announcements are also read from KuCoin and Bitget (listings) and pushed live by Gate (`listen`). When a title
names no coin ("Multiple Tokens"), the article is read and only its coin-list section is used.
All sources are public and keyless.

## Commands (from the repo root)

```powershell
python -m agents.A015_Exchange_Listing_Delisting_Intelligence.cli doctor --live
```
Reaches every exchange and source once (about 2 minutes), saves nothing. Without `--live`: config check only.

| Command | Does |
|---|---|
| `poll --exchange binance --exchange okx --partial-ok` | market-list diff (spot + perpetuals) |
| `watch --partial-ok` | announcements, schedules, risk tags, wallets (`--kind` for one group) |
| `events` (`--coin`, `--exchange`, `--days`, `--limit`) | **what is coming and what just happened**, every exchange, with the sources that failed |
| `listen` | Gate's announcement WebSocket (the supervisor keeps it running) |
| `outcomes update` / `outcomes backfill --pages 8` / `outcomes report` | price after events |
| `evaluate --pages 8` | how often an announced Binance delisting really happened |
| `fast` | only the announcement lists; exit 10 = news (the supervisor runs it every 2 minutes and relays at once) |
| `events --mine` / `--coins A,B` | only coins T01 trades or holds and A005 follows (files under `data/market/`) |
| `board` / `board --check` | coins with several independent signs of trouble; whether that ever led a delisting |
| `follow` | for assets two exchanges both delisted: who announced first, and by how many days |
| `outcomes liquidity` | does a coin's trading volume explain the size of the fall? (rank test) |
| `outcomes backfill --listing --pages 30` | Binance listings, measured from the first tradable price |
| `where RVN` | where a coin trades, plus schedules, tags and closed wallets (from saved state) |
| `pending` | announced listings not yet trading |
| `demo` | offline detector demo |
| `python -m bootstrap.crosscheck --days 7 --onchain` | A015 events beside A002 titles and A001 exchange transfers |
| `python -m bootstrap.flags list` | markets on which T01 may not open new entries |
| `python -m bootstrap.consumers.alerter` | alerts delivered (none until a detector is promoted) |

The supervisor (`live/supervisor.py`) polls 16 exchanges and runs `watch` every 15 minutes, `fast` every 2 minutes
(its own lane), keeps `listen` up,
runs `outcomes update` hourly, then relays to the bus every 5 minutes.

## T01 pause flags and alerts
An announced Binance delisting, a delisted market or a Binance HALT/BREAK writes a flag; **T01 then skips new
BUYs on that market** (`[PAUSED]` in its log). Exits and stops are untouched; `PAUSE_FLAGS_ENABLED=false`
turns it off. Alerts go to `data/alerts/alerts.jsonl` plus a Windows notification, only for `validated` detectors: today
announced **Binance** delistings. To stop them, set that detector back to `maturity: implemented` in
`agent.yaml`. Promoting any other one (`validated_for: [...]`) stays the operator's decision.

## Warning board (`board`)
Lists coins that still trade somewhere and show at least two **independent kinds** of sign: an exchange risk tag
(Binance Monitoring, Gate/KuCoin ST), a closed wallet (both directions), a delisting announced or scheduled
elsewhere. Rules found by checking it against the exchanges: only markets that really trade count (Binance keeps
2,375 removed pairs as BREAK); a closed wallet counts only where it is rare (Gate: 27 % of coins, so ignored;
Binance 3 %, KuCoin 1 %, Bitget 0.4 %, Coinbase 0 %); signs an exchange shows only because it is itself delisting
the coin do not count. On 2026-12-06 it listed 2 coins for Binance (INIT, OSMO), each re-verified by hand.

## Run time (measured 2026-12-06, 4-core PC)
`poll` 16 exchanges 56 s · `watch` 23 sources 56 s · `fast` 8 s · all three together 61 s. It was 243 s until Gate was
limited to spot: one Gate request (`/futures/usdt/contracts`) alone takes ~93 s from here, and ccxt also pulled
3,832 option markets; OKX is limited to spot+swap too (10.8 s -> 2.4 s). Gate perpetuals are therefore not watched.
`board` takes ~3 s and ~110 MB. Binance answers ~48 requests at 3/min per source without a 429.

## How it stays honest
- A failed, empty or half-sized reply is a **failure** (state kept, health recorded), never "nothing happened".
- The first read of a source is a baseline. Only still-future removals are reported then (`first_observation`).
- Events are written **before** the saved state advances; ids are stable across a retry.
- Announcement text is untrusted: only tokens, pairs, date and reason are taken. A reason is set only when the
  text states it. Notices that name no coin in the title are **counted** in the `watch` output.
- Parser checks: a watchdog counts notices that yield no coin, and **golden articles** (config/golden.yaml) are
  re-read every round; if a site rewords its page they fail first and the source goes red.
- Two processes never write one file at once (`core/filelock.py`): without it, concurrent status writes lost
  ~90 of 120 entries in a test.
- Outcomes: no sample when the event time is unknown (a diff wider than 2 h); a missing candle is "no data",
  never 0; fewer than 10 coins **or** 5 separate occasions is `insufficient sample`.

## What A015 has measured about itself (2026-12-06)
All from past public notices, descriptive, never a forecast (`outcomes report`):

| Question | Result | Care |
|---|---|---|
| Binance delisting notice, price after it | 54 coins, 13 announcements: median −14.9 % at 1 h, −20.5 % at 24 h, −36.4 % at 7 d | coins in one notice move together |
| Does liquidity set the size of the fall? | Not distinguishable from none (rank −0.21, p 0.12; resampling announcements −0.48 to +0.06) | an earlier run said "yes, reversed" because the volume included the hour of the news (fixed) |
| Binance spot listing, from the first tradable price (5 min after open) | 34 coins, 32 open times: median −0.8 % at 1 h, −7.2 % at 24 h, −13.2 % at 7 d, 32 % up at 24 h | the first 5-minute candle itself: median +30.7 %, 85 % up (not capturable) |
| Does a delisting spread from Binance to OKX? | 30 assets delisted by both; 4 followed Binance within 30 days, 1 led it; median gap months either way | no tight follow-the-leader |
| Does the warning board lead delistings? | **Not measurable yet**: needs 28 days of daily snapshots | being recorded now |

Notices now carry A015's own numbers (`own_evidence`) instead of borrowed ones.

## Accuracy of `DELISTING_ANNOUNCED` on Binance (2026-12-06) — promoted
`evaluate --pages 8` checks each past claim against Binance's current market list. Full run: **160
announcements, 583 claims (54 assets, 529 pairs): 583 confirmed, 0 wrong, 0 unverifiable**. A claim counts as
confirmed only if the market existed and no longer trades. On the operator's decision the detector is
`validated` **for Binance only**. What this does not show: how many real delistings are **missed**, whether the
stated hour is right (only the removal), and nothing about other exchanges. The detector gives no confidence
score, so there is no calibration to check.

## First measured result (2026-12-04)
`outcomes backfill --pages 8`: Binance "Will Delist" announcements, Oct 2025 – Oct 2026,
**54 coins from 13 announcements**. Price from the announcement:

| After | Median | Against BTC | Share down |
|---|---|---|---|
| 1 hour | −14.9 % | −16.0 % | 89 % |
| 24 hours | −20.5 % | −21.8 % | 89 % |
| 7 days | −36.4 % | −34.4 % | 93 % |

Read it with care: coins in one announcement move together (13 occasions, not 54 trials; the
per-announcement 24 h median is −18.9 %); it is the move **from the announcement**, and the first 5-minute
candle already holds part of it, so it is not what a trader could have got; no fees or slippage; one exchange.
It is description, not validation.

Quoted third-party figures still used as `historical_context` on `NEW_LISTING` / `DELISTING` (Binance ~+41 %,
Bybit ~+61 %, Coinbase +20–30 % listings; −25…−30 % delistings; sources in git history of this file) are
**not** A015's own measurements.

## Limits
- Times: an hour is shown only when the notice states it in UTC, otherwise `--:--` (a `UTC+8` time is not
  converted). Where pairs close on different days, the earliest is reported.
- Only announced Binance delistings may alert; every other detector is unvalidated.
- Poll interval 15 minutes; only Gate pushes live. Telegram (`t.me`) is unreachable from this network.
- Binance rate-limits its web endpoints (HTTP 429) after bulk reads; the source then fails visibly and retries.
- A001 cross-check says "not observed" unless A001 ingested at least half of the window's blocks.
- Bybit answers only sometimes from this network.
- Gate perpetuals are not polled (see Run time); Gate spot, tags, wallets and its live feed are.
- Diff-based `DELISTING` seldom fires on Binance, which keeps removed pairs listed as `BREAK`
  (`STATUS_CHANGE` and the announcements cover it).
- Bybit announcements unreachable and Bitstamp failed from this network; OKX wallet status needs a key.
- Gate's article pages refuse scripted reads, so a Gate notice naming no coin stays unread (counted).
- Title and article parsing is heuristic; an unfamiliar layout yields no coin (counted in `watch`).
- If one Binance article cannot be fetched, that announcement source fails (visibly) until it can.
- `where` reads saved snapshots: only polled exchanges are current; each line says its age.

## Layout
```
config/      exchanges.yaml · watch.yaml · detectors.yaml
core/        watcher · outcomes · coin_map · watch_plan · event_log · poll_status · config_loader
detectors/   market-diff detectors · derivatives.py · signals.py (early warning)
tools/       ccxt_market_poller · watch_sources · sources/exchange_state · text_feeds/announcements · prices
memory/      snapshots, watch state, event_log, outcomes.json (runtime, never committed)
tests/       222 tests, no network
```
Platform side: `bootstrap/relays/a015.py` (13 event types, `config/events/a015.*`),
`bootstrap/consumers/{risk_flagger,alerter}.py`, `bootstrap/crosscheck.py`; T01 reads the flags in
`backend/safety/pause_flags.py`.
Design: `docs/superpowers/specs/2026-12-04-a015-v2-design.md`.
