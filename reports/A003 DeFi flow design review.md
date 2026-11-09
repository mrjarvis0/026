# A003 draft ko pehle theek karo, phir md files likho

**BLUF:** A003 ka draft direction mein sahi hai (read-only, deviation-only, trust 1, aggregates-only storage), lekin md files likhne se pehle 6 cheezein fix karni padengi. (1) Detector maturity `planned` fleet ki vocabulary mein nahi hai, built agents sab `implemented` use karte hain. (2) 0.60 ceiling measured error rate ke bina maturity-gate law se takraata hai, to confidence "withheld" rakho. (3) TVL ko seedha "flow" maanna galat hai, kyunki TVL price-dependent hai; flow token quantity se nikalna hoga. (4) Operator ka "3-source starter keyless hai" claim galat hai: D027, D096, D084, D092 aur D091 ke liye key/quota chahiye, aur D103 CoinGecko ke official limits verify nahi hue. (5) DeFiLlama (S075), DexScreener (S102), GeckoTerminal (S103) pehle se A001 ko assign hain, ownership conflict hai. (6) "Money ka sach" section advice jaisa padhta hai, usse deviation-only language mein likhna hoga. 145 sources mein se sirf ~12 Phase 1 ke layak hain; baaki P2/P3 context hain, aur D126-D135 (news) bus se aayenge, naya connector nahi. Note: draft ka poora text mujhe nahi mila, isliye manifest/section 9 ke points aapke brief par based hain.

## Sabse bada khatra: "flow" ka matlab galat ho sakta hai

Draft ka core promise "liquidity flow" hai, lekin DeFiLlama ka TVL USD mein hota hai aur prices mostly CoinGecko se aate hain, to balance na badle tab bhi price se TVL hilta hai ([DeFiLlama docs](https://docs.llama.fi)). Agar FLOW-01 seedha dTVL par z-score lagaye, to ETH 10% gire aur detector "outflow" bol dega, jo jhooth hoga. Fix: per token quantity lo (DeFiLlama `/protocol/{p}` ka per-token breakdown; field names abhi verify nahi hue) aur dTVL = Price effect + Flow effect + Cross term mein todo: P = sum q(t-1)*dp, F = sum dq*p(t-1), C = sum dq*dp. Anomaly sirf F / TVL(t-1) par chalao, cross term chhupao mat. Jahan sirf USD TVL mile, wahan series ko "USD-denominated, not flow" label karo. Yeh derivation hamari apni hai (sourced nahi), isliye backtest se pehle test fixture mein iska identity check (dTVL = P+F+C) rakho.

Kuch aur traps jo detector spec mein likhne honge: constant-product pools mein pure price move bhi quantity badal deta hai (isliye invariant-implied quantity se compare karke residual ko hi flow bolo); rebasing tokens (stETH, aTokens) mein balance bina deposit ke badhta hai (shares/index use karo); protocol ka apna reward token TVL mein hota hai aur uska price endogenous hai (ex-native variant alag report karo); aur protocol TVL adapters ka sum hai, adapter edit par step-change aa sakta hai, usse "data revision" flag karo, flow nahi. Double counting poori tarah hat nahi sakti: ek paper apni definition mein ~$139.9B tak double counting estimate karta hai ([Luo et al.](https://arxiv.org/pdf/2404.11745v5)), aur Aave looping par DeFiLlama aur critics ka vivaad April 2026 mein bhi unresolved hai ([crypto.news](https://crypto.news/defillama-founder-rejects-claims-aave-tvl-is-inflated-by-looping-trades/)). Isliye raw, ex-native, ex-looped variants side by side dikhao; unka disagreement khud ek finding hai.

## Anomaly method aur 0.60 ceiling: dono ko measured banao

Plain z-score heavy tails par bahut zyada alert dega. Robust approach: log-normalised flow par median/MAD (scale 1.4826, cutoff 2.5-3 convention hai, calibrated nahi) ([Leys et al.](https://arxiv.org/pdf/1707.09752v2.pdf)), seasonality ke liye STL decomposition ([Hochenbaum et al.](https://arxiv.org/pdf/1704.07706)), aur change-point sirf context flag ke roop mein. Sparse pools mein MAD 0 aa sakta hai, to absolute floor lagao. Minimum history ka koi DeFi-specific source nahi mila; thumb rule (unverified): hourly data ke liye ~28 din, daily ke liye 8+ hafte; usse kam par detector "cannot be determined" bole. Thresholds theory se nahi, backtest ke false-alarm budget se set hon.

Ceiling par: fleet ke A001 aur A007 manifests 0.60 use karte hain, to 0.60 ek policy cap ki tarah consistent hai. Dikkat yeh hai ki detector ka error rate abhi measured nahi hai, aur AGENTS.md ke maturity-gate ke hisaab se `implemented` detector alert hi nahi kar sakta. To confidence value 0.60 dikhana galat impression dega. Recommendation: manifest mein `ceiling: 0.60` cap rahe, lekin output mein confidence "withheld" ho jab tak backtest na ho. Validation ke baad ceiling = min(policy cap, held-out calibration ka Wilson lower bound). Labelled positives kam hain (hacks, depegs, rug pulls clustered hote hain), to 20 events par recall ka interval ~±20 percentage points hota hai, yeh report mein likho. Zero-event case mein rule of three / Wilson upper bound use karo ([arXiv 2109.12464](https://arxiv.org/pdf/2109.12464)). Backtest labels ke liye UST (May 2022), Euler, Curve/Vyper, Nomad, Wormhole aur USDC March 2023 depeg achhe positives hain (dates/amounts hamne verify nahi kiye; DeFiLlama hacks se confirm karna). USDC depeg ke sources flow sizes par disagree karte hain (CEX-to-DEX $300M/h vs $1.2B/h), to raw Curve logs se nikalo, summaries se nahi ([EigenPhi](https://eigenphi.substack.com/p/usdc-depegging-victims-signals-and-opportunities)). Time-based split, random nahi.

## 145 sources: 12 adopt karo, baaki queue mein

Pehle sach: operator ka "D001-D008 + D022/D023 + D083 sab free aur keyless" claim adha sahi hai. DeFiLlama free base `api.llama.fi` bina auth ke chalta hai, lekin free path list mein `/bridges` aur `/hacks` dikhe nahi, to D006 aur D007 ka free hona unconfirmed hai ([llms-free.txt](https://api-docs.defillama.com/llms-free.txt)). D009 (Unlocks) khud TBV hai. DexScreener keyless hai par sirf current snapshot deta hai, history nahi ([DexScreener docs](https://docs.dexscreener.com/api/reference)). GeckoTerminal ka free limit sources mein conflict karta hai (30/min FAQ vs 10/min dex-api page) ([FAQ](https://apiguide.geckoterminal.com/faq); [dex-api](https://www.geckoterminal.com/dex-api)). Operator ke apne P1 mein keyed sources hain: The Graph (D096) mein ab key zaroori hai, free ~100k queries/month (official pricing page se verify nahi hua) ([Graph docs](https://thegraph.com/docs/en/subgraphs/providers/subgraph-studio/managing-api-keys/)); Etherscan V2 (D092) free 3 calls/sec, 100k/day, aur 2026-11-03 se limit par hard block, overage free mein nahi ([Etherscan](https://docs.etherscan.io/resources/rate-limits)); Blockscout (D091) free plan 100K credits/day, 5 RPS, aur ek key 100+ chains cover karti hai ([Blockscout](https://docs.blockscout.com/rate-limits)); Alchemy free tier (D084) badi `eth_getLogs` range reject karta hai ([Alchemy](https://support.alchemy.com/articles/1883074130-why-do-i-see-a-free-tier-error-when-calling-eth-getlogs-with-a-large-block-range)). CoinGecko Demo ke figures (10k credits/month, 100 req/min) sirf ek competitor article se hain, official page 404 tha ([CMC Academy](https://coinmarketcap.com/academy/it/article/understanding-crypto-api-subscription-models-for-traders-in-2026)), to D103 ko sirf price cross-check ke liye rakho.

Corrected plan (key flag: K = key chahiye, S = secrets declaration manifest mein, V = pehle verify karo):

| Phase | Sources | Key/flag | Kaam |
|---|---|---|---|
| 1 (keyless, deterministic) | D001 TVL, D003 Stablecoins (+ stablecoin prices), D004 DEX volumes, D005 Fees, D008 Prices/blocks | none; throttle + backoff, free rate limit empirical probe karo (V) | FLOW-01, STABLE-05 ka main data |
| 1 | D022 DexScreener | none; snapshot-only | pool liquidity snapshot, DRAIN-02 |
| 1 | D007 Hacks | V (free/Pro unconfirmed) | detector ko skip nahi, sirf annotation + backtest labels |
| 1 | D083 PublicNode | none; limits unverified (V) | chain verification, chhoti block windows |
| 1b | D091 Blockscout | K (free key) S | corroboration, Etherscan se behtar multi-chain |
| 2 | D006 Bridges, D002 Yields | V (free?) | MIGRATE-03 |
| 2 | D023 GeckoTerminal | none par limit conflict (V), 30/min assume, cache | DexScreener ka history-wala partner |
| 2 | D092 Etherscan V2 | K S | sirf Blockscout fallback; free chain list unverified |
| 2 | D096 + D027/D042 subgraphs | K S, query counter budget | jahan DeFiLlama detail na de |
| 2 | D013 L2Beat, D014 Growthepie, D064 Circle, D065 Tether | V | MIGRATE-03 / STABLE-05 cross-check |
| 2 | D103 CoinGecko, D106 Chainlink, D107 Pyth | D103 K optional S | sirf price cross-check, independent oracle median |
| 3 | baaki P2/P3 protocols, bridges, perps, security (D111-D120), governance (D121-D125) | har ek ka verify checklist | demand aane par |
| Bus se, connector nahi | D126-D135 news/sentiment, D109 Binance (A005 ke paas) | none | A002/A004/A005 se events |
| Abhi nahi | D020 Nansen, D021 Allium, D135 X/Twitter (PAID), D084 Alchemy (jab tak zaroorat na ho) | K, paid | defer |

Do rules aur: cross-check ke liye "2 independent sources per metric" tabhi sachi hai jab dono sach mein independent hon. Jaise TVL ke liye D001 aur D027/D042 alag hain, lekin DeFiLlama ke saare D001-D008 ek hi vendor hain; unhe ek source family gino. Aur price manipulation ke liye jis pool ko dekh rahe ho, usi pool ka price valuation mein mat lo; independent median lo aur disagreement flag karo. Source registry mein ek row = ek source + ek access method rakha hai, yeh achha design hai; bas tiers ko doosre risk ke hisaab se rebalance karo: 18 P1 ki jagah ~12 Phase 1/1b. Missing sources mein stablecoin depeg aur circulation feed DeFiLlama ke andar hi hai (`/stablecoinprices`, `/stablecoincharts`), to extra cost nahi.

Ownership: S075/S102/S103/S104 `sources/README.md` mein A001 ko assigned hain (aur `config/sources/a001.yaml` mein). Default recommendation: A003 protocol/pool-level aggregates ka owner, A001 address-level ka; dono configs update karo. A001 ka DeFi code (`config/providers/defillama.py` etc.) import mat karo kyunki agents ek doosre ko call nahi karte (AGENTS.md section 5); A003 ka apna patla http client rakho. Agar shared client chahiye to wo A001 working code ka REFACTOR hoga, jo operator ki approval maangta hai.

## Detectors: 5 mein se 3 v1, baaki ka data poora hone par

Draft ke 5 detectors (FLOW-01, DRAIN-02, MIGRATE-03, UTIL-04, STABLE-05) ka concept theek hai, lekin sabka maturity `implemented` ho, ceiling "withheld", aur har ek ka output "observed deviation D, magnitude M, robust z, baseline N days, coverage C%, jo alag-alag explanations se distinguishable nahi" template mein ho.

| Detector | Fix |
|---|---|
| DET-DEFI-FLOW-01 (v1) | Quantity-based F/TVL, price-effect alag, adapter-change jump = data revision; ex-native/ex-looped variants |
| DET-DEFI-DRAIN-02 (v1) | Pool liquidity drop + concentration (top-N share/HHI) merge karo; min liquidity/age filter; descriptive, "rug" label nahi; D022/D023/D027 |
| DET-DEFI-STABLE-05 (v1) | Peg deviation bps + duration, 2 independent venues + pool composition imbalance (3pool jaisa); "failure" label nahi; Circle/Tether D064/D065 transparency cross-check |
| DET-DEFI-MIGRATE-03 (v2) | Bridge locked vs destination minted; dono chains ka coverage proof zaroori; D006 free hai ya nahi pehle verify |
| DET-DEFI-UTIL-04 (v2) | Utilisation ko current kink se normalise karo (governance kink badalti hai, jaise USDT kink 94% se 92% 2026-10-21) ([RareSkills](https://rareskills.io/post/aave-interest-rate-model); [CryptoBriefing](https://cryptobriefing.com/aave-raises-usdt-borrowing-costs-kink/)); on-chain params chahiye, isliye subgraph/RPC key phase |
| Later candidates | BRIDGE-BACKING, ORACLE-DIVERGENCE (bps + staleness), LIQUIDATION-CASCADE, NEW-POOL indicators (feature checklist, probability nahi) |

Teeno v1 detectors keyless data par chal sakte hain, isliye pehle wo. "Absence" ka koi bhi claim (jaise "koi outflow nahi") tabhi, jab window fully observed ho: har protocol/chain ka last-observed timestamp, delta ke liye kam se kam 2 snapshots, stale source par "cannot be determined" aur `system.source.stale` event. Manipulation traps (looping, flash-loan one-block spikes, self-funded incentive APY, stale price feeds) ke liye end-of-block smoothing aur intra-day reversal flag spec mein likho.

## Manifest aur "money ka sach" section ke concrete fixes

Manifest (sentinel ko id, name, status, trust, invariants, evidence, charter chahiye, aur trust level 2 bina detectors+tests ke 1 par cap hota hai):

| Field | Draft | Sahi value |
|---|---|---|
| status | scaffold | scaffold (registry aur AGENTS.md row ke saath teeno jagah same; "partial" jab pipeline aaye) |
| trust.level | 1 | 1 (sahi) |
| tools | rpc.call, brain.query, brain.write, store.read | http.get (REST ke liye), brain.query, brain.write, store.read; rpc.call sirf jab seedha chain padho. Typed registry abhi khaali hai, to comment mein "target tools" likho (A001 jaisa) |
| model | draft ka tier | `tier: none` (deterministic stats, A015 jaisa) |
| detector maturity | `planned` x4 | `implemented` sab 5 par |
| ceiling | 0.60 | 0.60 policy cap, confidence withheld till measured |
| memory | defi, projects.* | reads: global, entities, defi; writes: defi. `entities` write tabhi jab ledger entry intent ho. Naam exactly `defi` (namespace drift ek known bug class hai) |
| invariants | - | `execution_enabled: false`, `reports_deviation_only: true`, `coverage_required_for_absence: true` |
| secrets | - | key NAMES declare karo (Blockscout, Etherscan, Graph, CoinGecko), values sirf `.env` mein |
| budget | - | per-poll call cap, per-source rate limit config mein, degrade-to-coarser mode |

Execution scanner `sendTransaction`, `sign_transaction`, `private_key`, `create_order` jaise literal tokens non-test code mein pakadta hai; DeFi calldata decode karte waqt in naamon se bacho. Deviation scanner "bullish", "bearish", "price target", "should buy" jaise phrases flag karta hai.

Section 9 "money ka sach" (paise kamane ke use cases) ko fleet rule 1/6 ke saath align karo: A003 sirf "observed liquidity deviation + sources + coverage" dega, "smart money", "signal", "truth" ya "yeh khareedo" nahi. Section ka naam "Isse kya pata chalta hai aur kya NAHI" jaisa kuch rakho: kya observe hota hai, kis baseline se, kaun si alternative explanations possible hain, aur trade ka faisla A003 ka kaam nahi (Trading Desk, sentinel gate ke through). Storage: aggregates-only theek hai, lekin raw response `data/raw/` mein source_id + fetched_at + response hash ke saath hi rakho, warna provenance law tootta hai; retention policy aur git-ignore runtime state likho (A015 ka 38 MB snapshot isi wajah se exclude hua tha).

## Build order aur open questions ke defaults

10-step build order mein 3 changes: (a) offline fixtures + `doctor`/`demo` pehle (A015 style), live poll baad mein; (b) detectors se pehle provenance/coverage layer (raw store, last-observed, stale handling); (c) bus events (`config/events/a003.*.v1.yaml`, relay) detectors ke baad. Registration ke 12 touches mein sabse badi trap AGENTS.md fleet-table row hai: sentinel parser "reserved" waali rows skip karta hai, to row se "(reserved)" hatao aur status teen jagah match karo, warna status drift check fail hoga.

Open questions ke recommended defaults: pehla detector FLOW-01 (data keyless, sabse zyada upyogi, par decomposition ke saath). Chains: Ethereum + Base + Arbitrum theek hain, lekin Etherscan V2 ke free chain list par Base/Optimism ka status sources mein conflict karta hai, to explorer ke liye Blockscout lo ([Blockscout migration guide](https://docs.blockscout.com/devs/migrate-from-etherscan.md)); Solana DeFiLlama (keyless) se hi. Aggregates-only storage: haan, raw payload ke saath. `config/sources/a003.yaml`: haan, source IDs aur key names ke saath, key values nahi. Trust: 1 jab tak detectors aur tests na hon. Team: Intelligence Team, A003 hi rahe. Kernel wiring (adapter `bootstrap/adapters/a003.py`) detectors ke baad.

## Prioritized fix list

| # | Fix | Kyun |
|---|---|---|
| P0-1 | FLOW-01 ko quantity-based decomposition mein badlo | warna price move = fake outflow |
| P0-2 | Maturity `planned` -> `implemented`, confidence withheld | maturity-gate law |
| P0-3 | Source ownership (S075/S102/S103/S104) A001 ke saath settle karo | registry conflict |
| P0-4 | "3 keyless" claim hatao, secrets declaration + key flags | sentinel secrets boundary |
| P1-5 | Section 9 deviation-only language | fleet invariant |
| P1-6 | Coverage/provenance/stale-handling spec | coverage-before-absence, provenance laws |
| P1-7 | v1 detectors 3 (FLOW, DRAIN, STABLE); UTIL, MIGRATE v2 | data availability |
| P1-8 | 145 sources 12 adopt + queue + bus-only + paid | bloat |
| P2-9 | Backtest plan: labelled events, time split, Wilson bounds | ceiling ko measured banane ke liye |
| P2-10 | AGENTS.md row + registry + docs 3 jagah sync | status drift |

## Pehle ye files likho

Agent folder `F:\026\agents\A003_DeFi_Flow_Intelligence\` mein: `agent.yaml` (upar waali table se), `README.md` (A001/A003 boundary + "kya pata chalta hai / kya nahi"), `config/detectors.yaml` aur `config/protocols.yaml` (gating config-driven, A015 pattern), `docs/detectors.md` (formula, baseline, history requirement, traps, uncertainty template), `docs/sources.md` (corrected phase table + verify checklist status), `docs/data-contract.md` (provenance fields, coverage, retention, raw vs aggregate), `BUILD_LOG.md` (agent ka). Repo-level: `config/sources/a003.yaml`, `sources/README.md` mein D-to-S ID merge (S122 se aage) aur ownership fix, `config/agents/registry.yaml` mein A003 block, `AGENTS.md` row (line ~103) + roadmap, `docs/manual/06-agents.md` (lines ~25, ~60), `05-data-sources.md`, root `BUILD_LOG.md` append, `PROJECT_STATE.md` overwrite. Code baad mein: `bootstrap/adapters/a003.py`, wire.py entry, events yaml, tests (behavior, regression, architecture). Last step `python -m security.sentinel` PASS hona chahiye.

## Conclusion

Draft ki asli kamzori sources ki sankhya ya detectors ki sankhya nahi hai, balki yeh hai ki "flow" abhi measured quantity nahi, USD TVL ka alias hai, aur confidence ka number measurement se pehle de diya gaya hai. Ye dono fix hone par A003 fleet ke baaki agents jaisa evidence-grade ban jaata hai; 145-source registry ko ek roadmap ki tarah rakho, build list ki tarah nahi.

Jo abhi bhi unknown hai: DeFiLlama free rate limit aur ToS/attribution, `/bridges` aur `/hacks` free hain ya Pro, GeckoTerminal ka sahi free limit, Graph ka current free allowance, aur sentinel ke `_MATURITIES` set ki exact contents. Inhe pehle ek chhote probe aur docs check se close karo, phir files commit karo. Draft ka original text, sentinel aur tests hamne run/dekha nahi.
