# A003 DeFi Flow Detectors: methodology review

Method note: ~10 searches, snippets only (no full-page fetches). Items marked [DERIVED] are my own reasoning, not sourced. Items marked [UNVERIFIED] rest on weak or secondary sources.

## 1. TVL change: price effect vs net flow

### Takeaway
Decompose in token quantities, not USD: value each token's quantity change at a price, then separate price from quantity with a fixed-price counterfactual. DeFiLlama itself separates USD-TVL (price-driven) from an inflows metric built on balance differences.

### Cited Findings
- DeFiLlama TVL is USD-denominated (prices mostly CoinGecko), so an unchanged balance moves with price; a separate inflows metric uses day-to-day balance differences times prices — [DeFiLlama docs](https://docs.llama.fi) (via search summary; exact glossary wording unverified, check the official glossary).
- DeFiLlama dedups receipt tokens within a protocol and offers a double-count toggle across protocols — [DeFiLlama docs](https://docs.llama.fi).
- DeFiLlama excluded vesting tokens from default TVL in 2022 — [DeFiLlama docs](https://docs.llama.fi) (secondary summary).
- Research argues "total value restaked/locked" variants are more stable than TVL; a 25% ETH drop causes a nonlinear TVL decline — [Luo et al., arXiv 2404.11745](https://arxiv.org/pdf/2404.11745v5).

### Inferences [DERIVED]
Formula, per protocol/pool, tokens i, interval t-1 to t, q = token quantity (decimals-normalised), p = USD price:
- dTVL = sum_i (q_i,t * p_i,t - q_i,t-1 * p_i,t-1)
- Price effect P = sum_i q_i,t-1 * (p_i,t - p_i,t-1)
- Flow effect F = sum_i (q_i,t - q_i,t-1) * p_i,t-1 (start-price valuation), or the midpoint price for symmetry
- Cross term C = sum_i dq_i * dp_i. dTVL = P + F + C exactly. Report C separately or fold into F using the midpoint price; do not drop it silently (it matters in fast crashes).
- Run the anomaly detector on F / TVL_{t-1} (normalised flow), never on dTVL.
- Pitfalls:
  - LP tokens: decompose into underlying reserves (AMM v2/v3 reserves from pool state) before pricing. Priced LP tokens mix price and impermanent loss. Constant-product pools shift quantities with price (rebalancing), so a pure price move shows up as dq with no real flow. Fix: compare against the invariant-implied quantities at the new price (q_i* = sqrt(k / relative price)), and call only the residual "flow".
  - Rebasing tokens (stETH, aTokens): balance grows with no deposit; use shares or an index-adjusted quantity.
  - Reward/governance tokens: strip protocol-native tokens from TVL, or report ex-native TVL separately; their price is endogenous. Vesting/unlock inflows are not organic.
  - Price source: the price used must be independent of the pool being watched (otherwise a manipulated pool price corrupts both terms). Use a median across oracles and flag disagreement.
  - Receipt-token and cross-protocol double counting (see section 5).

### Gaps
- Exact current DeFiLlama inflow formula not read from primary docs.

## 2. Anomaly methods, history requirements

### Takeaway
Use median/MAD robust z on log-normalised flow, applied to seasonally adjusted residuals (STL) with a change-point layer for regime shifts. Thresholds are conventions, not calibrated for heavy tails, so they must be recalibrated empirically.

### Cited Findings
- MAD-based outlier detection with scale 1.4826 (consistent with SD under normality); 2.5 recommended cutoff by Leys et al. (3 also common); median breakdown point about 50% — [Leys et al. 2013 via search](https://arxiv.org/pdf/1707.09752v2.pdf) (arXiv link is a related paper; the Leys JESP article itself was not opened).
- Twitter S-ESD / S-H-ESD: STL decomposition, then ESD on residuals with median in place of trend for robustness; S-H-ESD for high anomaly share — [Hochenbaum et al., arXiv 1704.07706](https://arxiv.org/pdf/1704.07706).

### Inferences [DERIVED]
- MAD assumes symmetry and a nonzero MAD. On sparse pools MAD may be 0: add an absolute floor. For skewed flow, use a log-ratio or a quantile-based score (asymmetric MAD, or empirical quantile of a trailing window).
- Heavy tails: a z of 2.5-3.5 will fire far more often than a normal table implies. Treat the z threshold as a hyperparameter set by the backtest false-alarm budget per pool-day, not by theory.
- Seasonality: hour-of-day and day-of-week (weekend liquidity thins; Asian/US session gaps). Needs about 4+ full weekly cycles (28 days) for hourly data to estimate a weekly seasonal; for daily data, 8+ weeks. Rule of thumb [UNVERIFIED]: at least 2 full seasonal cycles for STL, and about 50+ non-seasonal observations for a stable MAD.
- Change points (PELT/BOCPD): use as a context flag (regime shift in baseline), not as an alert on its own; post-shift, reset the baseline and re-enter a warm-up period during which the detector is muted.
- Cold start: a new pool/protocol under the minimum history reports "cannot be determined" (matches the charter).
- Multiple testing: thousands of pools yield many tail events by chance; control with FDR or alert on aggregate-plus-pool agreement.

### Gaps
- No source found for DeFi-specific minimum-history numbers.

## 3. Labelled ground truth and honest FPR

### Takeaway
Positives are few and clustered (hacks, depegs, rug pulls). Report event-level recall with exact intervals, and an FPR per pool-day with an upper bound, never a point estimate alone.

### Cited Findings
- DeFiLlama hacks page exists at defillama.com/hacks (fields: date, amount, chain, technique); an API path api.llama.fi/hacks is mentioned by a third party, another gives /overview/hacks, so the exact URL is unconfirmed — [DeFiLlama hacks](https://defillama.com/hacks?id=2746); [Apify wrapper](https://apify.com/foxlabs/crypto-hacks-database) [UNVERIFIED endpoint].
- Rekt is an editorial leaderboard (not structured data) — [Alchemy on Rekt](https://www.alchemy.com/dapps/rekt); De.Fi publishes monthly REKT reports — [De.Fi](https://de.fi/blog/?p=9082).
- USDC March 2023: Curve 3pool saw large USDT withdrawals from about 20:00 UTC Mar 10, before the USDC price break; a surge in arbitrage trades preceded it — [EigenPhi](https://eigenphi.substack.com/p/usdc-depegging-victims-signals-and-opportunities); pool fell from $525M to under $400M — [Kaiko](https://research.kaiko.com/insights/usdc-depeg-bots); USDC low roughly $0.87; sources disagree on flow sizes (CEX-to-DEX $300M/h vs $1.2B/h) — [Chainalysis-derived summaries](https://coinchapter.com/?p=19033) [UNVERIFIED]; pull raw Curve logs/Dune instead.
- Rug-pull datasets: 27,588 Uniswap tokens — [arXiv 2201.07220](https://arxiv.org/pdf/2201.07220); TON DEX study defines rug via sudden TVL drop vs halted trading, best XGBoost AUC 0.84 — [arXiv 2509.01168](https://arxiv.org/abs/2509.01168); Solana SolRPDS (Feb 2021 - Nov 2024) — DOI 10.1145/3714393.3726487; leakage-aware framing (features strictly before withdrawal) — [arXiv 2603.11324](https://arxiv.org/pdf/2603.11324v1).
- Zero-event bound: Wilson upper bound is about 3.84/(n+3.84); rule of three 3/n; use Clopper-Pearson for few events — [arXiv 2109.12464](https://arxiv.org/pdf/2109.12464); [Statology](https://www.statology.org/a-concise-guide-to-the-statistical-rule-of-three/).
- April 2026: Aave TVL fell from $26.4B to about $17B after a KelpDAO exploit (Aave/DefiLlama looping dispute) — [Cryptonomist](https://en.cryptonomist.ch/2026/04/20/aave-tvl-looping-claims/) [secondary source; unresolved].

### Inferences [DERIVED]
- Also use UST/Terra (May 2022), Euler (Mar 2023), Curve/Vyper reentrancy (Jul 2023), Ronin, Nomad, Wormhole bridges as positives. Verify dates/amounts against DeFiLlama records; I did not verify them here.
- Labelled window construction: (1) pull hacks and depegs with timestamp t0 and affected protocol/pool addresses; (2) positive window = [t0 - L, t0 + H] with the event time as the earliest on-chain anomaly (not the news date); (3) exclusion buffer around t0 for negatives; (4) negative set = all other pool-days of the same pools plus matched control pools, over bull/bear/chop regimes; (5) freeze the split by time (train/tune earlier, test later), never random; (6) tune on part of the events, report on held-out events.
- Metrics: event-level detection (any alert in the lead window) with lead time; false alerts per pool-day and per week of fleet runtime, each with a Wilson/Clopper-Pearson upper bound; precision under realistic base rate, not the balanced set. With, say, 20 positive events, recall interval is wide (about +/-20 percentage points); say so.
- Known biases: survivorship (dead pools missing from lists), labels that include only reported hacks, label lag, same event counted as multiple pool hits, tuning leakage across correlated protocols (Curve forks).

### Gaps
- Could not read primary DeFiLlama API docs; no labelled depeg dataset located; no curated "non-event with big legitimate flow" negative set exists (must be built).

## 4. Detectors to add (deviation-only definitions)

### Takeaway
Define each as "observed X deviates from baseline Y by Z, data window W covered", with no causal label.

### Cited Findings
- Aave rates follow a two-slope kinked model with per-asset optimal utilisation (about 80-94%); governance changes parameters (USDT kink 94% to 92% on 2026-10-21) — [RareSkills](https://rareskills.io/post/aave-interest-rate-model); [CryptoBriefing](https://cryptobriefing.com/aave-raises-usdt-borrowing-costs-kink/).
- 3pool pre-depeg signals (large single-asset withdrawals, arbitrage surge) — [EigenPhi](https://eigenphi.substack.com/p/usdc-depegging-victims-signals-and-opportunities).
- Rug pull features (liquidity-pool and transaction-graph features) — [arXiv 2201.07220](https://arxiv.org/pdf/2201.07220).

### Inferences [DERIVED]
- UTIL-04: normalise by each market's current kink (read from on-chain params, since governance changes them). Alert on distance to kink and utilization jumps, and note rate-driven feedback (high utilisation raises rate, which attracts repayment). Plausible legitimate cause: parameter change.
- DEPEG: price deviation of stablecoin vs peg from at least 2 independent venues (DEX TWAP + CEX), plus pool-composition imbalance (3pool-style share). Report deviation in bps and duration. Do not label as "failure".
- BRIDGE-OUTFLOW: locked balance on source-chain bridge contract vs minted supply on destination; deviation = outflow z-score and backing ratio below 1. Needs coverage proof of both chains.
- ORACLE-DIVERGENCE: protocol oracle price vs independent median; deviation in bps and staleness (time since last update).
- CONCENTRATION: HHI of depositors / top-N share of pool liquidity, and its change. Descriptive, no rug label.
- NEW-POOL-RUG-INDICATORS: age, liquidity-lock status, owner privileges, deployer-controlled share of LP; output is a feature checklist, not a probability, until measured. Literature models exist (AUC around 0.84 on TON) but are not portable evidence.
- LIQUIDATION-CASCADE: liquidation volume per hour vs baseline, collateral price move, and bad-debt delta.
- All: require coverage evidence (blocks/pools observed) before any "no anomaly" statement.

### Gaps
- No standard threshold values found for these; all need backtest calibration.

## 5. Manipulation traps and stating uncertainty

### Takeaway
TVL and APY are cheap to inflate. Detectors should output a bounded claim plus listed alternative explanations, never a verdict.

### Cited Findings
- TVL inflation channels: leverage loops, wash deposits, incentive programmes, recursive cross-protocol counting; "sticky" vs "mercenary" capital — [The Crypto IT](https://www.thecrypto.it.com/post/what-is-fake-tvl) [low authority]; Solana double-counting investigation (CoinDesk, as cited) — [Fintech Blueprint](https://lex.substack.com/p/web3-solana-defi-tvl-substantially).
- DefiLlama says its Aave figures already have looping removed — [Blockport](https://blockport.io/latest-news/defillama-rebuts-aave-tvl-chaos-labs-rseth-layerzero-1-1-dvn/) (platform's own claim; contested).

### Inferences [DERIVED]
- Traps: looping (supply-borrow-resupply) inflates deposits and borrows together; flash-loan one-block spikes (use end-of-block and multi-block smoothing, flag intra-day reversal); self-funded incentives (APY from emitted token with price falling); oracle/pool price manipulation corrupting USD TVL; stale price feeds; phantom TVL from governance token deposits; bridge-minted duplicates.
- Uncertainty statement template: "Observed deviation D of magnitude M (robust z=Z, baseline N days, coverage C%). Not distinguishable from: legit rebalancing, incentive change, price-feed error, parameter change. Detector maturity: IMPLEMENTED/muted."
- Report ex-native, ex-looped, and raw variants side by side; disagreement between variants is itself reported.

### Gaps
- No quantitative estimate of what share of TVL is looped or double counted that I could verify.

## 6. Are the 0.60 ceilings sensible; calibration

### Takeaway
A ceiling is a policy cap, not evidence. 0.60 is defensible only as a placeholder before measurement; once validated, ceiling = what the held-out calibration curve supports (lower confidence bound), and may be well below 0.60 for low-prevalence events.

### Cited Findings
- Reliability diagrams plus ECE; post-hoc recalibration via histogram binning, isotonic regression, BBQ, Platt; temperature scaling recommended for NNs — [Guo et al., arXiv 1706.04599](https://arxiv.org/abs/1706.04599).
- Exact intervals for small counts — see section 3 sources.

### Inferences [DERIVED]
- With very few positives, isotonic regression overfits; prefer Platt/logistic on one or two features (robust z, coverage) or fixed bins with Wilson bounds. Pool across detectors only if score semantics match.
- Procedure: (1) frozen test events; (2) bin scores; (3) per-bin empirical precision at the realistic base rate, with Wilson lower bound; (4) set ceiling = min(policy cap, lower bound of the highest populated bin); (5) report ECE/Brier with bootstrap CI over events (block bootstrap by event/date, since pool-days are correlated); (6) re-check on a rolling schedule and mute on drift.
- Cross-agent fusion: weakest-link rule (AGENTS.md section 4) is consistent. Keep a single detector's ceiling lower than any ensemble claim.
- Pre-measurement, 0.60 conflicts with the maturity gate wording ("may not alert until validated"): confidence should be undefined/withheld, not 0.60. Recommend ceiling null until a measured rate exists, then data-set.

### Gaps
- No DeFi-specific calibration study found; the cited calibration paper is about neural-network classifiers, applied here by analogy.
