# A003 Sources

The operator's 145-source registry ([source-registry-D001-D145.md](source-registry-D001-D145.md)) is a **roadmap, not a build list**. Everything is `⬜ unverified` (rate limits, free tiers, ToS change). Verify each row (⬜ -> 🔜 -> ✅ when one raw cited record lands) before building its connector. Global IDs: `D###` are A003-local; merge into `sources/README.md` as `S135+` (current max is S134) once ownership is settled.

## 1. Phased plan (supersedes the tiers in the registry)

K = key needed (declare name in manifest) · V = verify before use

| Phase | Sources | Flag | Feeds |
|---|---|---|---|
| 1 | D001 TVL, D003 Stablecoins (+prices), D004 DEX volume, D005 Fees, D008 Coins/prices | keyless; throttle + backoff; probe free limit (V) | FLOW-01, STABLE-05 |
| 1 | D022 DexScreener | keyless; **snapshot only, no history** | DRAIN-02 |
| 1 | D007 Hacks | keyless, free (2026-11-08, 2026-12-25); lists a hack 1 to 3 days late | labels, INCIDENT-06 |
| 1 | D146 SlowMist Hacked (hacked.slowmist.io) | keyless page, no API, no robots.txt, no terms found (2026-12-25); one page per half hour | INCIDENT-06 |
| 1 | D147 Binance coin names (www.binance.com, undocumented list) and symbols | keyless; once a week | naming the coin behind a hack |
| 1 | D083 PublicNode | keyless; limits unverified (V) | chain verification, small block windows |
| 1b | D091 Blockscout | K `BLOCKSCOUT_API_KEY` (free: 5 RPS, 100K credits/day) | corroboration; preferred explorer |
| 2 | D006 Bridges, D002 Yields | V (free?) | MIGRATE-03 |
| 2 | D023 GeckoTerminal | limit conflict 30 vs 10/min (V); assume 10, cache | pool history |
| 2 | D092 Etherscan V2 | K `ETHERSCAN_API_KEY`; hard block at daily cap from 2026-11-03; Base/Optimism free status unverified | Blockscout fallback |
| 2 | D096 The Graph + D027/D042 subgraphs | K `THEGRAPH_API_KEY`; ~100k queries/month unverified; per-query budget | detail DeFiLlama lacks |
| 2 | D013 L2Beat, D014 Growthepie, D064 Circle, D065 Tether | V | MIGRATE/STABLE cross-check |
| 2 | D103 CoinGecko, D106 Chainlink, D107 Pyth | D103 K optional; official limits unverified | price cross-check, independent median |
| 3 | rest of P2/P3: protocols, bridges, perps, security D111-D120, governance D121-D125 | per-row checklist | on demand |
| bus only | D126-D135 news/sentiment (A002), D109 Binance (A005) | none | no new connector |
| deferred | D020 Nansen, D021 Allium, D135 X/Twitter (PAID); D084 Alchemy (free tier rejects large `eth_getLogs` ranges) | K, paid | not now |

## 2. Corrections to the operator draft (+ live probe 2026-11-08)

**Probed live, keyless:** D001 `/protocol/{slug}` OK (per-token `tokens` + `tokensInUsd`, daily; aave-v3 = 31 MB, 24 s), `/protocols` OK, D003 stablecoins OK, D007 `/hacks` **free** (1,341 incidents), D002 yields `/pools` + `/chart/{pool}` **free** (daily pool TVL history — this replaces DexScreener as DRAIN-02's history source), D022 DexScreener OK but snapshot-only and returns spoofed stablecoin symbols (fake "USDC" at $0.0005 with $4M liquidity) so pegs use canonical contracts only. **D006 bridges: `bridges.llama.fi` returned 402 Payment Required (paid) and `api.llama.fi/bridges` 404 — MIGRATE-03 stays blocked.** No rate-limit headers were returned; throttle is 1 req/s per host. 286 of 1,702 aave-v3 rows have negative balances (flagged, not dropped).

- "Starter 3 sources are all free and keyless" is **not accurate**: D027/D096 (Graph), D092 (Etherscan), D091 (Blockscout, best with key), D084 (Alchemy), D103 (CoinGecko) need keys/quota; DeFiLlama `/bridges` and `/hacks` did not appear in the free path list.
- DeFiLlama endpoints D001-D008 are **one source family**, not independent cross-checks.
- CoinGecko Demo figures (10k credits/month, 100 req/min) come from a competitor article; the official page returned 404 — use only as a price cross-check.
- The Graph hosted service is dead (June 2024); a key is required.

## 3. Detector -> sources

| Detector | Primary | Cross-check (independent family) |
|---|---|---|
| FLOW-01 | D001 + D008 | D027/D042 subgraph, D103/D106/D107 |
| DRAIN-02 | D022, D023 | D027, D083/D091 logs |
| STABLE-05 | D003 | D064, D065, D060, venue prices D022/D023 |
| MIGRATE-03 (v2) | D001, D003, D006 | D013, D014 |
| UTIL-04 (v2) | D042, D043, D044 | D083 RPC |

## 4. Open verification probes (do before connectors)

1. DeFiLlama free rate limit, ToS/attribution, `/bridges` and `/hacks` free status, per-token field names in `/protocol/{p}`.
2. GeckoTerminal real free limit.
3. The Graph current free allowance (Studio).
4. Etherscan free chain list (Base/Optimism).
5. PublicNode / Blockscout limits on `eth_getLogs`.

## 5. Ownership (decided as a reversible default, 2026-11-09)

S075 (DeFiLlama), S102 (DexScreener), S103 (GeckoTerminal), S104 (Jupiter) stay registered to A001 in `sources/README.md` / `config/sources/a001.yaml` (not edited). A003 consumes the same public endpoints through **its own thin, hardened clients** (`sensors/`) at protocol/pool/stablecoin level; A001 uses them at address level. No shared client, no shared state: a bug or ban in one cannot corrupt the other, and neither imports the other (downward-only imports, bus only). Cost: two throttles against one provider (A003 caps itself at 1 req/s per host and >= 15 min between polls). Operator may veto: the alternative is a shared `sources/` client, which couples the agents.

## 5a. Verified 2026-11-09 (live, from the issuer / provider pages)

| Item | Result |
|---|---|
| USDC addresses (ethereum, base, arbitrum, solana) | match Circle's developers.circle.com/stablecoins/usdc-contract-addresses |
| USDT ethereum | matches tether.to/en/supported-protocols |
| USDT arbitrum | NOT found on Tether's page -> **removed** from `config/protocols.yaml` (canonical filter only gets stricter) |
| USDT solana | matches tether.to/en/supported-protocols (re-checked 2026-12-16, also CoinGecko); restored in config |
| DAI ethereum | matches Sky's chainlog (chainlog.sky.money) |
| DeFiLlama free rate limit | **no official number published**; secondary sources conflict (none / ~500 per 5 min). Pro tier is 1,000/min. A003 stays at 1 req/s, >= 15 min between polls |
| DeFiLlama Terms of Use (defillama.com/terms, eff. 2025-06-24) | forbid republishing the data in any form without permission and scraping/exploiting it for **commercial** purposes without written consent; only the official public API may be used programmatically; access may be cut at any time. A003 is internal research, redistributes nothing, and uses only official endpoints. **If 026 is ever productised or findings are shown to third parties, get written consent or use the Pro API.** |

## 6. Per-source verify checklist

Docs URL + endpoint · auth + key name in `.env.example` · rate limit/cost (remove TBV) · ToS/robots · provenance fields fixed · status ⬜->🔜->✅.
