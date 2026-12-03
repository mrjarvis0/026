# Detector ko behtar karne ke experiments (niyam pehle likhe, 2026-12-02)

## Kya behtar karna hai
"Agle 4 ghante me bada boom?" Baseline jise harana hai: **seedha niyam, 24h range** (model abhi uske barabar hai).

## Possibilities
| # | Idea | Nayi jaankari? |
|---|---|---|
| E1 | HAR volatility (5m se 1h / 4h / 1d / 7d / 30d realised vol), jump, upar-neeche ka vol | nahi, behtar naap |
| E2 | Order flow: trades ki ginti, trade size, taker imbalance | kuch had tak |
| E3 | Futures positioning: funding, open interest, long/short, taker ratio | haan |
| E4 | Doosre coins ka haal (market-wide volatility) | haan |
| E5 | **Deribit implied volatility (DVOL)**: option bazaar khud kitni hulchul ki umeed kar raha hai | **haan, sabse naya** |
| E6 | Logistic banaam boosted trees banaam dono ka ausat | tareeka |
| E7 | Model ko har teen mahine dobara sikhana | tareeka |
| E8 | Alag target: "apne normal se kahin bada" move (volatility-adjusted) | target |
| E9 | Direction: momentum, flow, upar/neeche vol, funding | direction |

## Niyam
- Data: BTC, ETH, BNB, XRP, SOL, hourly. Features sirf us ghante tak ke (leak test).
- Development folds: 2023 aur 2024 (sikhaya usse pehle ke data par, beech me horizon ka gap).
- Naap: average precision (AP), aur top 3% alerts ki precision. Seedhe niyam se fark ka 95% range
  (poore din resample karke).
- Behtar tabhi maana jayega jab **dono saalon** me AP baseline se zyada ho aur pooled precision-gain ka
  95% range 0 se upar ho.
- Kitne experiments chale, sab report honge (zyada try karne se ek ittefaq se jeet sakta hai).
- 2025-2026: sirf chune hue ek model ke liye, ek baar, "doosri nazar" ke label ke saath. Saaf pushti ke
  liye aise coins chahiye jo kabhi nahi dekhe gaye (alag download).

## E8 / E9 ke niyam (E0-E7 ke nateeje dekhne se pehle joda)
- E8 (volatility-adjusted target, k=3): yahan "24h range" jaan-boojh kar kamzor hota, isliye pratiyogi =
  kai seedhe niyamon me se wo jiska AP **training** data par sabse zyada ho. Feature set: base aur all.
- E9 (direction, sirf un ghanton par jahan bada boom aaya): pratiyogi = 50%, training ka bahumat, momentum
  aur ulta-momentum (1h, 4h, 24h) — training par sabse accha. "Behtar" = dono saal pratiyogi se upar aur
  pooled accuracy ka 95% range 50% aur pratiyogi dono se upar. Alag se: sirf sabse bharose wale 30% jawab.

## E10 (E0-E7 ke nateeje dekhne ke BAAD joda; isliye iski jeet kamzor saboot hogi)
E0-E7: 54 experiments, koi "better" nahi. 2023 me models niyam se peeche: 2022 ke tez bazaar ka seekha
shaant saal me nahi chalta. Idea: kam, sirf volatility wale features, log paimane par (HAR jaisa), ya
trees jinhe sirf "zyada volatility -> zyada khatra" ki disha me jaane diya jaye.
- E10a: logistic, log(range_24h, rv_1h, rv_24h, rv_7d, rv_30d)
- E10b: E10a + log(dvol)
- E10c: sirf log(range_24h) + log(dvol)
- E10d: monotonic trees, E10b ke features

## Freeze: 2025-2026 kholne se PEHLE (2 Dec 2026)
Dev par 107 experiments chale; 2 "better" nikle (itne try me 2-3 ittefaq se bhi aa sakte hain).
Do alag kaam hain, isliye ek-ek model (upar "ek model" likha tha; ye badlav yahan darj hai):
- **W (warning)**: target = volatility-adjusted 4h move; E0 base features, trees.
  Pass: pooled precision gain (best simple rule se) ka 95% range > 0, aur dono saal AP rule se upar.
- **D (direction)**: 4h ke andar aane wale 3%+ boom ki disha; base + positioning, logistic.
  Pass: pooled accuracy ke 95% range ka neecha sira > 50% aur > rule, aur dono saal rule se upar.
- Sikhane ka tareeka wahi: har saal ke liye usse pehle ke data par. 2026 = Jan-Nov.
- Sirf ek baar. Fail hua to fail likha jayega; settings badal kar dobara nahi chalega.
- Chetavni: 2025-26 ka data purane study me dekha ja chuka hai (naye target aur positioning ke saath nahi).

## Forward test (shadow.py) ke niyam, pehla record likhne se pehle
W: >= 30 declustered warnings ke baad, model ki precision simple rule (rv_4h_x) se upar aur din-resample
95% range 0 se upar. D: >= 100 judged booms ke baad, accuracy ke range ka neecha sira 50% aur rule dono se
upar; "sure only" ko alag, rule ke saath. Tab tak: koi alert nahi.

## Tuning (operator ke kehne par, 2 Dec 2026), grid chalane se pehle
Sirf purane 5 coins, sirf 2023-2024. Naye coins ko tuning me chhua tak nahi jayega.
- W2: trees; max_depth 2/3/4, min_samples_leaf 500/2000, (lr, iter) = (0.05,200)/(0.02,500),
  features base / base+har / base+har+flow (36). Chunav: dono saal ke AP ka ausat.
- D2: logistic; C 0.003/0.01/0.1/1, features positioning / base+positioning / base+har+positioning /
  base+flow+positioning / base+har+flow+positioning (20). Chunav: pooled direction accuracy.
- Grid ka best dev number apne aap optimistic hota hai; asli ank naye coins par hi maana jayega.

## Unseen coins: ADA, LINK, AVAX, LTC, DOT (naye data par koi model chalane se PEHLE likha, 2 Dec 2026)
- Chaar ummeedwar: W, D (pehle se freeze) aur W2, D2 (tuning ke best, sirf purane coins se chune).
- Models sirf purane 5 coins se seekhte hain (har saal usse pehle ke data par); naye coins sirf jaanche jate hain.
- Mukhya: 2025-01..2026-11. Saath me (sirf report): 2023-24.
- Pass W: simple rule (training se chuna) par precision gain ka 95% range > 0, aur dono saal AP rule se upar.
- Pass D: pooled accuracy ke range ka neecha sira > 50% aur > rule, dono saal rule se upar.
- Pass D-sure (training ke sabse bharose wale 30% level se upar): wahi shart, rule usi rows par naapa jaye.
- 4 ummeedwar hain: ek akela, kinare wala pass kamzor saboot hai.
- Ek baar. Iske baad in coins par jo bhi tune hoga, uska saaf saboot sirf aane wala data hoga.
- Seema: wahi samay-kaal aur wahi bazaar; coins naye hain, market naya nahi.
- Kholne se pehle sudhaar: `unseen.py` ke direction-pratiyogi me "training ka bahumat" (E9 niyam) chhoota
  tha; joda, test ke saath. Rehearsal: purane coins ko "naya" bana kar 2023-24 par wahi code chalaya, chaaron
  dev ank hubahu aaye (W AP .1683, W2 .1797, D 55.47%, D2 56.05%).

## Hulchul meter (A005) - naapne se pehle likha, 3 Dec 2026
- Ye model nahi, wahi seedha niyam hai jise koi model hara nahi paya. Disha ka koi dawa nahi.
- Ank: pichhle 24 band 1h candles ki range (high/low - 1).
- Star: pichhle 730 din ke muqable: calm < 50%, normal 50-80%, high 80-95%, very high >= 95%.
- "Bada move": agle 4 ghante me abhi ke close se 3% upar ya neeche chhua.
- Meter har star ke saath batayega: us coin me pichhle 730 din me aise ghanton ke baad kitni baar bada move
  aaya, aur kisi bhi ghante me kitni baar. 90 din se kam history: meter nahi.
- Jaanch: 10 coins, saal 2023-2026; cuts aur frequency sirf us saal se pehle ke 730 din se.
  Pass (a): har saal pooled asli rate calm < normal < high < very high.
  Pass (b): har coin-saal me high-aur-upar ka asli rate calm se zyada.
  Sirf report: pehle bataya % banaam asli % (kitna khisakta hai).
- Seema: ye data pehle dekha ja chuka hai; ye saaf holdout nahi, ek varnan ki jaanch hai.

### Nateeja (3 Dec 2026)
Pass (a) har saal: haan. Pass (b): 40 me se 40 coin-saal. Told / real, "very high": 2023 75.7/53.5,
2024 57.8/54.9, 2025 43.4/45.6, 2026 49.2/43.2; "calm": 12.8/6.9, 8.3/7.8, 6.6/8.0, 8.3/6.0.
BTC 2025 aur SOL 2026 pandas se alag nikale: hubahu.

## Order book / liquidation recording (record.py) - data aane se PEHLE likha, 3 Dec 2026
Sawaal: kya order book, trade flow aur liquidations me bade move se pehle kuch dikhta hai jo
sirf price me nahi dikhta?
- Record: BTC, ETH, BNB, XRP, SOL; har minute ek saar (kachcha tick data save nahi hota).
- "Bada move": agle 60 minute me price, pichhle 30 din ke 1h volatility ka 3 guna, upar ya neeche.
- Faisla tabhi: kam se kam 90 din, har gine gaye din me 70%+ minute record, aur 100+ bade move
  (ek move ek hi baar gina jaye, 60 minute ka antar). Isse pehle koi model nahi, koi nateeja nahi.
- Pehle 60% din sikhane ke liye, 1 din ka gap, aakhri 40% par EK BAAR jaanch.
- Muqabla: wahi model (trees) sirf price/volume features par, banaam unhi me book/flow/liquidation
  jod kar. Pass (khatra): top 3% alerts ki precision ka fark, 95% range (din resample) > 0, aur AP zyada.
- Pass (disha): bade move wale samay par accuracy ke range ka neecha sira > 50% aur > momentum niyam.
- Pass na hua to likha jayega ki is data me bhi kuch nahi mila.

## Boom ke kuch minute pehle / shuru hote hi (onset.py) - chalane se PEHLE likha, 3 Dec 2026
Operator: "kuch minute pehle alert, timer ke saath". 30 Nov ko 1m par yahi 18 din ke holdout par chala tha
(research/boom). Ab 10 coins, 1m, 2021-12..2026-11.

### A. Pehle se chetavni (recipe aur pass-niyam research/boom/PREREGISTRATION.md se, bina badlav)
- boom.features + boom.labels, k=3. Teen size: 15m me >=0.4%, 60m me >=0.8% (purane), aur naya
  "asli boom": 60m me >=2%.
- Sikhana: sirf BTC, ETH, BNB, XRP, SOL, 2025 se pehle, 600,000 random minute (seed 0). Alert = training
  score ka top 2%; ek coin me horizon tak ek hi alert. Disha: logistic, training booms par.
- Parkh: 2025-01..2026-11, purane 5 aur naye 5 coins alag-alag. Ek baar.
- Pass 1 (chetavni): alert ke baad boom ka share, 95% range ka neecha sira >= 2 x aam rate.
- Pass 2 (disha): boom aaye alerts me sahi disha ka neecha sira > 50%.
- Pass 3 (paisa): entry ek minute baad; alert wali taraf horizon tak ka ausat - 0.30% > 0 (neecha sira).
- Timer (sirf report): alert ke baad 1/3/5/10/15 (ya 5/15/30/60) minute tak boom ka share, aur boom tak
  ka beech wala samay.

### B. Shuru hote hi pakad (koi model nahi, koi tuning nahi)
- Trigger: pichhle 5 minute ka move >= max(floor, 3 x 1m volatility x sqrt(5)); floor 1% aur floor 2%.
  Disha = move ki disha. Entry = agle minute ka open. Ek coin me 60 minute tak ek hi trigger.
- Naap, entry se 60 minute ke andar: +floor ya -floor me se pehle kaun (aage chala / palta); 15 aur 60
  minute par disha me return, 0.30% cost ke baad.
- Pass: 2022-2024 AUR 2025-2026 dono me: "aage chala" share ka neecha sira > 50% aur 60m net return ka
  neecha sira > 0. 95% range poore din resample karke.

### Nateeja: kuch minute pehle / shuru hote hi (3 Dec 2026, ek baar)
A: chetavni PASS, disha PASS, paisa FAIL (teeno size, purane aur naye coins). B: dono floor FAIL.
