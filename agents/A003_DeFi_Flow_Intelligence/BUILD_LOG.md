# A003 BUILD_LOG (append only)

## 2026-11-07 · Docs-first design (BUILD-NEW: agent.yaml, README.md, config/*, docs/*)

**Goal.** Turn the README-only scaffold into a reviewed, registrable design before any code.
**Basis.** Research report `reports/A003 DeFi flow design review.md` (3 researchers: sources, detectors, repo fit) + operator's 145-source registry. Web claims are mostly search snippets; unverified items are marked V/TBV.
**Rulings made.** Detector maturity `planned` -> `implemented` (fleet vocabulary); confidence withheld, 0.60 = policy cap; FLOW-01 quantity-based (`dTVL = P + F + C`); v1 = FLOW-01, DRAIN-02 (+concentration), STABLE-05, v2 = MIGRATE-03, UTIL-04; `model.tier: none`; tools `http.get/brain.query/brain.write/store.read`; trust 1; memory ns `defi`; Section "money ka sach" replaced by "what this tells you and what it does not" (deviation-only).
**Not done.** No code, tests, CLI, adapter, events; sentinel not run for A003; `sources/README.md` S-ID merge and A001 ownership edit not made; protocols seed list empty.
**Self-critique.** Fragile: all rate limits/free tiers unverified; the decomposition formula and the 28-day/8-week history rule are our derivations; thresholds are placeholders. Assumed: sentinel accepts `implemented` and `secrets`/`budget` manifest keys (not run). Untested: everything.
**Open questions for the operator.** (1) Ownership of S075/S102/S103/S104 — A003 protocol/pool level, A001 address level, separate clients (default)? Shared client would be a REFACTOR of working A001 code. (2) Chains Ethereum + Base + Arbitrum + Solana(DeFiLlama)? (3) Aggregates + short-retention raw store OK? (4) Which API keys to obtain first (Blockscout)? Secrets boundary — keys are yours to create. (5) Team: stay Intelligence (A-series) under ADR-0006?
**Next session starts at** step 2 of the README build order: rate-limit probe, then offline fixtures + tests (first test: `dTVL == P + F + C`), then run `python -m security.sentinel`.

## 2026-11-08 · Offline build (BUILD-NEW core/, sensors/, ingestion/, validation/, normalization/, store/, detectors/, cli.py, tests/; MINOR-FIX agent.yaml status -> partial)

**What exists.** Layered pipeline: `core` (models, `decompose` dTVL=P+F+C, `robust` median/MAD z, config, demo data) < `sensors` (injectable-fetcher HTTP, DeFiLlama, DexScreener) < `ingestion` (raw capture + provenance) < `validation` < `normalization` < `store` (SQLite, last_observed) < `detectors` (FLOW-01 with raw/ex_native variants, DRAIN-02 drops only, STABLE-05 needs >=2 venues + duration). CLI `doctor/demo/poll`. Kernel: `bootstrap/adapters/a003.py` (intent `latest_findings`, brain writes scoped to `defi`) registered in `bootstrap/wire.py`. 20 agent tests (behavior, regression, architecture) + 4 adapter tests; sentinel scan A003 PASS; 205 tests passed across agent, bootstrap, security, tests.
**Rulings.** Series with USD-only TVL are rejected (flow not derivable). Every finding is muted (`alert_allowed False`, confidence `withheld`). Short history / zero prior TVL / <2 venues / pool below filter -> `cannot_be_determined`. Poll isolates each source; any failure -> exit 1, never stored as complete.
**Not done / untested.** Live poll never run (DeFiLlama `/protocol/{slug}` field names `tokens`/`tokensInUsd` assumed from memory, unverified); rate-limit probe; `ex_looped` variant; MIGRATE-03/UTIL-04; bus events + relay; backtest; protocols seed list empty (poll needs `--protocols`); STL seasonality from detectors.yaml not implemented (plain robust z); `Store.mark_observed` is written but no stale-source event yet; domain/manual docs `05-data-sources.md` unchecked.
**Self-critique.** Fragile: daily-spacing assumption in FLOW-01 coverage; first live payload may break the validator. Assumed: sentinel accepts the manifest keys (it did). Thresholds are placeholders.
**Open questions.** Which protocols to seed (top-N by TVL)? OK to run the first live poll (public GETs, no keys)? A001 ownership of S075/S102/S103 still open.
**Next session starts at** one live `poll --protocols <a few>` to verify payload shape, then fix validator, then stale-source handling and a labelled-event backtest.

## 2026-11-08 (later) · Real-data hardening, calibration and backtest (MINOR-FIX sensors/http.py, validation, normalization, detectors/*, cli.py, config/*; BUILD-NEW evaluation/*, detectors/coverage.py, tests/test_security.py, tests/test_realdata_shapes.py, docs/backtest.md)

**Found by probing live (the gaps):** (1) 17% of aave-v3 rows have negative token balances: now flagged and their steps skipped, not dropped and not bridged. (2) `/protocol/{slug}` is 31 MB: 64 MB cap, streaming-safe read. (3) `bridges.llama.fi` is paid (402): MIGRATE-03 stays blocked. (4) DexScreener has no history, so DRAIN-02 now uses DeFiLlama yields `/chart/{pool}` (free, daily). (5) DexScreener returns spoofed stablecoin symbols: pegs use canonical contracts + 1M liquidity floor only. (6) Last DeFiLlama row is a partial day: not scored, previous complete day used; a flagged latest day never falls back silently. (7) Flow baseline was the whole history: now trailing 90 steps. (8) Noisy CLI: now counts + deviations only.
**Security (chunk):** https-only, host allowlist, redirect guard, input regexes (slug/pool/address), size cap, timeout, throttle, bounded retry, raw retention; 7 security tests. No keys are used anywhere.
**Calibration ("training") on real data:** FLOW-01 z>=8, |F/TVL|>=20%, outflow only; test (>=2025) false-alert 0.35%/protocol-day, recall 51% (29/57, CI 38-63%). Draft default z>=3 gave 10% false alerts. Not better than a naive USD-TVL>=30% rule (49%). Details: docs/backtest.md.
**Not done / still unverified:** DeFiLlama published rate limit/ToS; hack labels only from DeFiLlama (small test set); DRAIN-02/STABLE-05 thresholds unmeasured (DRAIN borrows FLOW-01's); inflow side uncalibrated; no seasonality (STL), no ex_looped; canonical stablecoin addresses are from memory of public contracts, re-verify against issuer docs; MIGRATE/UTIL blocked; no scheduler (poll is run by hand or by the orchestrator); `memory/` runtime data is git-ignored.
**Open questions for the operator.** (1) Promote FLOW-01 to `validated`? Recommendation: no (edge over naive rule unproven, confidence uncalibrated, 57 test events). (2) Add paid/other hack-label sources? (3) OK to schedule `poll` every 24 h via the supervisor? (4) A001 ownership of S075/S102/S103 still open.
**Next session starts at** more labels (Rekt/De.Fi) and a depeg set for STABLE-05, then confidence-calibration bins, then bus events/relay.

## 2026-11-08 (pre-commit check) — MINOR-FIX / BUILD-NEW
- `evaluation/backtest.py`: `evaluate(split=...)` + `--multi` (3 cutoffs, 2023/2024/2025). Result in docs/backtest.md: same thresholds chosen each time, false alerts < 0.5% out of sample; edge over naive rule only at 2023.
- 52 agent tests pass; sentinel A003 PASS. Unrelated: `bootstrap/tests/test_adapters.py::test_a001_metrics_db_query_through_bus` times out (60 s) — A001 untouched in git; a001.db is 500 MB and was being written today. Not caused by A003; unfixed.

## 2026-11-09 — BUILD-NEW
- Committed 9be79dc. `evaluation/depeg.py` + `sensors/defillama.stablecoin_prices` (D003 `/stablecoinprices`): measured 50 bps base rate on real daily prices (USDC 2.5%, USDT 2.2%, DAI 2.2% of days) — see docs/backtest.md.
- `bootstrap/relays/a003.py` + 3 event schemas + `produces` in agent.yaml + `bootstrap/tests/test_relay_a003.py` (4 tests). Still open: poll scheduler, DRAIN/STABLE labels, STL, ex_looped, A001 ownership of S075/S102/S103/S104, issuer-verified stablecoin addresses, DeFiLlama ToS/limits.

## 2026-11-09 (later) — BUILD-NEW / MINOR-FIX
- `cli watch` scheduler (interval floor 15 min, doubling backoff on failure, survives a crashed cycle) + platform wrapper `python -m bootstrap.relays.a003` (poll then publish each cycle; the agent never imports the platform — test_architecture caught my first attempt).
- DRAIN-02 measured on real yields pool history (`evaluation/drain.py`): borrowed z=8 gave 0.60% false alerts (over budget) / 19.6% recall; set z_cutoff 15 -> 0.35% / 15.9% (in-sample, survivorship caveats in docs/backtest.md).
- Seasonality tested (`evaluation/seasonality.py`): weekend effect exists but a weekday-matched baseline changes nothing (0.34% vs 0.35%, recall 29/57) -> STL not added. `ex_looped` stays blocked (no per-position data).
- Verified from issuer pages: USDC x4 (Circle), USDT-eth (Tether), DAI (Sky chainlog). USDT-arbitrum not found -> removed. DeFiLlama: no official free limit published; ToS bars republishing and commercial scraping without consent (docs/sources.md 5a).
- Ownership of S075/S102/S103/S104: default "A003 uses its own thin clients, A001 keeps the registry entries" (docs/sources.md 5), reversible.
- Cross-agent fix (MINOR-FIX): A001 `database/connection.py health()` used COUNT(*) on a 423k-row table (24 s) which timed out the bus `metrics` op; now MAX(rowid) for transactions (exact unless rows deleted; reported in `rows_approximate`). A001 database + interfaces tests (66) and bus adapter tests pass.
- Still open: Rekt/De.Fi labels (not evaluated), intraday multi-venue depeg history, confidence-calibration bins, USDT-solana address unverified, DeFiLlama published limit.

## 2026-11-11 — BUILD-NEW (the "cannot do" list)
- Inflow: measured false-alert gate z>=25/>=20% (test 0.36%); recall unmeasurable (no labels). flow.py + detectors.yaml + test; an old regression test asserting "inflow never flagged" was deliberately superseded.
- Intraday depeg: `sensors/binance.py` + `evaluation/depeg_intraday.py`; **api.binance.com added to the sensor allowlist** (public klines, history only; live prices stay A005's). Mar-2023: alert 15 min after first print; hourly base rate 0.065%.
- Shadow ledger: `Store.record_shadow/label_shadow`, `cli shadow [--label ...]`, filled by every `poll`. The ONLY route to measured precision / `validated` / live alerts; needs >= 30 human-labelled outcomes.
- Probed and still blocked: poolsBorrow 402 (UTIL-04), bridges 402 (MIGRATE-03). Address-level stays A001's by design.

## 2026-11-27 — BUILD-NEW / MINOR-FIX (weakness list)
- `evaluation/labels_extra.py` + `sensors/http.get_text` + allowlist host `raw.githubusercontent.com` (labels only) + `defillama.defihacklabs_readme`: second label source; result 0/3 independent events detected (n too small), 20/32 overlap. Test caught a real parser bug (`10.2BNB` read as $10): fixed.
- `detectors.mark_corroboration`: every finding carries `independent_families`; single-family deviations say so. Relay coverage note + `terms:` block in config/sources/a003.yaml (DeFiLlama internal-use) + `tests/test_independence.py` (5 tests).
- USDT-solana removed from canonical stables (unverifiable). Concurrent session also edited cli/store/flow/http (inflow, shadow ledger, Binance depeg); my edits there were small, in-place.
- Scheduler: first live attempt (2 cycles) hit DNS failures on every request — the loop survived, backed off and exited rc=1 (that is the failure path working); see run 2 below.
- Scheduler run 2 (live, 2026-11-27): `watch --every 900 --cycles 1 --pools 10` -> 15 protocols + stablecoins + 10 pools polled, rc=0, 0 deviations (FLOW 14 none_observed, DRAIN 28, STABLE 3), old pool ids correctly reported `system.source.stale` (384 h). Only one cycle was run live; the multi-cycle loop is covered by tests plus the failed first run (survived, backed off, exited rc=1).
- Shadow mode started 2026-11-27: detached hourly `cli watch --every 3600 --pools 30` (log memory/watch_shadow.log). Label outcomes with `cli shadow --label`.
- 2026-11-27 bug sweep: SQLite WAL + 30 s timeout (poll vs `cli shadow` lock), bad label outcome no longer a traceback, stale-source log capped at 5 lines, dead var / unused import / ambiguous name cleanups; shadow watch restarted (new pid) to load fixes.

## 2026-11-28 - A003 check-up (MINOR-FIX live/supervisor.py + tests, agents/A003_*/{agent.yaml,config/detectors.yaml}; data correction docs)
- A003 had no scheduler after reboot (detached `cli watch` gone, shadow ledger 0 rows): added job `a003` (hourly, slow lane) to the supervisor.
- Manifest claimed MIGRATE-03 / UTIL-04 `implemented` with no code: removed from `evidence.detectors`; config marks them `planned`.
- Docs synced (README, detectors, data-contract, AGENTS row, PROJECT_STATE, manual, teams, sources).
- Fragile: the supervisor itself must be running (it was not: last heartbeat 2026-11-09); one failed source retries the whole poll. Untested: long-run behaviour of the hourly job.
- Open: widen beyond 15 protocols (30 labels would otherwise take about 1.5 years, estimate); A001 source ownership.
- Next: label shadow outcomes (`cli shadow --label`).
- MINOR-FIX (store/db.py + regression test): each poll left its partial-day row behind, so FLOW-01 said cannot_be_determined for 14/15 protocols. A new batch now supersedes rows from its first ts. Live re-poll: FLOW 14 none_observed (was 1), DRAIN 34 (was 6). 99 tests (A003 + adapter + relay + live) pass; sentinel A003 PASS (fleet HOLD is T03, not from this change). Shadow results from 2026-11-27/28 polls before the fix are unreliable.

## 2026-11-29 - live check (MINOR-FIX cli.py, store/db.py, tests)
- 273 tests (A003 + bootstrap + security + live) passed before the fixes, 66 A003 tests after; sentinel A003 PASS (fleet HOLD = T03).
- Fixed: `doctor` FAILED once MIGRATE/UTIL were marked `planned`. Pools leaving the top-30 were never re-polled (stale forever, bus health bad, a drained pool lost): poll now follows every tracked pool. Live re-poll: 39 pools, 0 stale, 0 deviations, rc=0.
- Found: supervisor was not running after the 2026-11-28 reboot (no autostart). Started by hand. Open (operator): install a Startup shortcut to start-live.vbs.
- Fragile: tracked pool set only grows. Shadow ledger still 0 rows, so precision is unmeasured and detectors stay muted.

## 2026-12-16 - remaining-items sweep (MINOR-FIX cli.py, store/db.py, config, tests)
- Poll failures: supervisor logs only a command's last line, so ~half of the hourly polls showed `exit=1` with no cause (12 of the last 20 on 12-14..16). `poll` now records each failed source (`FAILURES`) and the `watch` line names them (`failed: <source> <ExcType>: <msg>`). Cause still UNKNOWN: a manual live poll right after was clean (15 protocols, 47 pools, 0 FAILED), so failures look intermittent (network/API); the next failing supervisor run will say which source.
- Tracked pools aged out (latest liquidity below the detector floor dropped, capped at 120 largest) so the set cannot grow without bound; test added.
- USDT-solana re-verified on tether.to/en/supported-protocols (+ CoinGecko) and restored in canonical stables.
- The one shadow deviation (DRAIN-02, 2026-12-07, morpho-blue Base GROVE-STEAKUSDC, $295M -> $168M, still ~$147M on 12-16): gradual vault withdrawal over ~10 days, no sign of an exploit in the data. Not labelled: labels are the operator's (`cli shadow --label`).
- Not done (needs paid data / operator): MIGRATE-03, UTIL-04, `ex_looped`, more label sources, widening beyond 15 protocols, DeFiLlama consent for any external use.

## 2026-12-25 - hack reports (BUILD-NEW), from the dropped agent A016
- DET-DEFI-INCIDENT-06: SlowMist (D146) and DefiLlama (D007) every 30 min, `incident` table, relay and app rows. Muted, a report and not a detection. Study: `research/incidents/REPORT.md`. Root BUILD_LOG 2026-12-25 (fleet, 2).
- Fixed on the way: the librarian now records `a003.*` in brain namespace `defi`; before, no A003 event reached the brain.
