# 13 · Hulchul (volatility)

Hulchul disha nahi batati, ye batati hai ki chaal kitni badi ho sakti hai. Shaanti ke baad toofan aata hai, ye sach hai. Toofan kis taraf aayega, ye koi nahi jaanta.

---

## K01 · Keltner channel ka breakout
**Kya hai:** ATR se bani patti ke bahar close.

**Pakka rule**
1. Beech = EMA20, kinare = ± 2 × ATR(20)
2. Upar ke kinare ke upar pehla close = bullish
3. Neeche ke neeche pehla close = bearish

**Kaise use karein:** Trend shuru hone par.

**Kab dhokha deta hai:** Range me ulta karna padta hai, pehle K06 dekho.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: keltner channels](https://www.luxalgo.com/library/concept/keltner-channels/)

---

## K02 · Double Bollinger zone
**Kya hai:** 1 standard deviation ke bahar = trend ka ilaaka.

**Pakka rule**
1. Beech = SMA20
2. Close +1 SD ke upar = up zone
3. Close -1 SD ke neeche = down zone
4. Beech = kuch nahi

**Kaise use karein:** Kab trend maano, kab range.

**Kab dhokha deta hai:** Zone ke kinare par roz andar-bahar.

**026 me:** Code bana hai (lagataar ek taraf batata hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: double bollinger zones](https://www.luxalgo.com/library/concept/double-bollinger-zones/)

---

## K03 · Band walk
**Kya hai:** Price patti ke kinare ke saath chal raha hai.

**Pakka rule**
1. 5 candle me 3 ya zyada close upar ki Bollinger patti par ya bahar = up
2. Neeche ki patti par = down

**Kaise use karein:** Is waqt ulta trade kabhi mat lo.

**Kab dhokha deta hai:** Walk ka ant bina bataye hota hai.

**026 me:** Code bana hai (lagataar ek taraf batata hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: band walk](https://www.luxalgo.com/library/concept/band-walk/)

---

## K04 · TTM squeeze
**Kya hai:** Bollinger patti Keltner ke andar ghus gayi, phir nikli.

**Pakka rule**
1. Bollinger (20, 2) poori Keltner (20, 1.5) ke andar = squeeze
2. Kam se kam 5 candle squeeze rahe
3. Squeeze khatam hone wali candle par momentum plus = bullish, minus = bearish

**Kaise use karein:** I07 ka mashhoor roop.

**Kab dhokha deta hai:** Pehli disha aksar jhoothi hoti hai.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: ttm squeeze](https://www.luxalgo.com/library/concept/ttm-squeeze/), [LuxAlgo Library: squeeze release direction](https://www.luxalgo.com/library/concept/squeeze-release-direction/)

---

## K05 · NR7
**Kya hai:** 7 candle me sabse chhoti candle, phir uska tootna.

**Pakka rule**
1. Range pichli 7 me sabse chhoti
2. Agli 3 candle me uske high ke upar close = bullish
3. Low ke neeche close = bearish

**Kaise use karein:** Daily chart ke liye bana.

**Kab dhokha deta hai:** Chhote chart par har thodi der me milta hai.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: nr4 nr7 narrow range bars](https://www.luxalgo.com/library/concept/nr4-nr7-narrow-range-bars/)

---

## K06 · Choppiness index
**Kya hai:** Bazaar bhatak raha hai ya chal raha hai.

**Pakka rule**
1. 100 × log10(14 ATR ka jod / 14 candle ki poori range) / log10(14)
2. 61.8 se upar = bhatak raha, trend wale rule band
3. 38.2 se neeche = saaf chaal

**Kaise use karein:** Chhanni. Disha nahi deta.

**Kab dhokha deta hai:** 61.8 aur 38.2 fibonacci se liye gaye hain, naap kar nahi.

**026 me:** Code bana hai (sirf halat batata hai, disha nahi). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: choppiness index](https://www.luxalgo.com/library/concept/choppiness-index/)

---

## K07 · Hulchul ka darja
**Kya hai:** Abhi ki hulchul pichle samay ke mukable kitni.

**Pakka rule**
1. ATR / price
2. Pichli 250 candle me uska darja
3. 90 % se upar = bahut zyada hulchul

**Kaise use karein:** Upar ho to size chhota (R02 khud kar deta hai), breakout par bharosa kam.

**Kab dhokha deta hai:** Zyada hulchul aur zyada ho sakti hai.

**026 me:** Code bana hai (sirf halat batata hai, disha nahi). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: volatility percentile rank](https://www.luxalgo.com/library/concept/volatility-percentile-rank/)

---

## K08 · Volatility breakout (Larry Williams)
**Kya hai:** Kal ki range ka aadha aaj ek taraf chal gaya.

**Pakka rule**
1. Aaj ka open ± 0.5 × kal ki range
2. Din me pehli baar upar wale ke upar close = bullish
3. Neeche wale ke neeche = bearish

**Kaise use karein:** Din ka trade, din band hone par bahar.

**Kab dhokha deta hai:** Shaant din me dono taraf jhoothe.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: volatility breakout](https://www.luxalgo.com/library/concept/volatility-breakout/)

---

## K09 · VCP (Minervini)
**Kya hai:** Har pullback pichle se chhota, phir breakout.

**Pakka rule**
1. 3 lagataar girawat, har ek pichli ki 70 % ya kam
2. Close SMA200 ke upar
3. Aakhri highs ke upar close = bullish

**Kaise use karein:** Tezi me maal jama hone ka chitra.

**Kab dhokha deta hai:** Shares ke liye bana, volume ka sookhna (Q10) bhi dekho.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: volatility contraction pattern](https://www.luxalgo.com/library/concept/volatility-contraction-pattern/)

---

## K10 · Williams Vix Fix
**Kya hai:** Daar ka naap, sirf price se.

**Pakka rule**
1. (22 candle ka sabse bada close - aaj ka low) / wahi close × 100
2. Apne average + 2 SD ke upar ya 50 candle ke sire ka 85 % = daar ka sira
3. Sira khatam aur hari candle = bullish

**Kaise use karein:** Girawat ke tal ki talaash.

**Kab dhokha deta hai:** Lambi mandi me har hafte "tal" dikhata hai.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: williams vix fix](https://www.luxalgo.com/library/concept/williams-vix-fix/)

---

## K11 · Mass index
**Kya hai:** Candle ki range phooli aur phir sikudi = palatne ka ishara.

**Pakka rule**
1. High-low ka EMA9 / uska EMA9, 25 candle ka jod
2. 27 ke upar jaaye, phir 26.5 ke neeche aaye
3. Us waqt EMA9 chadh raha tha = bearish, gir raha tha = bullish

**Kaise use karein:** Trend ke ant ke liye.

**Kab dhokha deta hai:** Kam milta hai aur disha kamzor hai.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: mass index](https://www.luxalgo.com/library/concept/mass-index/)

---

## K12 · Volatility ratio
**Kya hai:** Aaj ki candle aam se dugni.

**Pakka rule**
1. True range / pichli 14 ka average
2. 2 ya zyada = kuch hua hai

**Kaise use karein:** Is candle par entry mat lo, agli ka intezaar karo.

**Kab dhokha deta hai:** Disha nahi batata.

**026 me:** Code bana hai (sirf halat batata hai, disha nahi). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: volatility ratio](https://www.luxalgo.com/library/concept/volatility-ratio/)

---

## K13 · Din ki range khatam (ADR)
**Kya hai:** Aaj price utna chal chuka jitna aam din me chalta hai.

**Pakka rule**
1. Pichle 14 din ki range ka average
2. Aaj ka high - low us average tak pahunch gaya = range khatam

**Kaise use karein:** Iske baad naya breakout trade mat lo, target chhota rakho.

**Kab dhokha deta hai:** Khabar wale din range 3 guna bhi hoti hai.

**026 me:** Code bana hai (sirf halat batata hai, disha nahi). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: average daily range](https://www.luxalgo.com/library/concept/average-daily-range/)
