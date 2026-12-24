# 14 · Volume aur order flow

Volume batata hai chaal ke peeche kitne log the. Dhyan: crypto me kuch exchange aur bot jhootha volume banate hain. 026 sirf Binance ka volume leta hai.

---

## Q01 · OBV
**Kya hai:** Chadhne wali candle ka volume jodo, girne wali ka ghatao.

**Pakka rule**
1. OBV + volume jab close upar, - volume jab neeche
2. OBV apne 20 average ke upar = up, neeche = down

**Kaise use karein:** Price aur volume ek taraf hain ya nahi.

**Kab dhokha deta hai:** Ek badi candle poori line badal deti hai.

**026 me:** Code bana hai (lagataar ek taraf batata hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: obv](https://www.luxalgo.com/library/concept/obv/)

---

## Q02 · OBV divergence
**Kya hai:** Price naya low, OBV nahi.

**Pakka rule**
1. Price ka LL par OBV ka HL = bullish
2. Price ka HH par OBV ka LH = bearish
3. Do mod ke beech 5 se 60 candle

**Kaise use karein:** Chaal ke peeche log kam ho rahe hain.

**Kab dhokha deta hai:** Hafton tak chal sakta hai.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: obv divergence](https://www.luxalgo.com/library/concept/obv-divergence/)

---

## Q03 · Accumulation/Distribution divergence
**Kya hai:** Close candle ke kis hisse me hua, volume ke saath.

**Pakka rule**
1. Har candle: volume × ((close - low) - (high - close)) / (high - low)
2. Sabka jod = A/D line
3. Price ka LL, A/D ka HL = bullish, ulta bearish

**Kaise use karein:** Q02 ka behtar bhai.

**Kab dhokha deta hai:** Wick wali candles me ulta bolta hai.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: accumulation distribution line](https://www.luxalgo.com/library/concept/accumulation-distribution-line/)

---

## Q04 · Chaikin Money Flow
**Kya hai:** 20 candle me paisa andar aaya ya bahar gaya.

**Pakka rule**
1. Q03 wala number, 20 ka jod / 20 ka volume
2. +0.05 se upar = up, -0.05 se neeche = down

**Kaise use karein:** Trend ki pushti.

**Kab dhokha deta hai:** Beech me rehna aam hai.

**026 me:** Code bana hai (lagataar ek taraf batata hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: chaikin money flow](https://www.luxalgo.com/library/concept/chaikin-money-flow/)

---

## Q05 · Money Flow Index
**Kya hai:** Volume wala RSI.

**Pakka rule**
1. TP × volume, chadhne aur girne wale alag, 14 candle
2. 20 ke neeche se wapas = bullish
3. 80 ke upar se wapas = bearish

**Kaise use karein:** RSI ki jagah jab volume bharosemand ho.

**Kab dhokha deta hai:** Pump me 80 ke upar ghanton rehta hai.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: money flow index](https://www.luxalgo.com/library/concept/money-flow-index/)

---

## Q06 · VWAP
**Kya hai:** Aaj sabne average kis price par kharida.

**Pakka rule**
1. Din shuru (05:30 IST) se TP × volume ka jod / volume ka jod
2. Close upar = kharidne wale aage
3. Neeche = bechne wale aage

**Kaise use karein:** Din ke trade ki sabse kaam ki line.

**Kab dhokha deta hai:** 24 ghante ke bazaar me "din" ka shuru marzi ka hai.

**026 me:** Code bana hai (lagataar ek taraf batata hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: session vwap](https://www.luxalgo.com/library/concept/session-vwap/)

---

## Q07 · VWAP patti se wapasi
**Kya hai:** VWAP se bahut door jaakar lautna.

**Pakka rule**
1. VWAP ± 2 standard deviation
2. Close bahar tha, ab andar = VWAP ki taraf ishara
3. Din ke pehle 4 ghante mat ginno

**Kaise use karein:** Range wale din me.

**Kab dhokha deta hai:** Trend wale din patti ke saath hi chalta rehta hai.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: vwap bands](https://www.luxalgo.com/library/concept/vwap-bands/), [LuxAlgo Library: vwap mean reversion vs trend regimes](https://www.luxalgo.com/library/concept/vwap-mean-reversion-vs-trend-regimes/)

---

## Q08 · Anchored VWAP
**Kya hai:** Aakhri bade mod ke baad jisne kharida uska average.

**Pakka rule**
1. Aakhri bada swing high aur low (20 candle dono taraf)
2. Dono se VWAP kheencho
3. Close dono ke upar = up, dono ke neeche = down

**Kaise use karein:** Log apne average par aakar faisla lete hain.

**Kab dhokha deta hai:** Kaunsa mod chuna, sab usi par tika hai.

**026 me:** Code bana hai (lagataar ek taraf batata hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: anchored vwap](https://www.luxalgo.com/library/concept/anchored-vwap/)

---

## Q09 · Volume ka dhamaka (climax)
**Kya hai:** Sab ek saath bhaage, phir ulta.

**Pakka rule**
1. Volume 20 average ka 3 guna
2. Range 2 ATR ya zyada
3. Girawat ke baad close range ke 40 % se upar = bullish
4. Tezi ke baad 60 % se neeche = bearish

**Kaise use karein:** Girawat ka ant dhundne me.

**Kab dhokha deta hai:** Asli liquidation me ek ke baad dusra dhamaka aata hai.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: climactic action](https://www.luxalgo.com/library/concept/climactic-action/), [LuxAlgo Library: volume spike](https://www.luxalgo.com/library/concept/volume-spike/)

---

## Q10 · Volume sookhna
**Kya hai:** Koi bech nahi raha, koi kharid nahi raha.

**Pakka rule**
1. 3 candle ka average volume 50 ke average ka aadha ya kam

**Kaise use karein:** Breakout se pehle ka sannata. Akela kuch nahi.

**Kab dhokha deta hai:** Raat aur weekend me hamesha aisa hota hai.

**026 me:** Code bana hai (sirf halat batata hai, disha nahi). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: volume dry up](https://www.luxalgo.com/library/concept/volume-dry-up/)

---

## Q11 · Volume ke saath breakout
**Kya hai:** 20 candle ka breakout jisme log bhi hon.

**Pakka rule**
1. Close pichle 20 close ke upar (ya neeche)
2. Us candle ka RVOL 1.5 ya zyada

**Kaise use karein:** I10 ka chhana hua roop.

**Kab dhokha deta hai:** Bahut zyada volume wala breakout aksar aakhri hota hai.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: volume at breakout](https://www.luxalgo.com/library/concept/volume-at-breakout/)

---

## Q12 · Force Index
**Kya hai:** Chaal × volume.

**Pakka rule**
1. (close - pichla close) × volume, EMA13
2. 0 ko upar kaate = bullish, neeche = bearish

**Kaise use karein:** Elder ka tareeka, trend ki pushti.

**Kab dhokha deta hai:** Ek badi candle 13 candle tak asar rakhti hai.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: force index](https://www.luxalgo.com/library/concept/force-index/)

---

## Q13 · Ease of Movement
**Kya hai:** Kam volume me zyada chalna = rasta khaali.

**Pakka rule**
1. Beech ke price ka badlav × range / volume, 14 ka average
2. 0 ko upar kaate = bullish, neeche = bearish

**Kaise use karein:** Rukawat hai ya nahi.

**Kab dhokha deta hai:** Kam volume wale ghanton me jhoothe signal.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: ease of movement](https://www.luxalgo.com/library/concept/ease-of-movement/)

---

## Q14 · Klinger oscillator
**Kya hai:** Volume ki taakat ke do average ka fark.

**Pakka rule**
1. Volume force ka EMA34 - EMA55
2. Apne EMA13 ko upar kaate = bullish, neeche = bearish

**Kaise use karein:** Lambe paise ke bahav ke liye.

**Kab dhokha deta hai:** Formula mushkil, fayda saabit nahi.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: klinger volume oscillator](https://www.luxalgo.com/library/concept/klinger-volume-oscillator/)

---

## Q15 · Negative Volume Index
**Kya hai:** Shaant dinon me price kidhar gaya.

**Pakka rule**
1. Sirf us candle ka % jodo jiska volume pichli se kam ho
2. Line apne EMA255 ke upar = up, neeche = down

**Kaise use karein:** "Samajhdar log shaanti me kharidte hain" wala khayal.

**Kab dhokha deta hai:** Sirf ek khayal hai, daily chart ke liye.

**026 me:** Code bana hai (lagataar ek taraf batata hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: negative volume index](https://www.luxalgo.com/library/concept/negative-volume-index/)

---

## Q16 · Pocket pivot
**Kya hai:** Ek din ka kharid volume 10 din ke har bechne wale din se zyada.

**Pakka rule**
1. Close pichle se upar
2. Volume pichli 10 candle me har laal candle ke volume se zyada
3. Close SMA50 ke upar aur low SMA10 ke 2 % ke andar = bullish

**Kaise use karein:** Breakout se pehle ghusne ke liye.

**Kab dhokha deta hai:** Shares ke liye bana, wahan bhi sirf daily.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: pocket pivot](https://www.luxalgo.com/library/concept/pocket-pivot/)

---

## Q17 · Up/down volume
**Kya hai:** 50 candle me chadhne wala volume kitna.

**Pakka rule**
1. Chadhne wali candles ka volume / girne wali ka
2. 1.25 ya zyada = up, 0.8 ya kam = down

**Kaise use karein:** Maal jama ho raha hai ya bant raha hai.

**Kab dhokha deta hai:** Dheema hai.

**026 me:** Code bana hai (lagataar ek taraf batata hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: up down volume ratio](https://www.luxalgo.com/library/concept/up-down-volume-ratio/)

---

## Q18 · Mehnat zyada, natija kam
**Kya hai:** Bahut volume par price hila nahi.

**Pakka rule**
1. Volume 2 guna
2. Range 0.7 ATR ya kam
3. Girawat ke baad = bullish, tezi ke baad = bearish

**Kaise use karein:** Koi bada khiladi saamne khada hai.

**Kab dhokha deta hai:** Wo khiladi haar bhi sakta hai.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: effort vs result](https://www.luxalgo.com/library/concept/effort-vs-result/), [LuxAlgo Library: absorption](https://www.luxalgo.com/library/concept/absorption/)

---

## Q19 · No demand / no supply
**Kya hai:** Trend ke khilaf kamzor, shaant candle.

**Pakka rule**
1. Volume pichli do candle se kam
2. Range 0.7 ATR ya kam
3. Up trend me laal = bechne wale nahi, bullish
4. Down trend me hari = kharidne wale nahi, bearish

**Kaise use karein:** Pullback khatam hone ka ishara.

**Kab dhokha deta hai:** Shaant ghanton me bekaar.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: no demand no supply bars](https://www.luxalgo.com/library/concept/no-demand-no-supply-bars/)

---

## Q20 · Stopping volume
**Kya hai:** Girte price ko kisi ne rok liya.

**Pakka rule**
1. Volume 2.5 guna
2. Girawat ke baad naya 10 candle ka low
3. Close range ke upar ke aadhe me = bullish
4. Upar ulta = bearish

**Kaise use karein:** Q21 (test) ka intezaar karo.

**Kab dhokha deta hai:** Pehla rokna aksar kaafi nahi hota.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: stopping volume](https://www.luxalgo.com/library/concept/stopping-volume/)

---

## Q21 · Test candle
**Kya hai:** Rokne ke baad bechne wale bache hain ya nahi.

**Pakka rule**
1. Pichli 20 candle me Q20 jaisa volume
2. Ab low pichle low ke neeche, par volume 0.7 ya kam
3. Close upar ke aadhe me = bullish

**Kaise use karein:** Wyckoff ki pasandida entry.

**Kab dhokha deta hai:** Teen shart hain, teeno khud chune number.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: vsa test bar](https://www.luxalgo.com/library/concept/vsa-test-bar/)

---

## Q22 · 80 % rule
**Kya hai:** Kal ke value area me wapas ghusa to dusre sire tak.

**Pakka rule**
1. Aaj ka open kal ke value area ke bahar
2. Lagataar 2 close andar
3. Ishara = value area ke dusre kinare ki taraf

**Kaise use karein:** Market profile ka mashhoor rule.

**Kab dhokha deta hai:** "80 %" futures pit ke zamane ka daava hai, hamne alag se naapa hai (STATUS dekho).

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: 80 percent rule](https://www.luxalgo.com/library/concept/80-percent-rule/), [LuxAlgo Library: value area](https://www.luxalgo.com/library/concept/value-area/)

---

## Q23 · Naked POC
**Kya hai:** Purane din ka sabse zyada kharid-bech wala price jahan price lauta nahi.

**Pakka rule**
1. Har din ka POC nikaalo (V09)
2. Agle din se jo na chhua gaya wo naked
3. Chhua to hatao

**Kaise use karein:** Target ke liye.

**Kab dhokha deta hai:** Kabhi hafton tak nahi lautta.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: naked poc](https://www.luxalgo.com/library/concept/naked-poc/)

---

## Q24 · Initial balance
**Kya hai:** Pehle ghante ka high-low.

**Pakka rule**
1. Session ke pehle 60 minute ka high aur low
2. Uske bahar close = din ki disha ka ishara
3. Dono taraf toota = trade nahi

**Kaise use karein:** D01 isi ko test karta hai.

**Kab dhokha deta hai:** Crypto me "session ka pehla ghanta" tay nahi hai.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: initial balance](https://www.luxalgo.com/library/concept/initial-balance/)

---

## Q25 · Order book ka jhukav
**Kya hai:** Abhi khade kharid order zyada ya bech order.

**Pakka rule**
1. Upar ke 20 level ka kharid / (kharid + bech)
2. 65 % se upar = kharid ka jhukav, 35 % se neeche = bech ka

**Kaise use karein:** Agle kuch second ke liye. A005 isko naapta hai.

**Kab dhokha deta hai:** Order ek second me hat jaate hain, jaan-boojh kar bhi (spoofing).

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: order book imbalance](https://www.luxalgo.com/library/concept/order-book-imbalance/), [LuxAlgo Library: manipulation footprints](https://www.luxalgo.com/library/concept/manipulation-footprints/)

---

## Q26 · Absorption (delta se)
**Kya hai:** Log zor se kharid rahe hain par price nahi chadh raha.

**Pakka rule**
1. Taker delta aam se 2 SD zyada bechne ka, phir bhi candle laal nahi, girawat ke baad = bullish
2. Ulta = bearish

**Kaise use karein:** Binance ka taker data har candle me milta hai.

**Kab dhokha deta hai:** Futures me chal raha khel spot me nahi dikhta.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: absorption and exhaustion](https://www.luxalgo.com/library/concept/absorption-and-exhaustion/)

---

## Q27 · Taker ka jhukav
**Kya hai:** 24 candle me aage badh kar kisne kharida ya becha.

**Pakka rule**
1. (taker kharid - taker bech) / volume, 24 candle
2. +5 % se upar = up, -5 % se neeche = down

**Kaise use karein:** Asli dabav.

**Kab dhokha deta hai:** Badi kharid ke baad price gir bhi sakta hai: saamne wala bada tha.

**026 me:** Code bana hai (lagataar ek taraf batata hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: volume delta](https://www.luxalgo.com/library/concept/volume-delta/)

---

## Q28 · Poor high, single print, TPO
**Kya hai:** Market profile ke kinare ki shakal.

**Pakka rule**
1. Sire par 2 ya zyada TPO ek hi price par = adhoora kaam (poor)
2. Ek hi print ki poonch = poora (excess)
3. Poor sira dobara chhua jaata hai, aisa maana jaata hai

**Kaise use karein:** Futures ke din ke chart par.

**Kab dhokha deta hai:** 30 minute ke TPO chart chahiye, hamare paas nahi hai.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: poor high poor low](https://www.luxalgo.com/library/concept/poor-high-poor-low/), [LuxAlgo Library: excess](https://www.luxalgo.com/library/concept/excess/), [LuxAlgo Library: single prints](https://www.luxalgo.com/library/concept/single-prints/)
