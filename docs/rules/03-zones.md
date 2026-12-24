# 03 · Zones (wo dabbe jahan price wapas aata hai)

**Pehle sach:** hamne FVG aur CCZ zone 14-16 coins par 2 saal ke data se naape. Price zone par wapas zaroor aata hai, par **nakli zone par bhi utna hi** aata hai. Isliye zone ko "dekhne ki jagah" samjho, "khareedne ka signal" nahi.

---

## Z01 · Displacement (tez chaal)
**Kya hai:** Aam candles se saaf alag, badi aur ek tarfa candle. Zones isi se bante hain.

**Pakka rule**
1. Candle ki body pichli 20 candles ki average body se **1.5 guna ya zyada**.
2. Body poori candle ka **60 % ya zyada** (wick chhoti).
3. Lagataar 1 se 3 aisi candle ek hi disha me = displacement leg.
4. Peeche FVG (Z02) chhod jaaye to aur pakka.

**Kaise use karein:** Order block, breaker, MSS sab ke liye zaroori shart.

**Kab dhokha deta hai:** News candle bhi aisi hi dikhti hai aur aksar poori wapas ho jaati hai.

**026 me:** Code bana hai (A009 `liquidity.py`, M03 ke test me use hua), chart par nahi dikhta. 1.5 aur 60 % maine chune hain. Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: displacement](https://www.luxalgo.com/library/concept/displacement/)

---

## Z02 · Fair Value Gap (FVG)
**Kya hai:** 3 candle ka pattern jisme beech me khaali jagah reh jaati hai.

**Pakka rule**
1. Bullish: teesri candle ka low, pehli candle ke high se **upar**. Beech ki jagah = gap.
2. Bearish: teesri ka high, pehli ke low se neeche.
3. Gap kam se kam 0.25 ATR ka ho, warna shor hai.
4. Gap teesri candle ke **close** par pata chalta hai.

**Kaise use karein:** Nazdeeki kinara = pehla touch. Beech (50 %) = CE. Door wala kinara = galat sabit.

**Kab dhokha deta hai:** Test: 15m par gap 10 candle me 78.4 % baar chhua gaya, nakli zone 78.5 %. Har gap ko trade karne par fees ke baad 15m par **-0.44 R**, 1h par -0.21 R, 4h par -0.10 R har trade.

**026 me:** Chalta hai (Market me "FVG" button). Munafa nahi mila: `research/fvg/REPORT.md`. Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: fair value gap](https://www.luxalgo.com/library/concept/fair-value-gap/)

---

## Z03 · FVG ki haalat
**Kya hai:** Gap abhi kaam ka hai ya khatam.

**Pakka rule**
1. Open: price abhi nahi aaya.
2. Touched: nazdeeki kinara chhua.
3. Half: 50 % tak bhar gaya.
4. Filled: poora bhar gaya, chart se hatao.
5. Respected: andar aaya aur wapas usi disha me close hua.

**Kaise use karein:** Open aur touched par dhyan, filled ko bhool jao.

**Kab dhokha deta hai:** Touch ke baad lagbhag aadhe palte, aadhe toot gaye. Sikka uchhalne jaisa.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md). Rule 1 se 4 chalte hain (A009).
**Source:** [LuxAlgo Library: FVG behavior rules](https://www.luxalgo.com/library/concept/fvg-behavior-rules/)

---

## Z04 · Inversion FVG (IFVG)
**Kya hai:** Toota hua gap ulta kaam karne lagta hai.

**Pakka rule**
1. Ek FVG ho (Z02).
2. Candle uske door wale kinare ke paar **close** ho. Sirf wick se nahi.
3. Bullish gap toota to ab wo resistance, bearish toota to support.
4. Pehla retest sabse zyada maana jaata hai.

**Kaise use karein:** Retest par entry, stop gap ke dusre kinare ke peeche.

**Kab dhokha deta hai:** Bina displacement ke tootne par inversion kamzor.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: inversion FVG](https://www.luxalgo.com/library/concept/inversion-fvg/)

---

## Z05 · Balanced Price Range (BPR)
**Kya hai:** Upar ka gap aur neeche ka gap ek dusre par chadhe hue.

**Pakka rule**
1. Ek bearish FVG, phir 20 candle ke andar usi jagah bullish FVG (ya ulta).
2. BPR = sirf wo hissa jo dono me hai.
3. Disha = naye gap ki.
4. Door wale kinare ke paar close = radd.

**Kaise use karein:** Pehle touch par, naye gap ki disha me.

**Kab dhokha deta hai:** Bahut patla zone ho to fees stop se badi ho jaati hai (R06).

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: balanced price range](https://www.luxalgo.com/library/concept/balanced-price-range/)

---

## Z06 · Order Block (OB)
**Kya hai:** Tez chaal se pehle ki aakhri ulti candle.

**Pakka rule (bullish)**
1. Pehle displacement upar (Z01) dhundo jo swing high ke upar close kare (S04 ya S05).
2. Us leg se theek pehle ki aakhri **laal** candle = order block. Lagataar 2-3 laal ho to sab milakar.
3. Zone = candle ka poora high se low.
4. Zone ke neeche close = order block khatam.
5. Zone tabhi pakka hota hai jab swing toot jaaye, usse pehle nahi.

**Achha OB:** pehle sweep hua ho (L03), peeche FVG chhoda ho, discount me ho (Z11).

**Kaise use karein:** Pehli wapasi par. Stop zone ke peeche 0.25 ATR. Target agla liquidity (L11).

**Kab dhokha deta hai:** TradingView par ek khule test (algolego, 31 runs, BTC shaamil) me order block aur nakli level me bharosemand fark nahi mila.

**026 me:** Design bana hai (A009 board, 2026-12-19), banaya nahi gaya. Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: order block](https://www.luxalgo.com/library/concept/bullish-bearish-order-block/), `docs/research/order-block-com/README.md`

---

## Z07 · Breaker block
**Kya hai:** Fail hua order block jo ulti taraf kaam karta hai.

**Pakka rule (bullish)**
1. Swing low, phir swing high, phir price us low ke neeche gaya (sweep).
2. Phir displacement ke saath swing high ke upar close.
3. Girne wali leg ki laal candle(s) = breaker zone.
4. Upar se wapas zone par aana = entry ki jagah.
5. Zone ke neeche close = radd.

**Kaise use karein:** Retest par entry, tootne par nahi.

**Kab dhokha deta hai:** Sweep nahi hua to ye breaker nahi, mitigation block hai (Z08), jo kamzor maana jaata hai.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: breaker block](https://www.luxalgo.com/library/concept/breaker-block/)

---

## Z08 · Mitigation block
**Kya hai:** Breaker jaisa, par pehle sweep nahi hua.

**Pakka rule (bearish)**
1. Up trend me naya swing high pichle se **neeche** ruka (LH), sweep nahi hua.
2. Phir swing low ke neeche close (CHoCH).
3. LH banane wali aakhri hari candle = zone.
4. Zone ke upar close = radd.

**Kaise use karein:** Wapasi par short. Breaker se kam bharosa.

**Kab dhokha deta hai:** Upar ki liquidity abhi bachi hai, price use lene ja sakta hai.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: mitigation block](https://www.luxalgo.com/library/concept/mitigation-block/)

---

## Z09 · Rejection block
**Kya hai:** Sweep wali candle ki lambi wick hi zone ban jaati hai.

**Pakka rule (bearish)**
1. Swing high ki candle jiski upar ki wick poori candle ka 50 % ya zyada ho.
2. Wo wick kisi purane high ko sweep kare.
3. Zone = body ke upar se wick ke sire tak.
4. Wick ke sire ke upar close = radd.

**Kaise use karein:** Wick ke andar wapasi par short, stop sire ke upar.

**Kab dhokha deta hai:** Wick me kitna volume tha, candle nahi batati.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: rejection block](https://www.luxalgo.com/library/concept/rejection-block/)

---

## Z10 · Supply aur demand zone
**Kya hai:** Chhota aaram (base), phir tez nikalna.

**Pakka rule**
1. Base: 1 se 5 chhoti candles, har ek ki body average se chhoti, sab ek dusre par chadhi hui.
2. Uske turant baad displacement (Z01).
3. Demand zone: base ke sabse neeche ki wick se sabse upar ki body tak. Supply ulta.
4. Naam: Rally-Base-Rally, Drop-Base-Rally (demand); Drop-Base-Drop, Rally-Base-Drop (supply).
5. Har touch zone ko kamzor karta hai. 2 touch ke baad hatao.

**Kaise use karein:** Sirf pehla touch. Stop zone ke peeche.

**Kab dhokha deta hai:** Support/resistance me zyada touch = strong, yahan zyada touch = kamzor. Dono ko mat milao.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: supply & demand zones](https://www.luxalgo.com/library/concept/supply-and-demand-zones/)

---

## Z11 · Premium aur discount
**Kya hai:** Range ka upar ka aadha mehnga, neeche ka aadha sasta.

**Pakka rule**
1. Aakhri wo leg lo jisne BOS ya sweep kiya: uska low aur high.
2. 50 % = equilibrium.
3. Long sirf 50 % ke neeche, short sirf 50 % ke upar.
4. Leg ke bahar close ho to nayi leg lo.

**Kaise use karein:** Filter ki tarah. Trade ki quality nahi, jagah batata hai.

**Kab dhokha deta hai:** Tez trend me price 50 % tak wapas aata hi nahi.

**026 me:** Code bana hai (lagataar ek taraf batata hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: premium & discount](https://www.luxalgo.com/library/concept/premium-and-discount/)

---

## Z12 · Optimal Trade Entry (OTE)
**Kya hai:** Pullback ka 62 % se 79 % hissa.

**Pakka rule**
1. Displacement wali leg lo jisne structure toda.
2. Low se high tak fib.
3. Zone = 0.62 se 0.79 (beech 0.705).
4. Leg ke shuru ke point ke paar close = radd.

**Kaise use karein:** FVG ya OB is zone ke andar ho to dono milakar dekho.

**Kab dhokha deta hai:** Hamare test me 50-61.8 % band wale gap baaki gap se behtar **nahi** the.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md). Fib 50 aur 61.8 line aati hai (A009).
**Source:** [LuxAlgo Library: optimal trade entry](https://www.luxalgo.com/library/concept/optimal-trade-entry/)

---

## Z13 · CISD (Change in State of Delivery)
**Kya hai:** CHoCH se bhi jaldi milne wala palatne ka ishara.

**Pakka rule (bullish)**
1. Pehle low ka sweep (L03).
2. Low tak le jaane wali lagataar laal candles me **pehli** ka open = CISD level.
3. Candle ki body us level ke upar close ho.

**Kaise use karein:** Entry level par wapasi par, stop sweep ke low ke neeche.

**Kab dhokha deta hai:** Jaldi milta hai, isliye galat bhi zyada hota hai.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: change in state of delivery](https://www.luxalgo.com/library/concept/change-in-state-of-delivery/)

---

## Z14 · CCZ (aapka apna rule: Counter Candle Zone)
**Kya hai:** Ek run me 1-2 ulti candles, price peak bana kar unhi par wapas aata hai.

**Pakka rule**
1. Ek rang ki 3 ya zyada candles ka run.
2. Beech me 1 ya 2 ulti candles = zone.
3. Price naya peak banaye, phir zone par wapas aaye.
4. Entry zone ke kinare, stop zone ke peeche, target purana peak.

**Kab dhokha deta hai:** 16 coins par test: wapas aata hai (200 candle me 83 %), par nakli zone par bhi 83 %. Fees ke baad kisi timeframe me munafa saabit nahi hua.

**026 me:** Study hui (`research/ccz/REPORT.md`), TradingView script bani hai (chalakar dekhi nahi gayi). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** operator ka rule, 2026-12-22

---

## Z15 · Propulsion block
**Kya hai:** Order block ke andar bana doosra order block.

**Pakka rule**
1. Z06 ka zone
2. Price wapas aaye, andar ulti candle bane
3. Phir tez nikle = wo ulti candle naya zone

**Kaise use karein:** Chhota stop.

**Kab dhokha deta hai:** Chhote chart par hi dikhta hai. Code nahi.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: propulsion block](https://www.luxalgo.com/library/concept/propulsion-block/)

---

## Z16 · Volume imbalance
**Kya hai:** Do candle ki body ke beech khaali jagah, wick mili hui.

**Pakka rule**
1. Pichla close aur naya open me 0.1 ATR ya zyada fark
2. Wick aapas me chhue
3. Upar khula = bullish

**Kaise use karein:** Shares aur futures ke liye.

**Kab dhokha deta hai:** Crypto spot 24 ghante chalta hai, yahan lagbhag kabhi nahi banta.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: volume imbalance](https://www.luxalgo.com/library/concept/volume-imbalance/)

---

## Z17 · Implied FVG
**Kya hai:** Gap nahi, par lambi wick ke beech ka hissa.

**Pakka rule**
1. 3 candle, wick mile hue
2. Dono bahar wali wick lambi
3. Unke beech ka hissa zone

**Kaise use karein:** FVG ka kamzor roop.

**Kab dhokha deta hai:** FVG hi test me nahi jeeta, isliye iska code nahi.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: implied fvg](https://www.luxalgo.com/library/concept/implied-fvg/)

---

## Z18 · New day / new week opening gap
**Kya hai:** CME futures ke band aur khulne ke beech ka fark.

**Pakka rule**
1. Shukravar band aur ravivar khulne ka fark = NWOG
2. Beech ki line (50 %) khaas

**Kaise use karein:** BTC ka CME gap.

**Kab dhokha deta hai:** CME ka data chahiye, hamare paas nahi. Binance par gap hota hi nahi.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: new week opening gap](https://www.luxalgo.com/library/concept/new-week-opening-gap/), [LuxAlgo Library: new day opening gap](https://www.luxalgo.com/library/concept/new-day-opening-gap/), [LuxAlgo Library: weekend gap](https://www.luxalgo.com/library/concept/weekend-gap/)

---

## Z19 · Gap ka 50 % (CE)
**Kya hai:** FVG ke beech tak aaya aur wahan se lauta.

**Pakka rule**
1. FVG (Z02) ka theek beech
2. Pehli baar price wahan tak ya usse aage
3. Close door wale kinare se bahar na ho = gap ki disha

**Kaise use karein:** Z03 se behtar daam, par trade kam.

**Kab dhokha deta hai:** Aadha gap bharne ke baad poora bhi bharta hai.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: consequent encroachment](https://www.luxalgo.com/library/concept/consequent-encroachment/)

---

## Z20 · Bina wick wali candle
**Kya hai:** Badi candle jiske shuru me wick nahi.

**Pakka rule**
1. Body aam se 1.5 guna
2. Open wale sire par wick range ka 2 % se kam
3. Price pehli baar wapas us open tak aaye = candle ki disha

**Kaise use karein:** Wahan adhoore order maane jaate hain.

**Kab dhokha deta hai:** "Adhoore order" dikhte nahi, ye sirf khayal hai.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: wickless candle levels](https://www.luxalgo.com/library/concept/wickless-candle-levels/)

---

## Z21 · Reclaimed order block
**Kya hai:** Toota hua order block dobara kaam aaya.

**Pakka rule**
1. OB (Z06) toota
2. Price wapas uske paar close kare
3. Pehli disha me phir zone

**Kaise use karein:** V02 jaisa.

**Kab dhokha deta hai:** Itna dheela rule har jagah fit ho jaata hai. Code nahi.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: reclaimed order block](https://www.luxalgo.com/library/concept/reclaimed-order-block/)

---

## Z22 · Standard deviation projection
**Kya hai:** Range ki unchai ke guna par target.

**Pakka rule**
1. Asia range ya manipulation leg ki unchai = 1
2. Target -1, -2, -2.5, -4 guna

**Kaise use karein:** Target ke liye.

**Kab dhokha deta hai:** Naam statistics ka hai, asal me sirf range ka guna.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: standard deviation projections](https://www.luxalgo.com/library/concept/standard-deviation-projections/)
