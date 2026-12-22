# Session report - 2026-12-21 / 2026-12-22 (the app was built)

Branch: `feat/app-v1`, pushed. Merged into `main` on 2026-12-22 at `42d6a9d` (fast-forward). `main` is behind the branch
only by the scrollbar change and this report.

## What was built
1. **The app, all five screens** (`desktop/app/`): Home, Market, Events, Journal, Agents. It reads and shows; it never places an order.
2. **Start screen** (`desktop/boot.html`, `binance-map.js`): Binance top 100 by market cap, grouped by Binance's sector tags. It stays until Skip (works after 5 s); T01, A005, A013 and the supervisor start one at a time behind it.
3. **Home feeds**: A009 flow view (new agent, `partial`: top-200 taker flow, top-trader long share) and A003 stablecoin supply, both on a new supervisor lane `flow`.
4. **Journal store** `data/journal/journal.db`: the operator's own trades. No trade has been saved into it by me.
5. **Old data removed** (groups A to E, `docs/cleanup-2026-12-21.md`). Run data from the old worktrees is in `data/old-worktree-data/`; the rejected app's uncommitted work is in `archive/app-bw-uncommitted-2026-12-22.zip`.
6. No side scrollbar in the app.

## Verified
- Before the merge, in a clean copy: 3,592 Python tests passed (1 skipped), 94 node tests, sentinel scan with no FAIL (HOLD = T03 has no detectors).
- All five screens in real windows; a real fresh start of the start screen with services starting in order.
- At close (20:24 IST): app running (started by the operator 20:22), 4 services up, `live.json` 1 s old.

## Open, most important first
1. **Home counts Binance's tokenized stocks as coins** (29 of 200; -13M of the -146M 24 h net on the run checked). The start-screen map leaves them out; A009 does not. Fix in `agents/A009_Technical_Pattern_Intelligence/flow/universe.py` (Binance's `bStocks` tag).
2. **A001 flows job times out** (900 s, repeatedly). Whale exchange flow ends 2026-08-10, so Home's whale box is always empty.
3. **026 is not in Windows startup.** The laptop was shut down at 09:06 and 20:10 on 22 Dec; each time everything stayed off until the app was opened by hand. A startup entry needs his yes.
4. **The start-screen map uses Binance website endpoints**, not the documented API; `robots.txt` asks crawlers to stay out of `/bapi/`. `BOOT_MAP=a005` switches back.
5. The start screen appears only on a fresh start: closing the window hides to tray and reopening shows the dashboard (asked, not answered).
6. A009 ranks by keyless CoinGecko (credited on Home); Binance's supply figures could replace it. The "thin" mark covers 195 of 198 coins.
7. Not built: A009 order-block board (waits for his answers), Ctrl+K palette (not designed), A006 macro calendar.

## Not verified
Hours-long run and memory on this 4 GB laptop; widths under 1366 px; a real click on "Save trade"; changing the Market coin against the live A005.

## Watch out
- Another Claude session works in the same checkout (`research/improve`, `research/onchain`, the direction15 spec, uncommitted). Never `git add` a whole folder.
- The app runs from whatever branch is checked out in `F:\026`.
- A shutdown at 20:10 left `agents/A015_.../memory/symbol_snapshots/coinbase.json.tmp` (an interrupted write; A015 rewrites it).

## How to run
Desktop shortcut `026`. Tray > Quit and open again for a fresh start; Ctrl+R in the window reloads the page.
Detail: `BUILD_LOG.md` (2026-12-21 and 2026-12-22), `docs/manual/08-app.md`.
