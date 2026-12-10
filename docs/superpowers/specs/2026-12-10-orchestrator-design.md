# Orchestrator - design (2026-12-10)

Operator: "build the orchestrator first, properly tested; every agent connected and talking to each other."

## What exists / what is missing
Exists: the durable event bus (facts agents publish), the request bus with sentinel gate, budget and trace
(adapters for A001, A002, A003, A015), the brain, relays for every built agent.
Missing: anything that **combines** what the agents say; adapters for A005, T01 and T03.

## What gets built
1. **Fusion** (`orchestrator/core/fusion.py`, pure, no I/O): `fuse(asset, events, flags, health, now)` returns one
   assessment per asset: what each agent says (with its own provenance, maturity and age), the market regime,
   vetoes, conflicts, gaps, and the decision `new_entries: allow | hold` with reasons.
2. **Conductor** (`orchestrator/core/conductor.py`): any agent asks any other **through the orchestrator**
   (`ask(sender, to, intent)`), under the existing gate, budget and trace; `roll_call()` asks everyone.
3. **Adapters** for A005, T01, T03 (read-only), so all seven built agents answer.
4. **Runner** (`bootstrap/orchestrate.py`): one cycle = read the bus, flags and health; fuse BTC and ETH; roll call;
   write `data/orchestrator/assessment.json` (atomic); publish `system.fusion.assessment` when a decision or regime
   changes; the supervisor runs it after every bus cycle.
5. Consumer: T01 (separate step) reads the file.

Not now (operator): T02, T04, A006, A007.

## Rules (from AGENTS.md section 4)
- Confidence is never averaged. Unmeasured stays "unmeasured" (None); the assessment's is the weakest input's.
- Conflicts are recorded with both sides, never resolved silently.
- Each statement keeps its own event id and source.
- A stale or silent source is a **gap**, listed by name. Absence is not evidence.
- The orchestrator can only **restrict**: `hold` blocks new entries; it never opens, closes or sizes a trade.
- Unknown is not allow: no fresh regime means `hold`.

## Decision for an asset (deterministic, no model)
| Input | Role |
|---|---|
| Active pause flag on `market:binance:<ASSET>/USDT` (set from A015 restrictions or serious A002 news) | veto -> hold |
| T03 `t03.trend.regime` rule SMA50, newer than 3 days | regime `up` / `down`; older or absent -> `unknown` -> hold |
| T03 rule MOM28 | second opinion; disagreement with SMA50 is a recorded conflict |
| regime `down` | hold (the rule that passed research/trend says cash) |
| A005 market events (24 h), A002 stories (24 h), A003 deviations (48 h), A001 exchange flows (6 h, Ethereum only) | context, shown, never change the decision (detectors unvalidated) |

## Failure behaviour
The runner crashing or stopping leaves an old file; consumers treat a file older than 30 minutes as `hold`.
One agent failing to answer a roll call is recorded and does not fail the cycle.

## Approaches considered
- Agents calling each other directly: rejected (fleet rule; N x N wiring; no trace).
- An LLM that reads everything and decides: rejected now (cost, not reproducible, nothing to test it against).
- **Chosen:** deterministic fusion over published facts, with a veto layer (the "risk team approves or rejects"
  idea of multi-agent trading designs) and request/response for questions.
