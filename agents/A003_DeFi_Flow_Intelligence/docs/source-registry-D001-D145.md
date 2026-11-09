# A003 Source Registry D001-D145 (operator draft, all UNVERIFIED) — full index; phases in sources.md override the tiers here

Operator wants these adopted as A003's sources. IDs D001-D145 are A003-local; global S0xx IDs (from S122) assigned when merged into `sources/`. Tiers: P1 first, P2 next, P3 later/context, PAID not now. Rule: one row = one source + one access method. Raw first (`data/raw/` with source_id + fetched_at). Keys only in `.env`. Verify each row (⬜->🔜->✅) before building a connector.

Cross-check rule: 2 independent sources per metric; disagreement is recorded, not resolved.
News/sentiment (D126-D135) belongs to A002/A004: take via bus, no duplicate connector.

## Rows (ID | Source | Access | Auth | Cost | Tier)

### 1 Aggregators D001-D021
D001 DeFiLlama TVL | REST | none | free | P1
D002 DeFiLlama Yields | REST | none | free | P1
D003 DeFiLlama Stablecoins | REST | none | free | P1
D004 DeFiLlama DEX Volumes | REST | none | free | P1
D005 DeFiLlama Fees&Revenue | REST | none | free | P1
D006 DeFiLlama Bridges | REST | none | free | P1
D007 DeFiLlama Hacks | REST | none | free | P1
D008 DeFiLlama Coins/Prices | REST | none | free | P1
D009 DeFiLlama Unlocks/Emissions | REST | TBV | TBV | P2
D010 DefiLlama-Adapters (GitHub) | Git | none | free | P2
D011 Token Terminal | REST | key | freemium | P3
D012 DappRadar | REST | key | freemium | P3
D013 L2Beat | Web/data | none | free | P2
D014 Growthepie | REST | none | free | P2
D015 Artemis | Web/API | TBV | freemium | P3
D016 Messari | REST | key | freemium | P3
D017 Dune | API | key | freemium | P3
D018 Flipside | API | key | freemium | P3
D019 Footprint Analytics | API | key | freemium | P3
D020 Nansen | API | key | paid | PAID
D021 Allium | API | key | paid | PAID

### 2 DEX/Pool D022-D041
D022 DexScreener | REST | none | free | P1
D023 GeckoTerminal | REST | none | free | P1
D024 DEXTools | API | key | TBV | P3
D025 Birdeye (Solana) | REST | key | freemium | P2
D026 Jupiter | REST | TBV | free | P2
D027 Uniswap subgraphs v2/v3/v4 | GraphQL | TBV | free-key | P1
D028 Curve API | REST | none | free | P2
D029 Balancer API/subgraph | GraphQL | none | free | P2
D030 PancakeSwap subgraph | GraphQL | TBV | free | P2
D031 SushiSwap | GraphQL/REST | TBV | free | P3
D032 Raydium | REST | none | free | P2
D033 Orca | REST | none | free | P3
D034 Aerodrome (Base) | Subgraph/RPC | TBV | free | P2
D035 Velodrome (OP) | Subgraph/RPC | TBV | free | P3
D036 Trader Joe LB | Subgraph | TBV | free | P3
D037 Camelot | Subgraph | TBV | free | P3
D038 Meteora | REST | none | free | P3
D039 1inch | REST | key | free-key | P3
D040 CoW Protocol | REST | none | free | P3
D041 0x API | REST | key | free-key | P3

### 3 Lending D042-D053
D042 Aave (subgraph/data API) | GraphQL | TBV | free | P1
D043 Compound III | Subgraph/RPC | TBV | free | P2
D044 Morpho | API/Subgraph | none | free | P2
D045 Spark | Subgraph/RPC | TBV | free | P2
D046 Euler | P3 · D047 Fluid | P3 · D048 Venus | P3
D049 Sky/Maker | RPC/Stats | none | free | P2
D050 Liquity | P3 · D051 Kamino | P3 · D052 MarginFi | P3 · D053 Gearbox | P3

### 4 Staking/Restaking/Yield D054-D063
D054 Lido P2 · D055 Rocket Pool P3 · D056 EigenLayer P2 · D057 Ether.fi P3 · D058 Jito P3 · D059 Marinade P3
D060 Ethena (USDe supply/backing) P2 · D061 Pendle P2
D062 Beaconcha.in (key, freemium) P3 · D063 Rated.network (key, freemium) P3

### 5 Stablecoin issuers D064-D066
D064 Circle transparency P2 · D065 Tether transparency P2 · D066 Paxos P3

### 6 Bridges D067-D074
D067 Wormholescan P2 · D068 LayerZero Scan P2 · D069 Across P3 · D070 Stargate P3 · D071 Axelarscan P3 · D072 Chainlink CCIP Explorer P3 · D073 Hop P3 · D074 Socket/Bungee (key) P3

### 7 Derivatives/Perp D075-D082
D075 Hyperliquid info API P2 · D076 dYdX indexer P2 · D077 GMX P3 · D078 Gains P3 · D079 Synthetix P3 · D080 Drift P3 · D081 Aevo P3 · D082 Deribit public P3

### 8 Raw on-chain/Indexers/RPC D083-D102
D083 PublicNode (free RPC, none) P1
D084 Alchemy (key, freemium) P1
D085 Infura P2 · D086 Ankr P2 · D087 QuickNode P3 · D088 dRPC P3
D089 LlamaNodes P2 · D090 Chainlist P2
D091 Blockscout (REST, none, free) P1
D092 Etherscan V2 (key, free-key) P1
D093 Covalent/GoldRush P3 · D094 Moralis P3 · D095 Bitquery P3
D096 The Graph (key, freemium) P1
D097 Goldsky P3 · D098 Subsquid P3 · D099 Envio P3 · D100 Helius (Solana) P2 · D101 Solscan P3 · D102 Tenderly P3

### 9 Prices/Oracles D103-D110
D103 CoinGecko (none/key, freemium) P1
D104 CoinMarketCap P3 · D105 CoinPaprika P3
D106 Chainlink Data Feeds P2 · D107 Pyth Hermes P2 · D108 RedStone P3
D109 Binance public API (CEX cross-check) P2 · D110 CCXT P2

### 10 Risk/Security D111-D120
D111 Rekt.news P2 · D112 SlowMist Hacked P3 · D113 Immunefi P3 · D114 DeFiSafety P3 · D115 CertiK Skynet P3 · D116 Forta P3
D117 GoPlus Security (key, freemium) P2
D118 Honeypot.is P3 · D119 RugCheck P3 · D120 Chainabuse P3

### 11 Governance/Tokenomics/Dev D121-D125
D121 Snapshot P2 · D122 Tally P3 · D123 Governance forums (Discourse) P2 · D124 Tokenomist P3 · D125 GitHub API P3

### 12 News/Sentiment D126-D135 (context only; via A002/A004 bus)
D126 The Defiant · D127 Bankless · D128 Blockworks · D129 DL News · D130 CoinDesk · D131 Cointelegraph · D132 Reddit · D133 Santiment · D134 LunarCrush: all P3. D135 X/Twitter+Telegram: PAID.

### 13 Macro/Network D136-D138
D136 FRED P3 · D137 Fear&Greed P3 · D138 ultrasound.money P3

### 14 Datasets/Discovery/MCP D139-D145
D139 BigQuery crypto P3 · D140 AWS Public Blockchain Data P3 · D141 Kaggle P3 · D142 HuggingFace datasets P3 · D143 awesome-defi P3 · D144 best-of-crypto P3 · D145 CoinGecko MCP P2

## Tier summary (operator-claimed): P1=18, P2=39, P3=85, PAID=3, total 145
P1 set: D001-D008, D022, D023, D027, D042, D083, D084, D091, D092, D096, D103.

## Detector -> sources
FLOW-01: primary D001, D008; cross-check D027/D042, D103
DRAIN-02: D022, D023, D027; cross D083/D092
MIGRATE-03: D001, D003, D006; cross D013, D014
UTIL-04: D042, D043, D044; cross D083
STABLE-05: D003, D064, D065; cross D060

## Operator's 3-source starter: D001-D008 + D022/D023 + D083 (claimed all free & keyless)
NOTE for report: researcher found this claim conflicts with notes (D027/D096 need keys; D084/D092/D091 need keys; D103 key). Operator's own P1 list also includes keyed sources.

## Verify checklist per source
docs URL+endpoint; auth + key name in .env.example; rate limit/cost (remove TBV); ToS/robots; provenance fields (source_id, fetched_at, response id); status ⬜->🔜->✅ when one raw cited record lands.
