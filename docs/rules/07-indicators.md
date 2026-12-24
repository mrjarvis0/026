# 07 · Indicators

Indicator price aur volume se hi bante hain. Koi bhi indicator aisi baat nahi jaanta jo chart me pehle se na ho.
App ke Market chart me kuch indicators "Indicators" menu me pehle se hain.

---

## I01 · Moving average (SMA, EMA) se trend
**Kya hai:** Pichli N candles ka average. EMA nayi candles ko zyada wazan deta hai.

**Pakka rule**
1. SMA(N) = pichle N close ka jod / N.
2. EMA = close × k + pichla EMA × (1 - k), k = 2 / (N + 1).
3. Close upar = up, neeche = down.
4. Faisla sirf band candle par.

**Kaise use karein:** Daily chart par SMA50. Close upar ho to hold, neeche ho to cash.

**Kab dhokha deta hai:** Sideways me baar baar andar-bahar karata hai.

**026 me:** Naapa gaya. **Ab tak ka sabse achha natija yahi hai:** daily SMA50 ne BTC, ETH aur SOL par sirf hold karne se kam girawat aur behtar Sharpe diya. Par SOL par aakhri 2 saal me -10.7 % saal ka nuksaan bhi hua. Fayde ka waada nahi (`research/trend/REPORT.md`). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: SMA](https://www.luxalgo.com/library/concept/sma/), [EMA](https://www.luxalgo.com/library/concept/ema/)

---

## I02 · Golden cross / death cross
**Kya hai:** 50 ka average 200 ke average ko kaate.

**Pakka rule**
1. Golden: SMA50 neeche se SMA200 ke upar.
2. Death: upar se neeche.
3. Sirf daily chart.

**Kaise use karein:** Bade trend ka naam dene ke liye.

**Kab dhokha deta hai:** Bahut der se aata hai. Hamare test me akela SMA200 BTC par fail hua.

**026 me:** Cross khud naapa nahi gaya. Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: golden cross](https://www.luxalgo.com/library/concept/golden-cross/)

---

## I03 · RSI
**Kya hai:** 0 se 100 ka number: haal me chadhne ki taakat girne ke mukable.

**Pakka rule**
1. RSI(14), Wilder ka tareeka: 100 - 100 / (1 + average chadhai / average girawat).
2. 30 ke neeche = oversold, 70 ke upar = overbought.
3. Oversold se palatna = kal RSI 30 se neeche tha aur aaj ka close kal se upar.

**Kaise use karein:** Range me kinaron par. Trend me 40-50 par pullback.

**Kab dhokha deta hai:** Tez trend me RSI hafton tak 70 ke upar rehta hai. 171 coins ka test: oversold ke baad 7 din me average coin se +0.28 %, had -0.51 se +1.23 %. **Kuch saabit nahi.**

**026 me:** Naapa gaya (`research/setups/`). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: RSI](https://www.luxalgo.com/library/concept/rsi/)

---

## I04 · Divergence (regular aur hidden)
**Kya hai:** Price aur RSI alag baat bol rahe hain.

**Pakka rule** (dono swing S01 se)
1. Regular bullish: price ka LL, RSI ka HL. Palatne ka ishara.
2. Regular bearish: price ka HH, RSI ka LH.
3. Hidden bullish: price ka HL, RSI ka LL. Trend jaari rehne ka ishara.
4. Hidden bearish: price ka LH, RSI ka HH.
5. Do swing ke beech 5 se 60 candles.

**Kaise use karein:** Level par, CHoCH (S05) ke saath.

**Kab dhokha deta hai:** Tez trend me 3-4 divergence fail hokar phir ek chalta hai.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: hidden divergence](https://www.luxalgo.com/library/concept/hidden-divergence/)

---

## I05 · MACD
**Kya hai:** Do EMA ka fark.

**Pakka rule**
1. MACD = EMA12 - EMA26. Signal = MACD ka EMA9.
2. MACD signal ke upar = taakat badh rahi. 0 ke upar = bada trend up.

**Kaise use karein:** Sirf 0 line ki disha me cross lo.

**Kab dhokha deta hai:** Price ke baad chalta hai, sideways me jhoothe cross.

**026 me:** Akela naapa nahi gaya. T01 ka mila-jula indicator vote naapa gaya: fees se pehle bhi lagbhag zero (`research/t01_study/REPORT.md`). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: MACD](https://www.luxalgo.com/library/concept/macd/)

---

## I06 · Bollinger Bands
**Kya hai:** Average ke upar-neeche ki patti jo hulchul ke saath phailti hai.

**Pakka rule**
1. Beech = SMA20. Patti = ± 2 standard deviation.
2. Range me: bahar jaakar andar close = beech tak wapasi ka trade.
3. Trend me: patti ke bahar close = taakat, ulta trade mat lo.

**Kab dhokha deta hai:** Range aur trend ka farq galat pakda to dono taraf se nuksaan.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: Bollinger Bands](https://www.luxalgo.com/library/concept/bollinger-bands/)

---

## I07 · Squeeze (hulchul ka dabna)
**Kya hai:** Bahut shaant bazaar ke baad badi chaal aati hai.

**Pakka rule**
1. Bollinger patti ki chaudai (upar - neeche) / beech.
2. Pichli 120 candles me sabse kam 10 % me ho = squeeze.
3. Patti ke bahar close = chaal shuru.

**Kaise use karein:** Chetavni ki tarah. Disha breakout se.

**Kab dhokha deta hai:** Badi chaal ka pata chalta hai, **disha ka nahi**. Boom report ka bhi yahi natija tha.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: Bollinger squeeze](https://www.luxalgo.com/library/concept/bollinger-squeeze/)

---

## I08 · ATR
**Kya hai:** Ek candle me average kitna hilta hai. Disha nahi batata.

**Pakka rule**
1. True range = max(high - low, |high - pichla close|, |low - pichla close|).
2. ATR = pichli 14 true range ka average.

**Kaise use karein:** Stop, target aur zone ka size isi se naapo, % se nahi.

**Kab dhokha deta hai:** Badi news candle ke baad ATR kuch der jhootha bada rehta hai.

**026 me:** Chalta hai, poori rule book isi par hai.
**Source:** [LuxAlgo Library: ATR](https://www.luxalgo.com/library/concept/atr/)

---

## I09 · Supertrend
**Kya hai:** ATR se bani trailing line.

**Pakka rule**
1. Line = (high + low) / 2 ± 3 × ATR(10).
2. Up me line sirf upar khisakti hai, neeche nahi.
3. Close line ke paar = palat gaya.

**Kaise use karein:** Trailing stop (R10) ke liye.

**Kab dhokha deta hai:** Sideways me baar baar palatta hai.

**026 me:** Naapna hai. Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: supertrend](https://www.luxalgo.com/library/concept/supertrend/)

---

## I10 · Donchian / 20 din ka breakout
**Kya hai:** Pichle 20 din ka sabse upar ya neeche tootna.

**Pakka rule**
1. Aaj ka close pichle 20 din ke sabse bade close ke upar = breakout.
2. Neeche = breakdown.

**Kaise use karein:** Mashhoor Turtle tareeka. Retest ke saath.

**Kab dhokha deta hai:** 171 coins, 2 saal, 7834 breakout: agle din average coin se **-0.02 %**. Yaani kuch nahi. Shares aur forex par bhi kuch nahi.

**026 me:** Scanner bana hai, naapa gaya (`research/setups/`). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: Donchian channels](https://www.luxalgo.com/library/concept/donchian-channels/)

---

## I11 · Relative volume (RVOL)
**Kya hai:** Aaj ka volume aam din se kitna zyada.

**Pakka rule**
1. RVOL = is candle ka volume / pichli 20 candles ka average.
2. 1.5 se upar = dhyan do. 3 se upar = kuch ho raha hai.
3. Behtar: din ke usi ghante ke average se tulna.

**Kaise use karein:** Breakout ko pakka karne ke liye.

**Kab dhokha deta hai:** Zyada volume girawat ka bhi hota hai. Chhote exchange par nakli volume.

**026 me:** Boom report: volume badhne par badi chaal ka chance 2.3 se 3.4 guna, disha ka nahi. Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: relative volume](https://www.luxalgo.com/library/concept/relative-volume/)

---

## I12 · CVD (Cumulative Volume Delta)
**Kya hai:** Market order se kharidne walon aur bechne walon ka farq, jodte hue.

**Pakka rule**
1. Delta = taker buy volume - taker sell volume (Binance har candle me deta hai).
2. CVD = delta ka jod.
3. Price naya high, CVD naya high nahi = khareedne ki taakat kam.

**Kaise use karein:** Sweep ya breakout par: asli ya khokhla.

**Kab dhokha deta hai:** Bade log limit order se bhi khareedte hain, wo CVD me ulta dikhta hai.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md). Top-200 coins ka taker flow chalta hai (A009 flow).
**Source:** [LuxAlgo Library: CVD](https://www.luxalgo.com/library/concept/cumulative-volume-delta/)

---

## I13 · Stochastic
**Kya hai:** Close pichli range me kahan hai.

**Pakka rule**
1. %K = (close - 14 candle ka low) / (14 ka high - low) × 100. %D = %K ka 3 average.
2. 20 ke neeche oversold, 80 ke upar overbought.
3. %K ka %D ko kaatna = signal.

**Kaise use karein:** Sirf range me.

**Kab dhokha deta hai:** RSI jaisi hi baat bolta hai. Dono ko "2 alag saboot" mat ginno.

**026 me:** Naapna hai (kam zaroori). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: stochastic](https://www.luxalgo.com/library/concept/stochastic-oscillator/)
