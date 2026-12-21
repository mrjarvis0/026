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
