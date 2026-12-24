# 19 · Alag chart, machine learning aur test ke rule

Y wale rule sabse kam mashhoor aur **sabse zaroori** hain. Ye batate hain ki baaki 350 rules me se kis par bharosa karein.

---

## X01 · Renko
**Kya hai:** Samay hata do, sirf price ke eint.

**Pakka rule**
1. 1 % ka eint
2. Naya eint usi taraf 1 % par, ulti taraf 2 % par
3. Aakhri eint hara = up, laal = down

**Kaise use karein:** Shor kam dikhta hai.

**Kab dhokha deta hai:** Backtest me eint ka price asli nahi milta. Renko par "90 % jeet" wale video yahi chhupate hain.

**026 me:** Code bana hai (lagataar ek taraf batata hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: renko](https://www.luxalgo.com/library/concept/renko/)

---

## X02 · Point and figure
**Kya hai:** X aur O ke khambe.

**Pakka rule**
1. 1 % ka khaana
2. 3 khaane ulta chale tabhi naya khamba
3. X khamba = up, O = down

**Kaise use karein:** Bade level aur target (W02).

**Kab dhokha deta hai:** Der se bolta hai.

**026 me:** Code bana hai (lagataar ek taraf batata hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: point and figure](https://www.luxalgo.com/library/concept/point-and-figure/)

---

## X03 · Three line break
**Kya hai:** 3 line tode tabhi palta.

**Pakka rule**
1. Naya high = nayi hari line
2. Pichli 3 line ke low ke neeche close = laal

**Kaise use karein:** Trend me bane rehna.

**Kab dhokha deta hai:** Palatne tak bahut fayda wapas.

**026 me:** Code bana hai (lagataar ek taraf batata hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: line break](https://www.luxalgo.com/library/concept/line-break/)

---

## X04 · Kagi
**Kya hai:** Line jo mod par moti-patli hoti hai.

**Pakka rule**
1. Tay % ulta chale to nayi line
2. Purana high tode to moti (kharidne wale)

**Kaise use karein:** X02 jaisa.

**Kab dhokha deta hai:** Alag se code nahi, X02 wahi kaam karta hai.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: kagi](https://www.luxalgo.com/library/concept/kagi/)

---

## X05 · Teen timeframe ek taraf
**Kya hai:** 1x, 4x aur 16x sab ek raay.

**Pakka rule**
1. Teeno par close SMA50 ke upar = up, teeno neeche = down
2. Warna chup

**Kaise use karein:** S12 aur J20 ka sakht roop.

**Kab dhokha deta hai:** Jab teeno raazi hote hain tab chaal ka bada hissa nikal chuka hota hai.

**026 me:** Code bana hai (lagataar ek taraf batata hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: mtf alignment and confluence scoring](https://www.luxalgo.com/library/concept/mtf-alignment-and-confluence-scoring/)

---

## X06 · Rules ka jod (confluence)
**Kya hai:** Kitne alag gawah ek taraf.

**Pakka rule**
1. Alag **qism** ke ginno: trend, level, volume, samay
2. RSI + Stochastic + Williams = ek hi gawah

**Kaise use karein:** Market ke Rules tab me yahi ginti dikhti hai.

**Kab dhokha deta hai:** Ginti badhne se jeet badhti hai, ye hamne saabit nahi kiya. T01 ka vote bhi fees se pehle zero nikla tha.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: confluence and scoring systems](https://www.luxalgo.com/library/concept/confluence-and-scoring-systems/), [LuxAlgo Library: ensemble voting of signals](https://www.luxalgo.com/library/concept/ensemble-voting-of-signals/)

---

## X07 · Trend hai ya range
**Kya hai:** Kaunse rule chalane hain.

**Pakka rule**
1. ADX 25 ya zyada **aur** choppiness (K06) 50 ya kam = trend wala bazaar
2. Warna range wala

**Kaise use karein:** Chhanni.

**Kab dhokha deta hai:** Badalne ke baad pata chalta hai.

**026 me:** Code bana hai (sirf halat batata hai, disha nahi). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: trend range classifiers](https://www.luxalgo.com/library/concept/trend-range-classifiers/)

---

## Y01 · Seekhne aur jaanchne ka data alag
**Kya hai:** Jis data par rule banaya, us par parakhna dhokha hai.

**Pakka rule**
1. Samay ke hisaab se baanto: pehla hissa seekhne ko, aakhri jaanchne ko
2. Jaanchne wala **ek hi baar** kholo
3. Phir rule mat badlo

**Kaise use karein:** 026 ka exam yahi karta hai: pehla saal, dusra saal.

**Kab dhokha deta hai:** Baar baar jaanchoge to wo bhi seekhne wala data ban jaata hai.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: in sample out of sample split](https://www.luxalgo.com/library/concept/in-sample-out-of-sample-split/)

---

## Y02 · Setting badalne par rule tike
**Kya hai:** RSI 14 par fayda, 13 aur 15 par nuksaan = kismat.

**Pakka rule**
1. Setting ke aas-paas ke number bhi chalao
2. Sab thoda-thoda achhe hon to theek, ek hi achha ho to chhodo

**Kaise use karein:** Pass hone ke baad ka agla kadam.

**Kab dhokha deta hai:** Sabse achha number chun lena sabse aam galti hai.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: parameter stability](https://www.luxalgo.com/library/concept/parameter-stability/)

---

## Y03 · Bahut saare test ka daam
**Kya hai:** 100 bekaar rule test karo to 5 "achhe" dikhenge.

**Pakka rule**
1. Jitne test, utni sakht shart (Holm ka tareeka)
2. Kitne test kiye, hamesha likho

**Kaise use karein:** 026 ke exam me laga hai.

**Kab dhokha deta hai:** YouTube par sirf jeeta hua test dikhaya jaata hai.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: resampling tests](https://www.luxalgo.com/library/concept/resampling-tests/)

---

## Y04 · Future mat dekho
**Kya hai:** Backtest me kal ka data aaj istemal ho jaana.

**Pakka rule**
1. Rule sirf band candle dekhe
2. Swing 5 candle baad hi pakka (S01)
3. Test: chart kaato, natija wahi rahe

**Kaise use karein:** Hamare har rule par ye test chalta hai.

**Kab dhokha deta hai:** Repaint karne wale indicator yahin pakde jaate hain.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** hamare apne test aur T01 ke rules

---

## Y05 · Nakli se tulna
**Kya hai:** Rule jeeta, ya bazaar hi chadh raha tha?

**Pakka rule**
1. Wahi trade bina rule ke bhi karo
2. Farq hi rule ki asli kamai hai

**Kaise use karein:** FVG 78 % baar lauta, nakli zone bhi 78 %.

**Kab dhokha deta hai:** Sirf jeet % dekhna.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: resampling tests](https://www.luxalgo.com/library/concept/resampling-tests/)

---

## Y06 · Fees aur slippage pehle
**Kya hai:** Kharch ke baad hi kamai ginno.

**Pakka rule**
1. Aana-jaana 0.10 % (futures), 0.20 % (spot)
2. Chhote coin par slippage alag

**Kaise use karein:** R06.

**Kab dhokha deta hai:** Zyada tar rule yahin marte hain.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** hamare apne test aur T01 ke rules

---

## Y07 · Mare hue coin
**Kya hai:** Aaj ki list me sirf zinda coin hain.

**Pakka rule**
1. Purane test me delist hue coin bhi hone chahiye
2. Na hon to natija asli se achha dikhega

**Kaise use karein:** Hamare test ki kami, har report me likhi hai.

**Kab dhokha deta hai:** "Ye rule har coin par chala" sirf bache hue par.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** hamare apne test aur T01 ke rules

---

## Y08 · Kitne trade kaafi
**Kya hai:** 10 trade se kuch pata nahi chalta.

**Pakka rule**
1. Kam se kam 100, behtar 200
2. Alag-alag samay ke
3. Ek saath 50 coin ek hi din = ek hi misaal

**Kaise use karein:** Exam me 200 se kam = "too few".

**Kab dhokha deta hai:** Lagataar 7 jeet sikke se bhi aati hai.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** hamare apne test aur T01 ke rules

---

## Y09 · Machine learning
**Kya hai:** Computer khud rule dhundhe.

**Pakka rule**
1. Neural net, random forest, kNN, regime (HMM, k-means)
2. Wahi Y01 se Y08 un par bhi

**Kaise use karein:** Boom detector me try kiya: anjaan coin par fail.

**Kab dhokha deta hai:** Jitna bada model, utna aasaan ratna.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: neural networks](https://www.luxalgo.com/library/concept/neural-networks/), [LuxAlgo Library: knn analog forecasting](https://www.luxalgo.com/library/concept/knn-analog-forecasting/), [LuxAlgo Library: hidden markov markov switching regimes](https://www.luxalgo.com/library/concept/hidden-markov-markov-switching-regimes/), [LuxAlgo Library: k means regime clustering](https://www.luxalgo.com/library/concept/k-means-regime-clustering/)

---

## Y10 · Reinforcement learning
**Kya hai:** Bot khud galti se seekhe.

**Pakka rule**
1. Bot trade kare, inaam mile, seekhe
2. Nakli bazaar chahiye jo asli jaisa ho

**Kaise use karein:** T04 arena isi soch ka chhota roop hai.

**Kab dhokha deta hai:** Bot bazaar nahi, simulator ki kamzori seekh leta hai. T04 me aise bot pakde gaye the.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: reinforcement learning policies](https://www.luxalgo.com/library/concept/reinforcement-learning-policies/)
