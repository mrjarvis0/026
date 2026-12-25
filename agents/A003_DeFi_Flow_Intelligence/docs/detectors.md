# A003 Detectors

Built detectors (FLOW-01, DRAIN-02, STABLE-05): `maturity: implemented` (muted), ceiling 0.60 = policy cap, **confidence withheld**. Thresholds are in `config/detectors.yaml`; measurements in [backtest.md](backtest.md). Output is deviation only.

## Output template (every finding)

> Observed {metric} {delta} vs {N}d baseline (robust z = {z}, coverage {C}%). Not separable from: {alternatives}. Source: {source_id}, fetched_at={ts}. Confidence: withheld (detector not validated).

## Method (shared)

- Series: median/MAD x 1.4826 against a trailing 90-step baseline. No STL/weekday adjustment (measured: no gain). Heavy tails make normal-table z meaningless, so cutoffs come from the backtest false-alarm budget.
- MAD = 0 on sparse pools: absolute floor (`mad_floor_abs`).
- Minimum history (rule of thumb, unverified): 28 days hourly, 8 weeks daily; less -> "cannot be determined".
- Multiple pools -> control for multiple testing; report false alerts per pool-day.
- Change-point detection is a context flag only, never an alert.

## DET-DEFI-FLOW-01 (v1) — TVL flow net of price

USD TVL is not flow: a price drop moves TVL with no balance change. Work on token quantities q and prices p:

```
P = sum( q[t-1] * (p[t] - p[t-1]) )     price effect
F = sum( (q[t] - q[t-1]) * p[t-1] )     flow effect
C = sum( (q[t] - q[t-1]) * (p[t] - p[t-1]) )   cross term (reported, not hidden)
dTVL = P + F + C                         identity: asserted in tests
score on F / TVL[t-1]
```

Traps to encode: LP tokens -> decompose to underlying reserves and compare with the amount the pool invariant implies at the new price (residual = flow); rebasing tokens (stETH, aTokens) -> shares/index-adjusted quantity; reward/governance token inside TVL -> report `ex_native` variant; value assets with a price not taken from the watched pool; adapter edit step-change -> flag `data_revision`, not flow; looping -> `ex_looped` variant. Where only USD TVL exists, label the series "USD-denominated, not flow" and do not score it. The derivation is ours (not sourced): test with a fixture before any backtest.

## DET-DEFI-DRAIN-02 (v1) — pool liquidity drop + concentration

Pool liquidity change robust z + top-N share / HHI. Filters: min liquidity and min pool age. Descriptive only — no "rug" label. Flash-loan one-block spikes: end-of-block smoothing + intra-day reversal flag. Data: D022/D023 (+ D027 later).

## DET-DEFI-STABLE-05 (v1) — supply and peg

Peg deviation in bps on >= 2 independent venues + duration + pool composition imbalance (3pool-style one-sided withdrawal). Cross-check issuer transparency (D064/D065). No "failure" label. Stablecoin supply/chain shift from DeFiLlama stablecoins endpoints.

## DET-DEFI-INCIDENT-06 (v1) — a newly reported hack

It repeats a report, it does not detect a hack. Fires when an entry of SlowMist (D146) or DefiLlama (D007) was not in that list
before, the loss is 1 million USD or more or the target has a coin on Binance (same name only), for 7 days after the first
sighting. `first_seen` less `alert_ms` measures how late it is. Muted, confidence withheld; status `reported`, never `deviation`.

## DET-DEFI-MIGRATE-03 (v2, not built)

Bridge locked vs destination minted. Needs coverage proof for both chains and D006 free-status verified.

## DET-DEFI-UTIL-04 (v2, not built)

Utilisation normalised to the market's *current* kink (governance changes it; Aave USDT kink 94% -> 92% on 2026-10-21 per secondary sources). Needs on-chain params.

## Later candidates

BRIDGE-BACKING, ORACLE-DIVERGENCE (bps + staleness), LIQUIDATION-CASCADE, NEW-POOL-INDICATORS (feature checklist, never a probability).

## Manipulation traps (state in every finding's alternatives)

Looping, flash-loan one-block spikes, self-funded incentive APY, stale/manipulated price feeds, phantom TVL from governance token, double counting (not fully removable), adapter revisions. Aave/DeFiLlama looping dispute (Apr 2026) is unresolved; show raw/ex-native/ex-looped side by side — disagreement is a finding.

## Backtest plan (to reach `validated`)

- Positives (verify dates/amounts from DeFiLlama hacks first): UST (May 2022), Euler, Curve/Vyper, Nomad, Wormhole, USDC depeg (Mar 2023, use raw Curve 3pool logs, not summaries since sources disagree on sizes).
- Event time = earliest on-chain anomaly, not news date. Time-based split, never random.
- Negatives must be built: large legitimate flows (airdrops, migrations, listings).
- Report false alerts per pool-day with Wilson/Clopper-Pearson upper bounds (rule of three at zero events) and event-level recall with intervals (20 events -> about +/-20 pp).
- Biases to flag: survivorship, label lag, correlated forks, one event counted as many pool hits.
- Ceiling after validation = min(policy cap, Wilson lower bound of the held-out calibration bin). Few positives -> Platt/fixed bins, not isotonic. Block bootstrap by event for ECE/Brier intervals.
