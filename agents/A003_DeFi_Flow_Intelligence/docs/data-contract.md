# A003 Data Contract

## Provenance (every record, every finding)

`source_id` · `endpoint` · `fetched_at` (UTC) · `response_hash` (sha256 of raw body) · `chain` · `block` (where applicable) · `source_family` (all DeFiLlama endpoints = one family, not independent) · raw payload kept in `memory/raw/`.

## Coverage

- Per source and per protocol/chain: `last_observed_at`. A delta needs >= 2 snapshots. A partial snapshot is never stored or treated as complete.
- Stale source or missing snapshot -> "cannot be determined" and a `system.source.stale` event. No "no outflow found" without proof the window was observed.
- Independence: "2 sources per metric" counts only independent source families. Price for valuation is an independent median (e.g. DeFiLlama coins + Chainlink/Pyth), never the watched pool's own price; disagreement is flagged.

## Storage

- Raw responses: `memory/raw/<source_id>/<date>/...` with provenance; short retention (config), **git-ignored** (A015's 38 MB snapshot was excluded for this reason).
- Aggregates (per protocol/pool/chain/day-hour): SQLite, long retention. Aggregates-only for derived data; raw kept only to satisfy provenance.
- Entity ledger: protocols, pools, tokens registered in `entities` so other agents can cite them (write only with explicit intent).

## Budget and failure handling

Per-poll call cap and per-source rate limit from config; per-source isolation (one failing source never fails the poll); degraded mode = fewer protocols per poll, coarser output, never silent. Backoff + throttle for keyless sources.

## Sensor safety (enforced in `sensors/http.py`, tested in `tests/test_security.py`)

https only; host allowlist (api.llama.fi, stablecoins.llama.fi, yields.llama.fi, api.dexscreener.com, api.binance.com, raw.githubusercontent.com) and redirects may not leave it; slug / pool id / token address validated by regex before they reach a URL; 64 MB response cap; 60 s timeout; 1 req/s per host; max 3 tries with Retry-After-aware backoff; no credentials, cookies or user data are ever sent; raw bodies are named by hash and pruned (newest 5 per source).

## Secrets

Key names only in `agent.yaml` / `config/sources/a003.yaml`; values in `.env`. Code must avoid sentinel-banned tokens (`sendTransaction`, `sign_transaction`, `private_key`, `create_order`) in live code.

## Bus (later, after detectors exist)

Built 2026-11-09: `bootstrap/relays/a003.py` (never the agent) publishes only `deviation` findings as `a003.flow.deviation`, `a003.pool.drain`, `a003.stable.peg_deviation` (schemas in `config/events/`, declared in `agent.yaml produces`); confidence None, maturity copied, idempotent per detector+subject+day. Stale sources go to bus health `A003:store` (`system.source.stale` is platform-only). Scheduled hourly by `live/supervisor.py` (job `a003`).
