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

## Next improvements (not done)

Add hack-label sources beyond DeFiLlama (Rekt, De.Fi); confidence calibration bins; seasonality (STL); an ex-looped variant; intraday multi-venue depeg history for STABLE-05; pool-drain labels for DRAIN-02.
