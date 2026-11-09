# A003 DeFi Flow design vs 026 fleet conventions

Caveat: the draft design (manifest, section 9 "money ka sach") was NOT in my input. The only A003 file in the repo is a 17-line README (agents/A003_DeFi_Flow_Intelligence/README.md:1-17): no manifest, no section 9. Items marked [DRAFT-CHECK] must be verified against the draft. Everything else is cited from the repo. No web research (repo-only audit). I did not run the sentinel or tests.

## Q1. Manifest conformance

### Takeaway
Use A001/A007 manifests as templates. Likely mismatches: tool names, `defi` namespace, `maturity` vocabulary, trust level, ceiling. Most are declarative (not enforced); the enforced ones are trust level and required keys.

### Cited findings
- Manifest template: AGENTS.md:40-90 (id, status scaffold|partial|substantial|complete, model, memory, tools, trust, invariants, evidence, charter). Sentinel requires id, name, status, trust, invariants, evidence, charter and trust.level: security/sentinel/checks/manifest.py:6,17-18.
- Tools: AGENTS.md example uses rpc.call, brain.query, brain.write, store.read. A001 declares rpc.call (agents/A001_Blockchain_Intelligence/agent.yaml:27-28, commented "target typed-registry tools; wiring = SP-4"); A002 http.get (A002_News_Intelligence/agent.yaml:27); A007 mcp.call (A007/agent.yaml:21-25); A015 http.get. The typed registry dirs tools/builtin, tools/custom, tools/registry are EMPTY (ls). rpc.call/store.read appear only in tests (security/sentinel/tests/test_gate.py:6, orchestrator/event_bus/tests/test_bus.py:9). So names are not validated today; for A003 prefer `http.get` (DeFiLlama/DEX REST), add `rpc.call` only if reading chain directly, plus brain.query, brain.write, store.read.
- Brain namespace: free-form. brain/access.py only enforces that an agent touches namespaces its manifest declares (access.py:3-4, 39-47). No central allowlist found. `defi` is fine; convention is one namespace per agent (A001 `chain` agent.yaml:24-25; A007 `public_record` :18-19; A015 `markets`). `projects.*` matches namespaces with prefix `projects/` (access.py:17-21). Namespace drift (`market` vs `markets`) is a known bug class (security/sentinel/checks/contracts.py:5): use exactly `defi` everywhere.
- Maturity values: every built agent uses `implemented` (A001 agent.yaml:51-54; A007 :40,43; A015 evidence block). contracts.py:65 validates `min_maturity` against `_MATURITIES` (set not read). AGENTS.md:10,62 name `implemented` and `VALIDATED`. A draft value like `planned` is outside fleet vocabulary. [DRAFT-CHECK]
- Ceiling: A001 0.60 on all four detectors (:51-54); A007 0.60 and 0.65 (:41,44). A ceiling above 0.60 with no measured error rate conflicts with the maturity-gate law (AGENTS.md:11). [DRAFT-CHECK]
- Trust level: A001/A002 = 2; A007/A015/A005 = 1 (registry.yaml:59,96). Sentinel caps level >= 2 without detectors and tests to 1 (security/sentinel/checks/trust.py:13-28; security/policies/sentinel.yaml:18-19). AGENTS.md says no detectors and no tests means cannot leave level 1. Declare `trust.level: 1` initially.
- Invariants: `execution_enabled: false`, `reports_deviation_only: true` (A007, A015 manifests). Execution scan bans primitives such as sendTransaction, sign_transaction, private_key, create_order in non-test **/*.py (security/policies/sentinel.yaml:2-7). A DeFi agent that decodes txs or builds calldata can trip these; keep those literal tokens out of live code.
- Model tier: A015 uses `tier: none` (deterministic detectors); A007 uses reasoning-heavy. A003 flow statistics are deterministic, so `tier: none` is the honest choice.
- Deviation scanner flags advice phrases (bullish, bearish, "price target", "should buy") in decision, reporting, interfaces, intelligence/narrative (sentinel.yaml:20-29).

### Inferences
- Draft is fine if A001-shaped; expected edits: trust 1, maturity `implemented`, ceiling <= 0.60, tools `http.get`, tier `none`.

### Gaps
- Draft manifest not seen; `_MATURITIES` contents not read.

## Q2. Registration checklist (ordered, real paths)

### Takeaway
About 12 touches. Biggest trap: the AGENTS.md fleet-table row must be edited so the parser sees it, and status must agree in three places.

### Cited findings
1. `agents/A003_DeFi_Flow_Intelligence/agent.yaml` (BUILD-NEW), modelled on agents/A007_Public_Record_Intelligence/agent.yaml and A015's.
2. Pipeline packages mirroring A007 (ingestion/, normalization/, store/db.py, intelligence/, cli/, tests/ per ls) or A015 (config/, core/, detectors/, cli.py, memory/, reports/).
3. `agents/A003_.../config/detectors.yaml` + `protocols.yaml` (A015 pattern: gating from config, core/config_loader.py, config/detectors.yaml, config/exchanges.yaml).
4. `config/sources/a003.yaml`. Only a001.yaml exists (config/sources/a001.yaml:1-40): source IDs from sources/README.md, key NAMES only, keys in .env. Conflict: DeFiLlama S075, DexScreener S102, GeckoTerminal S103, Jupiter S104 are assigned to A001 (sources/README.md:164,191-193; a001.yaml tier_1 line). Reassign or co-own and update both.
5. `config/agents/registry.yaml`: add `A003:` block with the A015 field set (registry.yaml:90-100: dir, manifest, name, domain, status, trust, enabled, kernel_wired, runtime_verified, execution_agent, origin); fix comment at :129-131 and `updated:` at :14.
6. `AGENTS.md` row at line 103 (`*(reserved)* DeFi Flow | planned`). fleet.py skips rows whose name contains "reserved" (security/sentinel/fleet.py:26-27) and only matches ids `[AT]\d+` (fleet.py:11). Remove "(reserved)", set status equal to registry and manifest, else status drift (security/sentinel/checks/registry.py:18-22). Also roadmap line 366 and narrative near line 156.
7. `bootstrap/adapters/a003.py` modelled on bootstrap/adapters/a015.py:1-80 (build_handler, register(bus, brain, manifest), brain writes only to `defi`); register in bootstrap/wire.py next to lines 17 and 62.
8. Later: `config/events/a003.<name>.v1.yaml` (format config/events/a015.listing.new.v1.yaml:1-6), `bootstrap/relays/a003.py` (pattern relays/a015.py), `produces:` in manifest.
9. Tests (AGENTS.md section 10): behavior (golden inputs -> output shape), regression (each named for the defect it guards, as A007 tests/test_hardening.py docstring), architecture (downward-only imports, no cycles, no ungated trade path). A007 has 2 test files/10 tests; A015 has 6 files and 37 tests (registry.yaml:99). Add an adapter test under bootstrap/tests.
10. Agent `BUILD_LOG.md` (A007, A015 both have one); root BUILD_LOG.md append; PROJECT_STATE.md overwrite (AGENTS.md section 9).
11. Docs: docs/manual/06-agents.md line 25 and line 60 list A003 as reserved; also 05-data-sources.md, 02-structure.md.
12. Verify: `python -m security.sentinel` (security/sentinel/__main__.py) expects PASS on manifest, trust, execution, secrets, deviation, registry checks (checks/*.py).

### Inferences
- Register as `partial` at trust 1 like A007 (registry.yaml:58-59), not `substantial`.

### Gaps
- Sentinel and tests not run.

## Q3. Boundary with A001 / A005; reuse without import violations

### Takeaway
A001 already holds DeFiLlama and RPC code. Split by granularity (A001 address/tx level, A003 protocol/pool aggregates) and reuse via shared source config or the bus, not by importing A001 code.

### Cited findings
- A001 domain "On-chain: whales, flows, anomaly" (AGENTS.md:101); A003 README says A001 covers whales/flows, A003 the protocol liquidity view (README.md:14-17).
- A001 already has DeFi code: agents/A001_.../config/providers/defillama.py, blockchain/rpc/providers/catalog.py, blockchain/rpc/clients/cache.py (grep hits for defi/tvl). TVL overlap is real.
- A005 is the Binance spot feed (AGENTS.md:105), not DeFi; overlap is only token price.
- AGENTS.md section 5: agents never call each other; everything goes via the orchestrator bus. So no `import agents.A001...` from A003. Options: (a) extract a shared RPC/http client into platform layer (REFACTOR of working A001 code, needs operator OK per AGENTS.md section 9 escalation); (b) thin own http client over sources/ IDs (recommended); (c) bus task.assign to A001.
- Pipeline direction inside A003 follows AGENTS.md:26-28.

### Inferences
- Correlate A001+A003 through the orchestrator and entity ledger keyed by protocol/token address, with split provenance (AGENTS.md section 4).

### Gaps
- Did not map all A001 DeFi files; exact overlap size unknown.

## Q4. Design gaps against the laws

### Cited findings
- Coverage/absence: law AGENTS.md:17; manifests carry `coverage_required_for_absence: true`. A015 shows the pattern ("pair-change needs snapshots; no snapshot -> no claim"). A003 needs per-protocol/chain last-observed timestamps, two-snapshot requirement for TVL deltas, "no outflow" only if window fully observed; stale source => "cannot be determined" and a `system.source.stale` event (config/events/system.source.stale.v1.yaml).
- Provenance: AGENTS.md:18; A007 charter cites (server, tool, call_id). A003 records source ID (S075...), endpoint, fetched_at, response hash, chain, block height when on-chain, and keeps the raw payload.
- Budgets: bus messages carry budget calls/usd; exhausted agents degrade, not go dark (AGENTS.md section 5). Draft needs per-poll call cap, per-source rate limit (config), and a coarser degraded mode.
- Failure handling: A015 has poll status and hardening tests (core/poll_status.py; tests/test_poll_status.py, test_poller_hardening.py). Need per-source isolation, stale flags, no partial snapshot stored as complete.
- Storage/retention: A007 uses SQLite (store/db.py); bootstrap/prune.py exists for the bus store. Define raw vs aggregate retention; keep runtime snapshots out of git (A015's 38 MB snapshot was excluded, AGENTS.md section 3).
- Entity ledger: `entities` namespace is readable by all (AGENTS.md section 7). Register protocols, pools, tokens with addresses so A001/A002 can cite them; manifest reads/writes should include `entities` only if write is intended (A007/A015 read it but write only own namespace).
- Correlation: AGENTS.md section 4 rules (weakest-input confidence, conflicts recorded, provenance split, hypothesis until each half validated). A003 emits facts; the orchestrator fuses.
- Section 9 "money ka sach" [DRAFT-CHECK]: the fleet rule is deviation-only, never advice (A007/A015 invariants; sentinel advice patterns sentinel.yaml:25-29). Reword as "observed liquidity deviation from baseline, with sources and coverage"; no "smart money", "truth", or "signal" claims.

## Q5. Open questions for the operator (with recommended defaults)
1. Who owns S075/S102/S103/S104? Default: A003 owns protocol-level (S075 DeFiLlama), A001 keeps address-level; update sources/README.md and both source configs.
2. Reuse A001 code? Default: no import; thin own http client; consider platform extraction later.
3. v1 chains? Default: Ethereum + one L2 + Solana via keyless DeFiLlama only.
4. Trust level? Default 1 until detectors and tests exist.
5. v1 detectors? Default: TVL deviation z-score, pool concentration, LP net flow; all `implemented`, ceiling 0.60.
6. Namespace? Default `defi`.
7. Team class (ADR-0006, AGENTS.md section 3a)? Default: Intelligence Team, stays A003.
8. Bus events now or later? Default later, after detectors.
9. Mock-first or live in v1? Default: offline fixtures + doctor/demo (A015 style), live poll after.
