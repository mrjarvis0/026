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
