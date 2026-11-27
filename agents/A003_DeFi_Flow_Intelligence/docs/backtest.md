# A003 Backtest on real data (2026-11-08)

Reproduce: `python -m agents.A003_DeFi_Flow_Intelligence.evaluation.fetch --controls 60` (downloads + caches real DeFiLlama history, ~1 h) then `python -m agents.A003_DeFi_Flow_Intelligence.cli backtest`. Code: `evaluation/`. Cache: `memory/backtest/` (git-ignored).

## What "training" means here

DET-DEFI-FLOW-01 is a deterministic statistic (robust z of the quantity-based flow ratio), not a learned model. "Training" = calibrating its thresholds on real history under a false-alert budget, then measuring on a later period the choice never saw. Nothing else is fitted.

## Data

- 249 protocols with per-token quantity history (30 more had none: CEX-style or no `tokens` series), 270,698 scored protocol-days.
- Labels: DeFiLlama `/hacks` (D007, free): 255 incidents >= $1M, 2021+, mapped to a listed non-CEX protocol; 154 evaluable (>= 56 prior usable days and data in the event window), 73 not.
- Positive window: event day -1d..+3d, must show as an **outflow**. Negatives: days outside [event-14d, event+30d] of the same protocol's events.
- Split: train < 2025-01-01 (97 events, 145,674 neg days), test >= 2025-01-01 (57 events, 125,024 neg days).
- Calibration rule: grid over z {3..40} x min |flow| {0..20%} x direction {both, outflow}; keep cells with train false-alert rate <= 0.5% per protocol-day; take max train recall.

## Result

| | false alerts / protocol-day (95% CI) | recall of hacks (95% CI) |
|---|---|---|
| Draft default (z>=3, two-sided) on test | **10.0%** (9.8-10.2) | 74% (61-83) |
| **Chosen: z>=8, outflow, \|F/TVL\|>=20%** — train | 0.46% | 55% (53/97) |
| **Chosen — test (untouched)** | **0.35%** (0.32-0.38) | **51%** (29/57; 38-63) |
| Naive baseline: USD TVL drop >= 30% — test | 0.34% | 49% (28/57) |

## Multi-cutoff check (2026-11-08, `backtest --multi`)

Same real data, calibrate on days before each cutoff, test on days after it:

| Cutoff | Chosen on train | Test false alerts | Test recall | Naive USD-TVL -30% (far / recall) |
|---|---|---|---|---|
| 2023 | z>=8, \|F/TVL\|>=20%, outflow | 0.40% | 62/113 (55%) | 0.27% / 50/113 (44%) |
| 2024 | same | 0.38% | 43/82 (52%) | 0.37% / 42/82 (51%) |
| 2025 | same | 0.35% | 29/57 (51%) | 0.34% / 28/57 (49%) |

Reading: the chosen thresholds are the same at all three cutoffs (not a one-split fluke), and false alerts stay under the 0.5% budget out of sample each time. Edge over the naive rule is real only in the 2023 cutoff (+11 pp, but at higher false alerts); at later cutoffs it is a tie. Verdict unchanged: stay `implemented`.

## Honest reading

1. The uncalibrated draft threshold was unusable: it alerts on 1 protocol-day in 10.
2. Calibrated, the detector meets its budget out of sample (0.35% vs 0.5%) and catches about half of labelled hacks the same day or within 3 days.
3. **It is not measurably better than the naive "USD TVL fell 30%" rule** on this label set (51% vs 49%, intervals overlap). The z-score barely matters at this threshold; the minimum-size filter does the work. The quantity-based decomposition earns its keep by *explaining* a move (price effect vs flow, and by not flagging a pure price drop), not by detecting more hacks.
4. "False alerts" are an upper bound on wrong alerts: they include real but unlabelled flows (airdrops, migrations, exits). Labels are incidents with a DeFiLlama id; many hacks (CEX, no per-token data, multi-protocol) are not evaluable. 57 test events give a +/-12 pp interval.
5. Inflow side is not calibrated and is never flagged. DRAIN-02 and STABLE-05 have **no labelled set**; their thresholds are unmeasured (DRAIN borrows FLOW-01's).

## Status decision (operator)

All detectors stay `implemented` / muted, confidence `withheld`. Measured error rates now exist for FLOW-01 only. Promotion to `validated` is the operator's call (AGENTS.md section 10); recommendation: **do not promote yet** — the edge over a naive rule is unproven, confidence is uncalibrated, and the label set is small.

## STABLE-05 base rate (real daily prices, `evaluation/depeg.py`, 2026-11-09)

DeFiLlama `/stablecoinprices` (free, 2,136 days from 2021). Daily single-source prints cannot test the multi-venue/15-min rule, so only the threshold's alert pressure is measured. At 50 bps, one daily print is off-peg on **USDC 2.5%, USDT 2.2%, DAI 2.2% of days** (mostly 2021 noise), so a single-source 50 bps alert would be unusable; the detector's joint >=2-venue + duration requirement is what keeps it quiet. The Mar-2023 depeg is visible (USDC daily low 0.961, DAI 0.963; intraday was worse). No depeg labels were fitted; STABLE-05 stays unmeasured at the venue level.

## DRAIN-02 on real pool history (`evaluation/drain.py`, 2026-11-09)

Labels: the same DeFiLlama hacks, mapped to DeFiLlama yields projects of the same slug (top 5 live pools each): 107 event-pool windows with history (83 had none). Controls: 80 pools of projects with no labelled event; 155,091 negative pool-days (pool TVL >= $100k). Same scoring as the detector, drops only.

| Setting | False alerts / pool-day | Recall (95% CI) |
|---|---|---|
| Borrowed FLOW-01 (z>=8, drop>=20%) | 0.60% (over the 0.5% budget) | 19.6% (21/107; 13-28%) |
| **Chosen: z>=15, drop>=20%** | 0.35% | 15.9% (17/107; 10-24%) |

Caveats: **in-sample** (too few events to hold out); survivorship (`/pools` lists only live pools, drained pools are missing, and a hack usually hits one pool, not all five sampled); recall is therefore low and is not a protocol-level hit rate. Verdict: DRAIN-02 now has a measured false-alert rate but weak recall; stays `implemented`/muted.

## Seasonality (`evaluation/seasonality.py`, 2026-11-09)

Median |flow ratio| is ~33% lower on two weekdays (weekend effect: 0.0010 vs 0.0015). A weekday-matched baseline gave test false alerts 0.34% vs 0.35% and identical recall (29/57). **No measurable gain, so STL/weekday adjustment is not added** (YAGNI; measured). `ex_looped` stays blocked: DeFiLlama exposes no per-position leverage data.

## Inflow side (`backtest --inflow`, 2026-11-11)

No labelled inflow events exist, so **only the false-alert rate is measurable; recall is not**. Calibrated on days < 2025 to the 0.5% budget: z>=25 and >=20% (inflows are noisier than outflows: airdrops, deposits, migrations in). Train 0.45%, test 0.36% per protocol-day (463 alerts / 127,371 days, 249 protocols). Now wired as `inflow_z_cutoff` / `inflow_min_abs_flow_ratio`; an inflow deviation is an anomaly report, not a threat claim.

## STABLE-05 intraday (Binance USDC/USDT klines, `evaluation/depeg_intraday.py`, 2026-11-11)

Real 1-minute history for the Mar-2023 USDC depeg (single venue, USDT-quoted: a proxy, **not** a test of the >=2-venue rule). 1-min low 0.905. The 50 bps / 15 min rule fires **15 minutes after the first >=50 bps print**, and the first alerting run lasted 3,107 min. Over 38,537 hourly bars 2022-01..2026-11 outside that episode only 25 bars (0.065%) were off-peg by >=50 bps, all on 2022-05-11/12 (UST) and 2023-03-15 (tail of the same episode): no noise, only real stress. Limits: one venue, one coin, hourly bars cannot test the 15-min rule.

## Blocked, re-proved 2026-11-11

`yields.llama.fi/poolsBorrow` (lending supply/borrow, would feed UTIL-04) returned **402 Payment Required**; `bridges.llama.fi` is 402 too. MIGRATE-03 and UTIL-04 need a paid key or another source; nothing was faked.

## Next improvements (not done)

Add hack-label sources beyond DeFiLlama (Rekt, De.Fi: not evaluated — no API checked, and scraping their sites is a ToS risk); confidence calibration bins; intraday **multi-venue** depeg history (needs a second venue with history, e.g. GeckoTerminal OHLCV) for STABLE-05; shadow-mode labels (below).

## Independent labels (DeFiHackLabs, `evaluation/labels_extra.py`, 2026-11-27)

A second curator (public PoC repo, Apache-2.0; parsed from README + past/2021-2025): 914 incidents, 589 with a USD loss, 32 map by exact normalised name to a listed non-CEX protocol at >= $1M. **20 of those 32 are also in DeFiLlama /hacks** (agreement 62%); 12 are new. Frozen FLOW-01 thresholds (no re-tuning): **0 of 3 evaluable new events detected** (VeloCore, Shezmu, Platypus; 95% CI 0-56%). Three events say almost nothing, but they give no support either: the independent set is too small to confirm the 51% recall. Lesson kept: label bias is real (38% of mapped incidents are not in the first source), and the only fix is more independent labels / the shadow ledger.

## Known limits (investigator list, status 2026-11-27)

| Weakness | Status |
|---|---|
| Single label source | Partly addressed: second source added, tiny overlap-adjusted sample (n=3) |
| "False alert" includes real unlabelled flows | Open by nature: only the shadow ledger (`cli shadow`, >= 30 human labels) measures precision |
| DRAIN-02 survivorship (`/pools` lists live pools only) | Open: no free source of dead pools; forward shadow data avoids it |
| One data family | Mitigated: every finding carries `independent_families`; single-family deviations say so in their text |
| Small test set (57) | Open; each new independent label helps; CIs are printed, never hidden |
| USDT-solana address | Resolved by removal (not on Tether's page); only verified addresses remain |
| DeFiLlama ToS | Guarded: `terms:` in config/sources/a003.yaml (tested), relay coverage note says internal use only; productising needs consent or Pro API |
| Scheduler never run live | See BUILD_LOG 2026-11-27 |
