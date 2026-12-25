# A003 — DeFi Flow Intelligence

> **Status: `partial`** · trust 1 (read-only) · `execution_enabled: false` · Intelligence Team (A-series)
> Runs on real data: 15 protocols + top yield pools + stablecoins, hourly via `live/supervisor.py`. FLOW-01 backtested, DRAIN-02 false-alert rate measured (recall weak), STABLE-05 base rate only. All 3 detectors muted; MIGRATE-03 / UTIL-04 not built (paid data). See [docs/backtest.md](docs/backtest.md).
> Run: `python -m agents.A003_DeFi_Flow_Intelligence.cli doctor | demo | seed | poll | watch | shadow | backtest`; tests: `python -m pytest agents/A003_DeFi_Flow_Intelligence/tests`.
> Manifest: [agent.yaml](agent.yaml). Docs: [detectors](docs/detectors.md) · [sources](docs/sources.md) · [data contract](docs/data-contract.md) · [BUILD_LOG](BUILD_LOG.md).

## Role (one line)

Observe liquidity movement across DeFi protocols and report **measured deviations from a stated baseline**, with sourced provenance and coverage. Never advice, never a trade, never a verdict on intent.

## What it tracks

| Area | What is measured |
|---|---|
| TVL flow | Change in locked value split into price effect, flow effect and cross term (per token quantity) |
| Pool liquidity | Sudden drops and concentration (top-N share / HHI) |
| Stablecoins | Supply by chain, peg deviation (bps) across two venues, pool composition |
| Hacks (2026-12-25) | New reports of SlowMist and DefiLlama, every 30 min: target, loss, coin on Binance if the name is the same, hours after the alert |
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

## Hack reports

`cli incidents` (or `python -m bootstrap.relays.a003 --incidents`, the supervisor's job) reads two public lists. An entry that was
not there before is news; the first look at a list is history. SlowMist is ahead of DefiLlama by a day or more, DefiLlama knows
some that SlowMist lacks. The same target within 5 days in both is one incident, and each list keeps its own loss.
**Measured** (`research/incidents/REPORT.md`): 49 hacks of coins on Binance, 2021 to 2026. The coin had already lost 4.6 % on
average when the alert came; what follows is not proven to be a fall. It is information, never a signal.
From the dropped agent A016 (its plan is in git before 2026-12-25). Not built: governance votes (its own plan found no effect on
prices) and hard forks (a calendar, better placed with A006 or A015).

## Boundary with A001 and A005

| Agent | Owns | A003 relation |
|---|---|---|
| A001 | Address / transaction level (whales, wallet flows) | A003 does protocol/pool aggregates; correlation happens in the orchestrator, never by import |
| A005 | Binance spot prices | A003 may take token price as a bus input only |
| A002 | News / sentiment | Consumed via the bus; no duplicate connector |

Source-ownership conflict (DeFiLlama S075, DexScreener S102, GeckoTerminal S103, Jupiter S104 are assigned to A001 in `sources/README.md`) is **open — see BUILD_LOG**. Default: A003 owns protocol/pool-level use; A003 gets its own thin `http.get` client and does not import A001 code.

## Pipeline

```
sensors -> ingestion -> validation -> normalization -> store -> skills -> intelligence -> decision
```

Layout: `config/`, `docs/`, pipeline packages, `evaluation/`, `tests/`. Raw responses go to `memory/raw/` with provenance (git-ignored). See [data contract](docs/data-contract.md).

## Fleet fit

Correlation rules from AGENTS.md §4 apply: fusion takes the *weakest* input's confidence, conflicts are recorded not resolved, provenance stays split, a correlation is a hypothesis until each half clears its own maturity gate.
Examples: A001 whale outflow + A003 pool drain; A002 exploit rumor + A003 TVL fall.

## Remaining

1. `validated` needs >= 30 human-labelled shadow outcomes (`cli shadow`); at 15 protocols that is very slow.
2. More independent hack labels; multi-venue depeg history for STABLE-05.
3. MIGRATE-03 / UTIL-04 need a paid or new source.

## Open questions for the operator

See BUILD_LOG 2026-11-07. Defaults assumed: first detector FLOW-01; chains Ethereum + Base + Arbitrum (+ Solana via DeFiLlama); aggregates-only storage plus raw payload; trust 1.

<sub>Evidence over confidence. A wrong confident answer is worse than none.</sub>
