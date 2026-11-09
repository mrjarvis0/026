# A003 DeFi Flow Intelligence: Phase 1/2 data source feasibility (as of 2026-11-07)

Context read: `F:\026\agents\A003_DeFi_Flow_Intelligence\README.md` is an empty scaffold (no source list, no manifest). The "planned sources" were taken from the task brief, not from a repo document. AGENTS.md sections 0-2 and 10 were not re-read here; the constraints applied are the ones in the brief (read-only, deviation-only, free-first, provenance).

## 1. Per-source limits, auth, endpoints, licensing

### Takeaway
All listed sources are usable free, but every one now has a key, quota, or fidelity caveat. Official numbers were only partly retrievable. DeFiLlama free limits and ToS, GeckoTerminal history depth and attribution, and DexScreener per-endpoint limits are unverified.

### Cited Findings
**DeFiLlama**
- Docs split endpoints into free and Pro lists; the free list is published at llms-free.txt. Topics: TVL, stablecoins, yields, DEX volumes, fees, bridges, hacks. — [API docs](https://api-docs.defillama.com/)
- Free base URL is `https://api.llama.fi`, no authentication. Free paths seen: `/protocols`, `/protocol/{p}`, `/v2/historicalChainTvl[/{chain}]`, `/v2/chains`, `/stablecoins`, `/stablecoincharts/{all|chain}`, `/stablecoin/{asset}`, `/stablecoinprices`, `/pools`, `/chart/{pool}`, `/overview/dexs[/{chain}]`, `/summary/dexs/{p}`, `/overview/fees[/{chain}]`, `/summary/fees/{p}`, `/overview/open-interest`, `/overview/options`. — [llms-free.txt](https://api-docs.defillama.com/llms-free.txt)
- That free list did not show `/bridges` or `/hacks` paths in the fetch output. The landing page says bridges and hacks are covered, so their free vs Pro status is unconfirmed (see Gaps). — [API docs](https://api-docs.defillama.com/)
- Pro tier is listed at about $40.83/month (probably annual billing) with 1,000 req/min and 1M calls/month; a separate $250/month plan is also listed. Third-party pages say $300/month and a key-in-path pattern `pro-api.llama.fi/{KEY}/...`; these conflict with the official page. — [DeFiLlama pro-api](https://defillama.com/pro-api); secondary: [api-evangelist](https://github.com/api-evangelist/defillama)
- A third-party skill page gives the free limit as about 500 req / 5 min; not confirmed officially. — [claudeskills.info](https://claudeskills.info/zh/skills/agiprolabs/claude-trading-skills/defillama-api/)

**GeckoTerminal / CoinGecko on-chain**
- Public GeckoTerminal API: 30 calls/min per the official FAQ; a paid CoinGecko plan raises it. — [GeckoTerminal API guide FAQ](https://apiguide.geckoterminal.com/faq)
- The GeckoTerminal DEX API page states paid plans raise limits "from 10 calls/min to 250 calls/min" (a different free figure from the FAQ's 30; conflict). The same data is exposed via CoinGecko `/onchain` endpoints. — [GeckoTerminal dex-api](https://www.geckoterminal.com/dex-api)
- OHLCV is built from on-chain trades. A "6 months max history" claim appears only in a third-party skill file. — [FAQ](https://apiguide.geckoterminal.com/faq); [claudskills.com](https://claudskills.com/skills/geckoterminal-api/SKILL.md)

**CoinGecko**
- Demo (free) plan reported as 10,000 credits/month, 100 req/min, attribution required instead of a commercial license. The only source is a competitor's article dated 2026-09-21. — [CoinMarketCap Academy](https://coinmarketcap.com/academy/it/article/understanding-crypto-api-subscription-models-for-traders-in-2026). The official docs URL returned 404.

**DexScreener**
- Base `https://api.dexscreener.com`. Endpoints: `/latest/dex/pairs/{chainId}/{pairId}`, `/latest/dex/search`, `/token-pairs/v1/{chainId}/{token}`, `/tokens/v1/{chainId}/{addrs}`, plus profiles/boosts/metas. No auth described. Profiles/boosts/ads/metas are listed at 60 req/min; limits for pair/token endpoints were not shown. — [DexScreener reference](https://docs.dexscreener.com/api/reference)
- Docs describe only current snapshots, with no historical endpoint.

**Public RPC logs**
- Alchemy Free tier rejects large `eth_getLogs` ranges; PAYG allows 10,000 blocks, or more if the result is 10,000 logs or fewer, with a 150 MB cap. — [Alchemy support](https://support.alchemy.com/articles/1883074130-why-do-i-see-a-free-tier-error-when-calling-eth-getlogs-with-a-large-block-range)
- QuickNode XLayer free plan: 5-block range; 10,000 on paid plans. Chain-specific. — [QuickNode docs](https://www.quicknode.com/es/docs/xlayer/eth_getLogs)
- Truly public endpoints (PublicNode, dRPC, etc.): no limits found; unverified.

**The Graph**
- Hosted service is shut down (June 12, 2024); everything runs on the decentralized network. — [Graph blog](https://thegraph.com/blog/sunsetting-hosted-service/)
- API keys are required to query subgraphs; they enforce rate limits and track usage. — [Subgraph Studio docs](https://thegraph.com/docs/en/subgraphs/providers/subgraph-studio/managing-api-keys/)
- Free tier reported as 100,000 queries/month, then about $2 per 100k, via `gateway.thegraph.com/api/{KEY}/subgraphs/id/{ID}`. The source is a search summary, not the official pricing page; verify in Studio. — [costbench](https://costbench.com/software/blockchain-data-api/the-graph/)

**Blockscout**
- Current docs: free plan $0, 100K credits/day, 5 RPS; exhausted credits are rejected until daily reset. A single key covers 100+ chains. Keys are required for the PRO API on all tiers; per-instance routes list keys as optional on the free tier. An older spec says keyless is 5 RPS shared. — [Blockscout rate limits](https://docs.blockscout.com/rate-limits); [requests-and-limits](https://docs.blockscout.com/devs/apis/requests-and-limits.md)

**Etherscan V2**
- Free tier 3 calls/sec and 100,000 calls/day on "selected chains" only; PRO endpoints excluded. From 2026-11-03 requests are hard-blocked at the daily limit unless overage is on, and free has no overage. — [Etherscan rate limits](https://docs.etherscan.io/resources/rate-limits)
- Other sources claim 5 req/s (older figure) and conflict on whether Base/Optimism/BSC remain free; Blockscout's marketing says Etherscan cut free access for Base and Optimism. — [Blockscout migration guide](https://docs.blockscout.com/devs/migrate-from-etherscan.md); [Nethereum](https://docs.nethereum.com/docs/data-services/guide-etherscan-api)

### Inferences
- Plan for 3 req/s (not 5) on Etherscan, 30 req/min on GeckoTerminal, 5 RPS / 100K credits per day on Blockscout, 100k queries/month on The Graph. Every source except DeFiLlama and DexScreener needs a key, so the manifest needs a secrets declaration (sentinel boundary).
- Blockscout is a better multi-chain explorer fallback than Etherscan given the Etherscan chain-coverage uncertainty and the new hard cutoff.
- DeFiLlama free is the only source with long history, but it carries no ToS statement I could retrieve. Treat redistribution and attribution as unresolved.

### Gaps
- DeFiLlama free rate limit and ToS/attribution: not stated on fetched pages.
- Whether `/bridges` and `/hacks` endpoints are free or Pro.
- GeckoTerminal true free limit (30 vs 10/min conflict), history depth, attribution/ToS.
- CoinGecko official Demo limits (official page 404).
- Etherscan free chain list, per-endpoint availability.
- Graph official current free allowance.

## 2. Data-quality traps

### Takeaway
TVL is a derived, adapter-defined, price-dependent number; using it raw as a "flow" would conflate price moves with capital movement. Flow needs token-quantity series, which free sources only partly provide.

### Cited Findings
- DeFiLlama excludes borrowed coins from Aave-style TVL and says liquid-staking tokens used as collateral are counted once; the founder rebutted looping-inflation claims in April 2026. — [crypto.news](https://crypto.news/defillama-founder-rejects-claims-aave-tvl-is-inflated-by-looping-trades/); [DeFiLlama methodology](https://docs.llama.fi)
- Secondary sources and academic work argue double counting is not fully eliminable; one paper estimates up to about $139.9B of double counting under its own "total value redeemable" definition (not specific to DeFiLlama's method). — [Luo et al., arXiv 2404.11745](https://arxiv.org/pdf/2404.11745v5); [Eco](https://eco.com/support/en/articles/14800367-defillama-free-tvl-and-defi-analytics)
- DEX OHLCV on GeckoTerminal derives from on-chain trades, so thin or fake pools can print arbitrary prices. — [FAQ](https://apiguide.geckoterminal.com/faq)

### Inferences
- Price vs flow decomposition: possible only where per-token balances are available. DeFiLlama `/protocol/{p}` returns per-token breakdowns (`tokensInUsd` / `tokens`); I did not verify the field names in this pass. Compute flow as delta(quantity) x constant price, and price effect as quantity x delta(price). Where only USD TVL exists, label the series "USD-denominated, not flow".
- Protocol TVL is a sum of adapters and can step-change on adapter edits or token relistings (this is my domain knowledge; not sourced). Detectors should flag adapter-change jumps as data-revision, not flow.
- Staleness: DeFiLlama updates roughly hourly (unverified); DexScreener is snapshot-only. Every record needs fetched_at plus source timestamp, and absence claims need coverage proof per the fleet's "coverage before absence" law.
- Wash and fake liquidity: filter pools by minimum liquidity and age, and cross-check pool TVL against DeFiLlama before reporting. Chain coverage differs per source (DeFiLlama and Blockscout wide; Etherscan uncertain).

### Gaps
- No primary source on DeFiLlama update cadence or adapter-revision policy.
- No measured wash-liquidity rates for DexScreener/GeckoTerminal pools.

## 3. Missing sources that would materially help

### Takeaway
The plan lacks stablecoin-depeg, bridge-flow, and lending-rate feeds. Most are available inside DeFiLlama already; the rest are unverified candidates.

### Cited Findings
- DeFiLlama free list already includes `/stablecoinprices`, `/stablecoincharts/*`, `/stablecoinchains`, and `/overview/open-interest`. — [llms-free.txt](https://api-docs.defillama.com/llms-free.txt)
- DeFiLlama exposes `/prices/*` and `/block/{chain}/{ts}` for historical price and block alignment. — [llms-free.txt](https://api-docs.defillama.com/llms-free.txt)

### Inferences
- Add as Phase 1 at no extra cost: DeFiLlama stablecoin prices (depeg deviation) and stablecoin circulation per chain (mint/burn flow).
- Candidate adds (not researched or verified here): bridge flow via DeFiLlama bridges endpoints (if free) or L2BEAT; lending utilisation from protocol subgraphs or on-chain reads (Aave/Compound); issuer transparency pages for stablecoin reserves; Dune public queries (key and credit limits unverified).
- Hacks list (DeFiLlama) is a useful exclusion/annotation feed for known-exploit windows.

### Gaps
- No pricing or limits verified for L2BEAT, Dune, or lending protocol APIs.

## 4. Recommended minimal Phase 1 set and fallback order

### Takeaway
Start with DeFiLlama free only, add one explorer or RPC path for verification, and keep DEX-pool sources and subgraphs for Phase 2.

### Inferences
- Phase 1 (keyless, deterministic): DeFiLlama free (TVL per protocol and chain with token breakdown, stablecoins plus stablecoin prices, DEX volume, fees). Deviation detectors run on these. Maturity stays `implemented` (muted) until backtested, per AGENTS.md section 10.
- Phase 1b (corroboration): one on-chain verification path; Blockscout free key preferred, then Etherscan V2 (3 req/s, 100k/day) as fallback; raw `eth_getLogs` on a keyed RPC with small block windows (chunk at or below 10k blocks, expect 5-block limits on some free plans).
- Phase 2: GeckoTerminal (30/min, cache aggressively) with DexScreener as the keyless snapshot fallback for pool liquidity; The Graph only for protocols with no DeFiLlama detail, within the 100k/month free allowance, with a query-counting budget.
- Fallback order by data type: protocol TVL: DeFiLlama -> The Graph subgraph -> direct RPC reads. Pool liquidity/price: GeckoTerminal -> DexScreener -> RPC Mint/Burn/Swap logs. Explorer calls: Blockscout -> Etherscan V2. Price: DeFiLlama prices -> CoinGecko Demo.
- CoinGecko is the weakest fit: low credit budget (10k/month reported) and attribution requirement; use only for price cross-checks.
- Operator escalation (secrets boundary per AGENTS.md section 9): Blockscout, Etherscan, Graph, GeckoTerminal/CoinGecko keys need operator provisioning. Also confirm DeFiLlama ToS/attribution before any republication.

### Gaps
- Not verified in this pass: DeFiLlama free rate limit in practice (suggest an empirical probe and a client-side throttle with backoff), AGENTS.md sections 0-2/10 re-read.
