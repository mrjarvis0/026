# Session report - 2026-12-20 / 2026-12-21 (app design, icon, boot screen)

Branch: `docs/app-design-2026-12-20` (pushed to origin; never merged into `main`, no PR).

## What was done
1. **App design, 5 screens** (Home, Market, Events, Journal, Agents), each decided with the operator one step at a time from real data. Spec: `docs/superpowers/specs/2026-12-20-026-app-design.md`. Final pictures: `docs/superpowers/mockups/FINAL/`. States and motion approved.
2. **Icon**: the operator's orange dot-matrix 026 logo, "tight" version, as `desktop/icon.ico` (7 sizes), `icon.png`, `icon.svg`. His originals in `F:\026-logo*.svg` are untouched.
3. **Desktop shell fix** (`desktop/main.js`): the fleet had been dead since 2026-12-18 because the shell stopped at "Dashboard not built". It now starts T01, A005, A013 and the supervisor without the old dashboard.
4. **Boot screen** (`desktop/boot.html`): dot-matrix 026 logo on top, a live market map (treemap of Binance top 50 from A005 `data/market/live.json`) in the middle, BTC/ETH ticker and service LEDs at the bottom. Handles stale feed, restarting services, half-written `live.json`. `desktop.log` rotates; `BOOT_SHOT=<png>` saves a screenshot of the real window.
5. Everything above is committed and pushed (last code commit `dd203ce`); this report and the leftover mockups/inventory/archive zip were committed afterwards.

## Verified
- Real Electron window screenshot with live prices (48 coins, LEDs green), `[boot] first push to the page: ok`, eight service processes up, headless Edge tests for fresh and stale states.

## Found, not fixed (operator's call)
- A005 ranks the top 50 by volume only, so tickers with empty spot permissions (NVDAB, SOXLB, ...) enter the map.
- Bybit is unreachable from this network (A015 sees 15 of 16 exchanges).
- A001 chain data: newest block is 2026-08-10 (bus health `A001:chain ok=0`). The Agents screen mockup showed file age, which overstates freshness; it must show the newest block time.
- The PC restart at 22:14 IST on 2026-12-20 killed every service; the startup shortcut `026-supervisor.lnk` did not bring them back. Relaunched by hand 2026-12-21 17:54 IST.
- RAM on this PC is 3.9 GB and about 92% used; the boot page runs a 2 s timer and an animated canvas (hours of uptime not measured).

## Still to do (nothing here was started)
1. Build the real app: five screens, build order in spec section 10. Only the boot screen exists as code.
2. Home needs three feeds that do not exist yet: top-200 taker flow, stablecoin supply, top-trader ratios.
3. Decide: filter restricted tickers out of A005; keep or drop Bybit in A015; put the desktop app itself (not only the supervisor) into Windows startup.
4. Fix A001 age on the Agents screen; decide about A001 chain ingestion (4 months behind).
5. A013 arbitrage: record 24 h, review, then the T05 plan. A001 catalog-vs-manifest "validated" conflict. T02 renumbering. The 10 empty folders and T04 questions he passed over (defaults used).
6. T01 futures desk: judge after about 30 trades (27 so far, win rate 33%, total -$32.46, too few to judge).
7. Merge `docs/app-design-2026-12-20` into `main` (or open a PR) when he decides.
8. Untested: boot page in a small window and after many hours.

## Never touched
Real trading engine stays locked. Nothing in the app places orders. No secrets read or entered.
