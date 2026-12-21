# 08 - The desktop app (`desktop/`)

Windows app for the operator: five screens (Home, Market, Events, Journal, Agents). It **reads and shows**; it never places an order. Design: `docs/superpowers/specs/2026-12-20-026-app-design.md`. Build plan: `docs/superpowers/plans/2026-12-21-app-build.md`.

| Path | Role |
|---|---|
| `desktop/main.js` | Electron shell: starts T01, A005, A013 and the supervisor, shows `boot.html`, then `app/index.html`. Close = hide to tray. |
| `desktop/boot.html` | Start screen: logo, live market map from A005, service LEDs. |
| `desktop/preload.js` | The only bridge to the page: `window.api.get(name)` and `window.api.prefs`. |
| `desktop/ipc.js` | Main-process side: reads `data/market/live.json` (`feed`), runs Python snapshots with a cache, stores prefs. |
| `desktop/snapshot/` | `python -m snapshot <name>` prints one JSON object. Today: `agents`. Never counts rows or scans big tables (slow disk). |
| `desktop/app/` | The page: Preact + htm (vendored in `vendor/`, no build step), `lib/` helpers, `screens/`, `tests/`. |

Run: shortcut `026` (made by `desktop/install-shortcut.ps1`) or `npm start` in `desktop/`.
Tests: `npm test` in `desktop/` (node), `python -m pytest desktop/snapshot/tests` (python).
Checks: `SMOKE=1 SMOKE_SELECTOR=".apanel" APP_ROUTE=agents electron .` (exit 0 = bar rendered, feed text arrived, element appeared); `APP_SHOT=<png> APP_SIZE=1366x768 APP_ROUTE=agents` photographs the real window; `USER_DATA_DIR=<dir>` gives a test run its own profile so a running 026 does not block it.


## Events screen (chunk 3, 2026-12-21)
- Reader: `desktop/snapshot/events.py` (`python -m snapshot events '{"windowH":168,"includeUs":false}'`). Sources: A015 event log + `outcomes.json`, A005 event log, `data/arb/arb.db` (A013), A002 `narratives` + latest `impact_events` verdict, A003 `shadow` ledger, A001 `exchange_flow_hourly` (newest 400 rows by rowid), A007 only when `includeUs`. Each source is read on its own; a missing or slow store becomes `coverage[agent].ok == false` and the rest still answers. Rows: newest 12 per source and event type (the rest counted in `coverage[...].hidden`) so wallet-switch noise cannot hide delistings.
- Only a detector marked `validated` in the A015 manifest for that exchange (today: `DELISTING_ANNOUNCED`, Binance) lands in `validated`; everything else is an `unvalidated` row. "Coming up" = future `effective_at` of delisting events. Aftermath = median 24 h / 7 d price change from A015 `outcomes.json` (percent points), "too few" under 30 coins.
- Screen: `desktop/app/screens/events.js`; filters (window, type, US records) persist in prefs `events.windowH`, `events.type`, `events.includeUs`. Rows open their source in Explorer through `window.api.reveal(relPath)` (main process refuses anything outside the repo, `ipc.js insideRoot`). The page may only pass a 24/168/720 h window and a true/false US switch to Python (`cleanArgs`).
- Known gaps: macro slot text ("A006 is a folder with a README only") is fixed text, not read from the registry; A002 verdict is the latest impact event for the claim, "not assessed" when none; A001 values assume 18-decimal native units (Ethereum only); the 30 d window reads about 30 days of A015 event files (slow on this laptop, about 20-30 s).

## Market screen (chunk 4, 2026-12-21)
- Data: `data/market/live.json` (A005) read by the main process every 2 s; `desktop/app/lib/market.js` turns it into one coin's view (price, 24 h change from `light`, book, flow, turbulence, resting orders and futures rows from the full tier). Candles: `desktop/market-data.js` fetches Binance public klines (`data-api.binance.vision`, then `api.binance.com`), keeps a copy in `data/app/klines/<PAIR>-<tf>.json` (git-ignored) and labels it stale with the reason when the network fails. Timeframes 15 m / 1 h / 4 h / 1 d (96/96/90/90 candles).
- Chart: pure maths in `desktop/app/lib/candles.js` (`layout`, `niceTicks`), drawn as SVG in `screens/market.js` (deviation from the plan's canvas: testable without a window, no pixel-ratio handling). Dashed lines = biggest resting orders from `depth_profile`, always captioned "not support or resistance".
- Coin switch: the first 14 coins of `futures.symbols` as chips, the rest in a "More coins" list. Picking a coin without full data calls `window.api.selectCoin`, which writes `data/market/selected.json` (`{"symbols":["SOL/USDT"]}`, atomic) - the app's only write besides prefs, not an order - and shows "full data starts in about a minute". Light-data coins keep price, change, volume and the futures basics; book, flow and turbulence show dashed slots.
- Agents' findings about the coin: the Events snapshot (7 d, same cache) filtered by ticker or common name (`NAMES` in `market.js`). A009 order blocks: dashed "not built" slot.
- Not yet: T01's active symbol line from the mockup is not shown (no reader for it), and only a few coin names are mapped for the text match.

## Journal screen (chunk 5, 2026-12-21)
- His trades: `desktop/snapshot/journal.py`, SQLite `data/journal/journal.db` (git-ignored, created on the first save; reading never creates it). Table `trades`: coin, market (spot/futures), style (intraday/swing/position), side (long/short), entry, size, stop, target, signal ("what made you look", required, max 80 characters), why (max 1000), created_at. There is deliberately no column for an order id, exchange or key: the Journal records what he did on the exchange and never places, suggests or confirms an order. Saving goes `window.api.journalAdd` -> ipc `journal:add` -> `python -m snapshot journal-add <json>` (one argument, no shell; only the form's ten fields pass `cleanTrade`); Python validates again and its reason is shown on the form.
- Benchmarks: `desktop/snapshot/bench.py` reads T01 `trades.db` (modes `paper` and `paper_futures`: closed, won, open, total, the 9 latest closed futures trades), the verdict strings from `data/study/scoreboard.json`, and the T03 trend tracker (`trend_paper/state.json` and `diary.jsonl`: always-hold, SMA50 and MOM28 values on $1,000 per coin). Warnings are computed, not fixed text: "one trade explains the loss" appears only when removing the worst closed trade flips the total from negative to positive; "stop-loss ended N of these M trades" only when at least half did.
- "You versus the signal": a dashed slot with 30 dots (one per logged trade). Nothing is compared before 30 trades, and even at 30 it says the comparison is not built, because the signal outcomes are not graded yet.
- Known gaps: the signal chips "Home: top 3 buying/selling" are labels only (Home feeds do not exist yet); no edit or delete of a saved trade; the T03 "since" date is the first diary entry, not read from the tracker's own start.

## Home screen (chunk 6, 2026-12-21)
- Shown from what exists: the headline strip (market breadth from A005's `overview`, buyers' share of taker volume for the coins A005 streams in full), leverage (open interest and funding of coins that have it), stablecoin pegs (A003 `peg`, newest reading per asset, median across venues; supply itself is "not measured"), whale exchange flow (A001 `exchange_flow_hourly`, last 24 h net in ETH, always labelled "not validated" and "incomplete"), and 24 h movers (A005 `light`, price change only). Pure maths: `desktop/app/lib/home.js`; stores: `desktop/snapshot/home.py` (`python -m snapshot home`, about 1.5 s).
- Dashed "Not built" slots, on purpose: net money into the top 200 coins, the bought/sold/tier flowchart, top 20 by market cap, top 3 buying and selling, top traders. They need the flow collector (A009 flow view, plan Task 11b), a market-cap ranking Binance does not provide, and a top-trader feed. Nothing is shown as zero. The time chips and the Pressure | Whales | Both switch are not drawn (a hint line says they come back with the collector) so no control pretends to work.

## Polish (chunk 8, 2026-12-21)
- `desktop/app/tests/contrast.test.js`: the five palette colours and every hex text colour in `app.css` must reach 4.5:1 on black (spec section 9, item 9). It caught the form placeholder (2.9:1), now `#8a8d93`.
- Keyboard focus is always visible (`:focus-visible` outline). Motion already pauses on blur and with `prefers-reduced-motion` (chunk 1).
- Layouts were checked in headless Edge at 1366 and 1600 px for every screen and at 1920 px for Home, Market and Events; real Electron window pictures of Home, Market and Journal at 1366x768 (`APP_SHOT=<png> SMOKE_SELECTOR=<css> APP_SIZE=1366x768 APP_ROUTE=<screen>`, without `SMOKE`).
- Not done on purpose: the Ctrl+K command palette (spec section 9, item 12 says it is not designed, and he rejected whole designs made without asking), a Windows startup entry for the app (a system setting: needs his yes).

