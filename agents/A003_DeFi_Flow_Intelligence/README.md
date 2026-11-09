# A003 — DeFi Flow Intelligence

> **Status: `partial`** · trust 1 (read-only) · `execution_enabled: false` · Intelligence Team (A-series)
> Built 2026-11-08 and run on REAL data: live poll of 15 protocols + 30 pools + stablecoins works; FLOW-01 calibrated and backtested on 249 real protocols (see [docs/backtest.md](docs/backtest.md)); 3 muted detectors, hardened sensors, kernel adapter, 52 tests. Source rate limits still unverified; DRAIN/STABLE thresholds unmeasured.
> Run: `python -m agents.A003_DeFi_Flow_Intelligence.cli doctor | demo | poll --protocols <slug...>`; tests: `python -m pytest agents/A003_DeFi_Flow_Intelligence/tests`.
> Manifest: [agent.yaml](agent.yaml). Docs: [detectors](docs/detectors.md) · [sources](docs/sources.md) · [data contract](docs/data-contract.md) · [BUILD_LOG](BUILD_LOG.md).

## Role (one line)

Observe liquidity movement across DeFi protocols and report **measured deviations from a stated baseline**, with sourced provenance and coverage. Never advice, never a trade, never a verdict on intent.

## What it tracks

| Area | What is measured |
|---|---|
| TVL flow | Change in locked value split into price effect, flow effect and cross term (per token quantity) |
| Pool liquidity | Sudden drops and concentration (top-N share / HHI) |
| Stablecoins | Supply by chain, peg deviation (bps) across two venues, pool composition |
| Migration (v2) | Net liquidity shift between protocols/chains, bridge locked vs minted |
| Lending stress (v2) | Utilisation vs the market's *current* kink |

## What it does NOT do (hard limits)

- No order, trade, signing or fund movement (`execution_enabled: false`).
- No "buy / sell / bullish / bearish / signal / manipulation / rug" wording. Observed deviation only.
- No "nothing found" without proof the window was observed (`coverage_required_for_absence`).
- No fabricated source. "Cannot be determined" outranks a guess.

## What this tells you, and what it does not

Each finding states: the observed change, the baseline it is compared with, the coverage of the window, and the **alternative explanations that this data cannot separate** (e.g. looping, incentive-driven TVL, adapter revision, flash-loan one-block spike, stale price). A finding is a hypothesis for the orchestrator to fuse; it is not a verdict, and a trade decision is never A003's (that is the Trading Desk, through the sentinel gate).

Confidence is **withheld** until a labelled backtest measures each detector's error rate. The manifest `ceiling: 0.60` is a policy cap, not a measured value.

## Boundary with A001 and A005

| Agent | Owns | A003 relation |
|---|---|---|
| A001 | Address / transaction level (whales, wallet flows) | A003 does protocol/pool aggregates; correlation happens in the orchestrator, never by import |
| A005 | Binance spot prices | A003 may take token price as a bus input only |
| A002 / A004 | News / sentiment | Consumed via the bus; no duplicate connector |

Source-ownership conflict (DeFiLlama S075, DexScreener S102, GeckoTerminal S103, Jupiter S104 are assigned to A001 in `sources/README.md`) is **open — see BUILD_LOG**. Default: A003 owns protocol/pool-level use; A003 gets its own thin `http.get` client and does not import A001 code.

## Pipeline

```
sensors -> ingestion -> validation -> normalization -> store -> skills -> intelligence -> decision
```

Layout (target; created as built): `config/ (detectors.yaml, protocols.yaml)`, `docs/`, then pipeline packages and `tests/` (behavior, regression, architecture). Raw responses go to `data/raw/` with provenance; only aggregates are kept long-term. See [data contract](docs/data-contract.md).

## Fleet fit

Correlation rules from AGENTS.md §4 apply: fusion takes the *weakest* input's confidence, conflicts are recorded not resolved, provenance stays split, a correlation is a hypothesis until each half clears its own maturity gate.
Examples: A001 whale outflow + A003 pool drain; A002 exploit rumor + A003 TVL fall.

## Build order (offline first)

1. Manifest, README, docs, config, registry row (`enabled: false`) — **this step**.
2. Probe the free rate limits of DeFiLlama / GeckoTerminal / PublicNode; verify `/bridges` and `/hacks` free status.
3. Offline fixtures + `doctor` / `demo` CLI (A015 style), tests first: behavior, regression, architecture, and the identity check `dTVL = P + F + C`.
4. Provenance + coverage layer (raw store, last-observed, stale handling).
5. v1 detectors: FLOW-01, DRAIN-02, STABLE-05 (`implemented`, muted).
6. Live poll (keyless DeFiLlama + DexScreener), then Phase 1b Blockscout.
7. Backtest on labelled events -> `validated`; then `bootstrap/adapters/a003.py`, bus events, relay.
8. v2 detectors (MIGRATE-03, UTIL-04) when their data is available.

## Open questions for the operator

See BUILD_LOG 2026-11-07. Defaults assumed: first detector FLOW-01; chains Ethereum + Base + Arbitrum (+ Solana via DeFiLlama); aggregates-only storage plus raw payload; trust 1.

<sub>Evidence over confidence. A wrong confident answer is worse than none.</sub>
