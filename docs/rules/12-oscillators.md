# 12 · Oscillators (taakat naapne wale)

Ye batate hain chaal kitni tez hai. Zyada tar RSI (I03) ke hi rishtedaar hain. "Oversold" ka matlab sasta nahi, sirf "tezi se gira" hai.

---

## O01 · CCI
**Kya hai:** Price apne aam level se kitna door gaya.

**Pakka rule**
1. TP = (high + low + close) / 3
2. CCI = (TP - TP ka 20 average) / (0.015 × average doori)
3. -100 ke neeche se wapas upar = bullish
4. +100 ke upar se wapas neeche = bearish

**Kaise use karein:** Range me wapasi ke liye.

**Kab dhokha deta hai:** Trend me +100 ke upar rehna taakat hai, bechne ka ishara nahi.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: cci](https://www.luxalgo.com/library/concept/cci/)

---

## O02 · Williams %R
**Kya hai:** 14 candle ki range me close kahan hai (Stochastic ulta).

**Pakka rule**
1. %R = (close - 14 ka high) / (14 ka high - low) × 100, yaani 0 se -100
2. -80 ko neeche se kaate = bullish
3. -20 ko upar se kaate = bearish

**Kaise use karein:** I13 ki jagah, dono saath nahi.

**Kab dhokha deta hai:** Bahut tez hai, bahut signal deta hai.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: williams percent r](https://www.luxalgo.com/library/concept/williams-percent-r/)

---

## O03 · Momentum / ROC
**Kya hai:** 10 candle me kitne % badla.

**Pakka rule**
1. ROC = close / 10 candle pehle ka close - 1
2. 0 ko upar kaate = bullish, neeche = bearish

**Kaise use karein:** Sabse seedha momentum.

**Kab dhokha deta hai:** 0 ke aas-paas lagataar kat-ta rehta hai.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: roc](https://www.luxalgo.com/library/concept/roc/)

---

## O04 · TSI (True Strength Index)
**Kya hai:** Do baar smooth kiya momentum.

**Pakka rule**
1. Har candle ka badlav, EMA25 phir EMA13
2. Usi ka bina sign wala average se baanto
3. Apne EMA7 ko upar kaate = bullish, neeche = bearish

**Kaise use karein:** Shaant line, kam jhoothe signal.

**Kab dhokha deta hai:** Do baar smooth, isliye der se.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: true strength index](https://www.luxalgo.com/library/concept/true-strength-index/)

---

## O05 · Awesome Oscillator
**Kya hai:** Chhote aur bade average ka fark (Bill Williams).

**Pakka rule**
1. Beech ka price = (high + low) / 2
2. AO = uska SMA5 - SMA34
3. 0 ko upar kaate = bullish, neeche = bearish

**Kaise use karein:** MACD jaisa hi kaam.

**Kab dhokha deta hai:** MACD ke saath lagana ek hi gawah ko do baar bulana hai.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: awesome oscillator](https://www.luxalgo.com/library/concept/awesome-oscillator/)

---

## O06 · Elder Impulse
**Kya hai:** Trend aur taakat dono ek taraf hon tabhi rang.

**Pakka rule**
1. EMA13 chadh raha **aur** MACD histogram badh raha = hara
2. Dono gir rahe = laal
3. Warna neela

**Kaise use karein:** Laal me kharidna mana, hare me bechna mana. Yahi asli kaam hai.

**Kab dhokha deta hai:** Hara hona kharidne ka signal nahi, sirf rok hatna hai.

**026 me:** Code bana hai (lagataar ek taraf batata hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: elder impulse system](https://www.luxalgo.com/library/concept/elder-impulse-system/)

---

## O07 · RSI-2 (Connors)
**Kya hai:** Bade up trend me chhoti gehri girawat.

**Pakka rule**
1. RSI sirf 2 candle ka
2. Close SMA200 ke upar aur RSI2 10 se neeche = bullish
3. Close SMA200 ke neeche aur RSI2 90 se upar = bearish

**Kaise use karein:** Shares ke index par mashhoor.

**Kab dhokha deta hai:** Girta chaaku pakadna. Crypto me ek girawat baaki 20 ki kamai kha sakti hai.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: rsi 2](https://www.luxalgo.com/library/concept/rsi-2/)

---

## O08 · Connors RSI
**Kya hai:** Teen cheezon ka mel: RSI3, lagataar din, aur aaj ki chaal ka darja.

**Pakka rule**
1. RSI(3) + streak ka RSI(2) + aaj ke % ka 100 candle me darja, teeno ka average
2. 10 se neeche aur close SMA200 ke upar = bullish
3. 90 se upar aur close SMA200 ke neeche = bearish

**Kaise use karein:** O07 ka sakht roop.

**Kab dhokha deta hai:** Bahut kam signal, isliye parakhna mushkil.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: connors rsi](https://www.luxalgo.com/library/concept/connors-rsi/)

---

## O09 · Stochastic RSI
**Kya hai:** RSI ka stochastic.

**Pakka rule**
1. RSI14 apni 14 candle ki range me kahan hai
2. 3 ka average = K, uska 3 ka average = D
3. 20 ke neeche K ne D ko upar kaata = bullish
4. 80 ke upar neeche kaata = bearish

**Kaise use karein:** Jaldi mod pakadne ke liye.

**Kab dhokha deta hai:** Indicator ka indicator: shor bahut zyada.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: stochastic rsi](https://www.luxalgo.com/library/concept/stochastic-rsi/)

---

## O10 · Chande Momentum (CMO)
**Kya hai:** Chadhai aur girawat ka seedha fark.

**Pakka rule**
1. 100 × (14 candle ki chadhai - girawat) / dono ka jod
2. -50 ke neeche se wapas = bullish
3. +50 ke upar se wapas = bearish

**Kaise use karein:** RSI jaisa, thoda tez.

**Kab dhokha deta hai:** RSI ke saath mat lagao.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: chande momentum oscillator](https://www.luxalgo.com/library/concept/chande-momentum-oscillator/)

---

## O11 · Fisher transform
**Kya hai:** Price ko aise badalna ki sire saaf dikhein.

**Pakka rule**
1. 10 candle ki range me beech ka price, -1 se +1
2. Smooth karke Fisher formula: 0.5 × ln((1+x)/(1-x))
3. -1 ke neeche apni pichli value ko upar kaate = bullish
4. +1 ke upar neeche kaate = bearish

**Kaise use karein:** Mod ke aas-paas tez line.

**Kab dhokha deta hai:** Sundar mod purane chart par dikhte hain, trend me lagataar galat.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: fisher transform](https://www.luxalgo.com/library/concept/fisher-transform/)

---

## O12 · TRIX
**Kya hai:** Teen baar smooth average ki raftaar.

**Pakka rule**
1. EMA15 ka EMA15 ka EMA15
2. Uska ek candle ka % badlav
3. 0 ko upar kaate = bullish, neeche = bearish

**Kaise use karein:** Bade trend ke mod.

**Kab dhokha deta hai:** Bahut der se.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: trix](https://www.luxalgo.com/library/concept/trix/)

---

## O13 · Ultimate Oscillator
**Kya hai:** Teen alag samay ka ek number.

**Pakka rule**
1. Kharid dabav = close - (low ya pichla close, jo neeche ho)
2. 7, 14, 28 candle ka average, vazan 4 : 2 : 1
3. 30 ke neeche se wapas = bullish
4. 70 ke upar se wapas = bearish

**Kaise use karein:** Ek samay ke dhokhe se bachne ke liye.

**Kab dhokha deta hai:** 30 tak kam hi jaata hai.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: ultimate oscillator](https://www.luxalgo.com/library/concept/ultimate-oscillator/)

---

## O14 · Schaff Trend Cycle
**Kya hai:** MACD ko do baar stochastic se guzaro.

**Pakka rule**
1. EMA23 - EMA50
2. Uska 10 candle ka stochastic, smooth, phir dobara wahi
3. 25 ko neeche se kaate = bullish
4. 75 ko upar se kaate = bearish

**Kaise use karein:** MACD se pehle bolta hai.

**Kab dhokha deta hai:** 0 ya 100 par chipka rehta hai, phir achanak palat-ta hai.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: schaff trend cycle](https://www.luxalgo.com/library/concept/schaff-trend-cycle/)

---

## O15 · WaveTrend
**Kya hai:** TradingView par mashhoor "Market Cipher" ka dil.

**Pakka rule**
1. TP ka EMA10, usse doori, doori ke average se baanto, EMA21 = WT1
2. WT1 ka 4 ka average = WT2
3. -53 ke neeche WT1 upar kaate = bullish
4. +53 ke upar neeche kaate = bearish

**Kaise use karein:** Sire par hi dekho, beech ke cross chhodo.

**Kab dhokha deta hai:** Bechne wale log sirf jeete hue signal dikhate hain.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: wave trend oscillator](https://www.luxalgo.com/library/concept/wave-trend-oscillator/)

---

## O16 · RSI failure swing
**Kya hai:** RSI ka apna double bottom (Wilder).

**Pakka rule**
1. RSI 30 ke neeche gaya
2. Wapas 30 ke upar, ek choti banayi
3. Phir gira par 30 ke upar ruka (kam se kam 5 ank)
4. Us choti ke upar nikla = bullish. Upar 70 par sab ulta

**Kaise use karein:** Oversold se zyada pakka ishara.

**Kab dhokha deta hai:** 60 candle ke andar poora hona chahiye, isliye kam milta hai.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: rsi failure swing](https://www.luxalgo.com/library/concept/rsi-failure-swing/)

---

## O17 · Hidden divergence (Cardwell)
**Kya hai:** Trend me pullback khatam hone ka ishara.

**Pakka rule**
1. Price ka low pichle se **upar**, RSI ka low pichle se **neeche** = bullish
2. Price ka high neeche, RSI ka high upar = bearish
3. Do mod ke beech 5 se 60 candle

**Kaise use karein:** Trend ke saath dobara ghusne ke liye.

**Kab dhokha deta hai:** Trend khatam hone se theek pehle bhi banta hai.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: hidden divergence](https://www.luxalgo.com/library/concept/hidden-divergence/), [LuxAlgo Library: cardwell positive negative reversals](https://www.luxalgo.com/library/concept/cardwell-positive-negative-reversals/)

---

## O18 · RSI ki trend range
**Kya hai:** Tezi me RSI 40 se 90 me rehta hai, mandi me 10 se 60 me.

**Pakka rule**
1. EMA50 EMA200 ke upar aur RSI 40-50 se upar muda = bullish
2. EMA50 neeche aur RSI 50-60 se neeche muda = bearish

**Kaise use karein:** 30/70 ki jagah trend me ye use karo.

**Kab dhokha deta hai:** Range badal chuki hai, ye baad me pata chalta hai.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: rsi range rules](https://www.luxalgo.com/library/concept/rsi-range-rules/)

---

## O19 · Stochastic pop
**Kya hai:** Shaant bazaar me achanak taakat.

**Pakka rule**
1. ADX 20 se kam (shaant)
2. 4 guna bade timeframe ka close SMA50 ke upar
3. Stochastic (14,3) 80 ko upar kaate = bullish
4. Ulta 20 ko neeche = bearish

**Kaise use karein:** Chhota, tez trade.

**Kab dhokha deta hai:** Shaant bazaar me aadhe se zyada pop bhi jhoothe hote hain.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: stochastic pop](https://www.luxalgo.com/library/concept/stochastic-pop/)

---

## O20 · Momentum thrust
**Kya hai:** Shaanti ke baad ek zordaar candle.

**Pakka rule**
1. Pichli 10 candle ki range aam se 20 % chhoti
2. Phir candle 2 ATR ya zyada
3. Close range ke upar ke 20 % me = bullish, neeche ke 20 % me = bearish

**Kaise use karein:** Nayi chaal ki shuruaat.

**Kab dhokha deta hai:** News candle bhi yahi hai aur aksar poori wapas hoti hai.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: momentum thrust](https://www.luxalgo.com/library/concept/momentum-thrust/)

---

## O21 · Elder Ray
**Kya hai:** Kharidne aur bechne walon ki alag taakat.

**Pakka rule**
1. Bull power = high - EMA13, Bear power = low - EMA13
2. EMA13 chadh raha, bear power minus me par badhna shuru = bullish
3. EMA13 gir raha, bull power plus me par ghatna shuru = bearish

**Kaise use karein:** Trend me pullback ka ant.

**Kab dhokha deta hai:** Do shart, dono EMA par tiki: sideways me bekaar.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: elder ray](https://www.luxalgo.com/library/concept/elder-ray/)

---

## O22 · QQE
**Kya hai:** Smooth RSI ke peeche chalta stop.

**Pakka rule**
1. RSI14 ka EMA5
2. Uski chaal ka do baar Wilder(27) average × 4.236 = doori
3. RSI us stop ke upar = up, neeche = down

**Kaise use karein:** Supertrend (I09), par RSI par.

**Kab dhokha deta hai:** 4.236 sirf fibonacci ka shauk hai, iski koi wajah nahi.

**026 me:** Code bana hai (lagataar ek taraf batata hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: qqe](https://www.luxalgo.com/library/concept/qqe/)

---

## O23 · KST (Know Sure Thing)
**Kya hai:** Chaar alag raftaar ka jod.

**Pakka rule**
1. ROC 10, 15, 20, 30 ke average
2. Vazan 1, 2, 3, 4
3. Apne 9 ke average ko upar kaate = bullish, neeche = bearish

**Kaise use karein:** Bade chart par.

**Kab dhokha deta hai:** Dheema hai.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: know sure thing](https://www.luxalgo.com/library/concept/know-sure-thing/)

---

## O24 · Coppock curve
**Kya hai:** Badi mandi ke tal ka ishara, sirf kharidne ke liye.

**Pakka rule**
1. ROC14 + ROC11, uska 10 ka WMA
2. 0 ke neeche ho aur upar mude = bullish
3. Bechne ka signal hota hi nahi

**Kaise use karein:** Mahine wale chart ke liye bana tha.

**Kab dhokha deta hai:** Chhote chart par iska asli matlab nahi bachta.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: coppock curve](https://www.luxalgo.com/library/concept/coppock-curve/)

---

## O25 · Balance of Power
**Kya hai:** Candle ke andar kaun jeeta.

**Pakka rule**
1. (close - open) / (high - low)
2. 14 ka average
3. 0 ko upar kaate = bullish, neeche = bearish

**Kaise use karein:** Volume ke bina dabav ka andaaza.

**Kab dhokha deta hai:** Wick wali candles me bekaar.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: balance of power](https://www.luxalgo.com/library/concept/balance-of-power/)

---

## O26 · Chipka hua oscillator
**Kya hai:** Overbought rehna kamzori nahi, taakat hai.

**Pakka rule**
1. Stochastic (14,3) lagataar 3 candle 80 ke upar = up
2. Lagataar 3 candle 20 ke neeche = down

**Kaise use karein:** "Overbought hai, bech do" wali galti se bachata hai.

**Kab dhokha deta hai:** Nikalne ka samay nahi batata.

**026 me:** Code bana hai (lagataar ek taraf batata hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: embedded readings](https://www.luxalgo.com/library/concept/embedded-readings/)
