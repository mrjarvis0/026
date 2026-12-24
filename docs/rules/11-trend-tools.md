# 11 · Trend ke auzaar

Ye sab ek hi sawaal ka jawab dete hain: abhi chaal kis taraf hai aur kitni saaf hai. Sab average par bane hain, isliye sab **der se** bolte hain. Ek saath 5 lagane se 5 guna pakka nahi hota, ye sab ek hi cheez naapte hain.

---

## J01 · Tez average (HMA)
**Kya hai:** Aam average se jaldi mudne wala average.

**Pakka rule**
1. WMA(10) ka dugna minus WMA(20), phir uska 4 ka WMA
2. Line upar mudi = up, neeche mudi = down
3. Faisla band candle par

**Kaise use karein:** Disha dekhne ke liye, entry ke liye nahi.

**Kab dhokha deta hai:** Jaldi mudne ki keemat: sideways me roz mudta hai.

**026 me:** Code bana hai (lagataar ek taraf batata hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: hma](https://www.luxalgo.com/library/concept/hma/)

---

## J02 · GMMA (12 average ki do patti)
**Kya hai:** Chhote time wale aur bade time wale log ek taraf hain ya nahi.

**Pakka rule**
1. Tez patti: EMA 3, 5, 8, 10, 12, 15
2. Dheemi patti: EMA 30, 35, 40, 45, 50, 60
3. Saari tez line saari dheemi line ke upar = up, sab neeche = down
4. Patti ek dusre me ghusi ho = koi trend nahi

**Kaise use karein:** Pullback me tez patti dheemi ko chhu kar wapas khule to trend zinda hai.

**Kab dhokha deta hai:** Badi chaal ke baad hi patti khulti hai, tab tak aadha rasta nikal chuka hota hai.

**026 me:** Code bana hai (lagataar ek taraf batata hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: guppy gmma](https://www.luxalgo.com/library/concept/guppy-gmma/), [LuxAlgo Library: ma ribbon](https://www.luxalgo.com/library/concept/ma-ribbon/)

---

## J03 · Average ki dhaal (slope)
**Kya hai:** Average sirf upar nahi, tezi se upar ja raha hai ya nahi.

**Pakka rule**
1. EMA20 abhi minus EMA20 5 candle pehle
2. Is fark ko ATR se baanto
3. 0.5 se zyada = up, -0.5 se kam = down, beech = seedha

**Kaise use karein:** Sideways ke jhoothe signal chhaantne ke liye.

**Kab dhokha deta hai:** 0.5 maine chuna hai. Bahut tez dhaal aksar thakaan ka ishara hoti hai (J16).

**026 me:** Code bana hai (lagataar ek taraf batata hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: ma slope filter](https://www.luxalgo.com/library/concept/ma-slope-filter/)

---

## J04 · Ichimoku badal
**Kya hai:** Ek hi chitra me trend aur sahara.

**Pakka rule**
1. Tenkan = 9 candle ke high-low ka beech, Kijun = 26 ka beech
2. Span A = dono ka beech, Span B = 52 ka beech, dono 26 candle aage kheenche
3. Close badal ke upar **aur** Tenkan Kijun ke upar = up
4. Dono ulta = down, badal ke andar = kuch nahi

**Kaise use karein:** Badal ka kinara sahara ya rukawat maana jaata hai.

**Kab dhokha deta hai:** 9-26-52 purane Japan ke 6 din ke hafte se aaye hain, crypto ke liye nahi bane.

**026 me:** Code bana hai (lagataar ek taraf batata hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: ichimoku system](https://www.luxalgo.com/library/concept/ichimoku-system/)

---

## J05 · Ichimoku TK cross
**Kya hai:** Tenkan aur Kijun ka kaatna, badal ki sahi taraf.

**Pakka rule**
1. Tenkan Kijun ko neeche se kaate
2. Us waqt close badal ke upar ho = bullish
3. Ulta kaate aur close badal ke neeche ho = bearish
4. Badal ke andar wala cross mat ginno

**Kaise use karein:** Trend ke saath dobara ghusne ke liye.

**Kab dhokha deta hai:** Sideways me lagataar kat-ta hai, isliye badal wali shart zaroori hai.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: ichimoku signals](https://www.luxalgo.com/library/concept/ichimoku-signals/)

---

## J06 · Parabolic SAR
**Kya hai:** Price ke peeche chalti bindiyan jo rukne ki jagah batati hain.

**Pakka rule**
1. SAR = pichla SAR + AF × (sabse door ka point - pichla SAR)
2. AF 0.02 se shuru, har naye sire par +0.02, zyada se zyada 0.20
3. Up me SAR pichle 2 candle ke low se upar nahi jaata
4. Price ne SAR chhua = palat gaya

**Kaise use karein:** Trend me stop khiskane ke liye.

**Kab dhokha deta hai:** Hamesha kisi ek taraf rehta hai, isliye sideways me baar baar palat-ta hai.

**026 me:** Code bana hai (lagataar ek taraf batata hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: parabolic sar](https://www.luxalgo.com/library/concept/parabolic-sar/)

---

## J07 · ADX aur DMI
**Kya hai:** Trend kitna majboot hai, aur kis taraf.

**Pakka rule**
1. +DM / -DM = aaj ke high-low ki pichle se badhat, Wilder 14 ka average
2. +DI aur -DI = uska ATR se hissa
3. ADX = dono ke fark ka average
4. ADX 25 se upar aur +DI bada = up, ADX 25 se upar aur -DI bada = down
5. ADX 20 se kam = trend nahi

**Kaise use karein:** Trend wale rules tabhi chalao jab ADX 25 se upar ho.

**Kab dhokha deta hai:** ADX bahut der se badhta hai. ADX girna palatna nahi, sirf dheema hona hai.

**026 me:** Code bana hai (lagataar ek taraf batata hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: adx dmi system](https://www.luxalgo.com/library/concept/adx-dmi-system/)

---

## J08 · Aroon
**Kya hai:** Naya high ya naya low kitni der pehle bana.

**Pakka rule**
1. Aroon Up = 100 × (25 - high ko kitni candle hui) / 25
2. Aroon Down = wahi low ke liye
3. Up 70 se upar aur Down 30 se neeche = up trend
4. Ulta = down

**Kaise use karein:** Breakout ke baad trend shuru hua ya nahi, ye dekhne ke liye.

**Kab dhokha deta hai:** Ek hi badi candle se dono number uchhal jaate hain.

**026 me:** Code bana hai (lagataar ek taraf batata hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: aroon](https://www.luxalgo.com/library/concept/aroon/)

---

## J09 · Vortex
**Kya hai:** Upar wali chaal aur neeche wali chaal ki daud.

**Pakka rule**
1. VM+ = is candle ka high minus pichla low, VM- = is candle ka low minus pichla high (bina minus sign)
2. 14 candle ka jod, true range ke jod se baanto
3. VI+ ka VI- ko upar kaatna = bullish, neeche = bearish

**Kaise use karein:** Naye trend ki shuruaat pakadne ki koshish.

**Kab dhokha deta hai:** Chhote timeframe par bahut baar kat-ta hai.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: vortex](https://www.luxalgo.com/library/concept/vortex/)

---

## J10 · Chandelier exit
**Kya hai:** Sabse upar ke price se latki hui stop.

**Pakka rule**
1. Long stop = 22 candle ka high minus 3 × ATR(22)
2. Short stop = 22 candle ka low plus 3 × ATR(22)
3. Close stop ke paar = disha badli

**Kaise use karein:** Trend trade me stop khiskane ka saaf tareeka (R10).

**Kab dhokha deta hai:** 3 ATR door hai, isliye bahut fayda wapas dena padta hai.

**026 me:** Code bana hai (lagataar ek taraf batata hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: chandelier stop](https://www.luxalgo.com/library/concept/chandelier-stop/)

---

## J11 · Kaufman efficiency ratio
**Kya hai:** Price seedha chala ya idhar-udhar bhatka.

**Pakka rule**
1. 10 candle ki seedhi doori / 10 candle ki saari chhoti chaalon ka jod
2. 1 = ekdum seedha, 0 = sirf shor
3. 0.6 ya zyada aur upar = up, 0.6 ya zyada aur neeche = down

**Kaise use karein:** Batata hai ki trend wale rule chalane layak bazaar hai ya nahi.

**Kab dhokha deta hai:** 10 candle chhota samay hai, jaldi badal jaata hai.

**026 me:** Code bana hai (lagataar ek taraf batata hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: kaufman efficiency ratio](https://www.luxalgo.com/library/concept/kaufman-efficiency-ratio/)

---

## J12 · Linear regression channel
**Kya hai:** Price ke beech se sabse sahi seedhi line, aur uske do kinare.

**Pakka rule**
1. Pichle 100 close par seedhi line lagao
2. Kinare = line se 2 standard deviation upar-neeche
3. Close bahar jaakar wapas andar aaye = andar ki taraf ishara

**Kaise use karein:** Range ya dheeme trend me kinare se wapasi.

**Kab dhokha deta hai:** Line har candle par dobara banti hai. Purane chart par jitni sundar dikhti hai, us waqt waisi nahi thi.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: linear regression channel](https://www.luxalgo.com/library/concept/linear-regression-channel/)

---

## J13 · Alligator
**Kya hai:** Teen average: jabda, daant, honth.

**Pakka rule**
1. Jaw = 13 ka smoothed average, 8 candle aage; Teeth = 8 ka, 5 aage; Lips = 5 ka, 3 aage
2. Lips > Teeth > Jaw aur close sabke upar = up
3. Ulta kram = down
4. Teeno uljhe hue = magarmach so raha hai, trade nahi

**Kaise use karein:** Sideways se door rehne ke liye.

**Kab dhokha deta hai:** Kram banne tak chaal ka bada hissa nikal chuka hota hai.

**026 me:** Code bana hai (lagataar ek taraf batata hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: alligator](https://www.luxalgo.com/library/concept/alligator/)

---

## J14 · Heikin Ashi trend
**Kya hai:** Average ki hui candles jo shor kam karti hain.

**Pakka rule**
1. HA close = (open + high + low + close) / 4
2. HA open = pichli HA candle ka beech
3. Lagataar 2 hari HA candle bina neeche ki wick ke = up
4. Lagataar 2 laal bina upar ki wick ke = down

**Kaise use karein:** Trend me bane rehne ke liye, jaldi na nikalne ke liye.

**Kab dhokha deta hai:** HA ka price **asli price nahi hai**. Us par entry ya stop kabhi mat rakho.

**026 me:** Code bana hai (lagataar ek taraf batata hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: heikin ashi](https://www.luxalgo.com/library/concept/heikin-ashi/)

---

## J15 · Andrews pitchfork
**Kya hai:** 3 mod se bana trishul, beech ki line par price aane ki ummeed.

**Pakka rule**
1. A, B, C teen lagataar mod chuno
2. Beech ki line A se B-C ke beech tak
3. Do line B aur C se usi dhaal par
4. Price beech ki line tak na pahunche = trend kamzor

**Kaise use karein:** Haath se kheench kar dekhne ki cheez.

**Kab dhokha deta hai:** A, B, C alag chuno to trishul poora badal jaata hai.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: andrews pitchfork](https://www.luxalgo.com/library/concept/andrews-pitchfork/)

---

## J16 · Trend ki thakaan
**Kya hai:** Trend bahut door nikal gaya ya taakat ghat rahi hai.

**Pakka rule**
1. Close SMA50 se 4 ATR ya zyada door
2. Ya: 2 ATR door aur pichli 10 candle me RSI divergence (I04)
3. Dono me se ek = thakaan

**Kaise use karein:** Naya trade mat jodo, purane ka stop kaso.

**Kab dhokha deta hai:** Ye palatne ka signal nahi. Tez tezi hafton tak "thaki hui" rehti hai.

**026 me:** Code bana hai (sirf halat batata hai, disha nahi). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: trend exhaustion](https://www.luxalgo.com/library/concept/trend-exhaustion/)

---

## J17 · Weinstein stage
**Kya hai:** Coin apni zindagi ke kis hisse me hai: 4 stage.

**Pakka rule**
1. SMA150 lo (daily par 30 hafte)
2. Stage 2: close upar aur SMA chadh raha (10 candle me 0.25 ATR se zyada) = up
3. Stage 4: close neeche aur SMA gir raha = down
4. Beech ke stage 1 aur 3 = seedha average, ruk jao

**Kaise use karein:** Sirf stage 2 me kharidna, stage 4 me kabhi nahi.

**Kab dhokha deta hai:** Shares ke liye bana. Daily se chhote chart par matlab kam ho jaata hai.

**026 me:** Code bana hai (lagataar ek taraf batata hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: weinstein stage analysis](https://www.luxalgo.com/library/concept/weinstein-stage-analysis/)

---

## J18 · Trendline tootna
**Kya hai:** Do ghatte high (ya do badhte low) ki line ke paar close.

**Pakka rule**
1. Do lagataar swing high, dusra pehle se neeche
2. Dono ko jodne wali line aage badhao
3. Line ke upar pehla close = bullish
4. Do badhte low ki line ke neeche close = bearish

**Kaise use karein:** Trend dheema padne ka pehla ishara.

**Kab dhokha deta hai:** Line todkar price aksar sideways ho jaata hai, seedha nahi palat-ta.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: trendline](https://www.luxalgo.com/library/concept/trendline/)

---

## J19 · Average par pullback
**Kya hai:** Up trend me EMA20 tak giraa aur wahin se utha.

**Pakka rule**
1. EMA50 EMA200 ke upar
2. Candle ka low EMA20 ko chhue, close upar ho
3. Pichli candle ka low EMA20 ke upar tha
4. Down trend me sab ulta

**Kaise use karein:** Chalte trend me sasta ghusne ke liye.

**Kab dhokha deta hai:** Trend ka aakhri pullback bhi bilkul aisa hi dikhta hai.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: pullback](https://www.luxalgo.com/library/concept/pullback/), [LuxAlgo Library: dynamic s r via ma](https://www.luxalgo.com/library/concept/dynamic-s-r-via-ma/)

---

## J20 · Bade timeframe ka filter
**Kya hai:** Bade chart ki disha ke saath hi trade.

**Pakka rule**
1. Aapke chart se 4 guna bada timeframe lo
2. Uski **band** candle ka close SMA50 ke upar = sirf long, neeche = sirf short

**Kaise use karein:** Har setup ke aage lagane layak chhanni.

**Kab dhokha deta hai:** Bade chart ki candle band hone se pehle uska natija mat maano, wo badal sakta hai.

**026 me:** Code bana hai (lagataar ek taraf batata hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: higher timeframe trend filter](https://www.luxalgo.com/library/concept/higher-timeframe-trend-filter/)
