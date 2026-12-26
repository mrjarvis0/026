# 17 · Statistics aur samay

N wale rule ganit se bolte hain, D wale ghadi aur calendar se. Calendar ke rule sabse khatarnaak hain: 365 din aur 24 ghante me kuch na kuch hamesha "achha" nikal aata hai, sirf kismat se.

---

## N01 · Z-score
**Kya hai:** Price apne aam se kitne standard deviation door.

**Pakka rule**
1. (close - SMA100) / 100 candle ka standard deviation
2. -2.5 ke neeche se wapas = bullish
3. +2.5 ke upar se wapas = bearish

**Kaise use karein:** Range me wapasi.

**Kab dhokha deta hai:** Crypto me 5 SD ki chaal bhi hoti hai, kitaab ke hisaab se 1 crore saal me ek baar.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: z score](https://www.luxalgo.com/library/concept/z-score/)

---

## N02 · Sabse badi chaal ka darja
**Kya hai:** Aaj ki candle 250 me sabse buri ya sabse achhi 1 % me.

**Pakka rule**
1. % badlav ka 250 candle me darja
2. Neeche ke 1 % me = bullish (wapasi ki ummeed)
3. Upar ke 1 % me = bearish

**Kaise use karein:** Zyada ho gaya, ab lautega.

**Kab dhokha deta hai:** Girawat aur girawat laa sakti hai. Dump kharidne ke 96 rule me se 0 pass hue the (P16).

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: percentile rank](https://www.luxalgo.com/library/concept/percentile-rank/)

---

## N03 · Lagataar 5 candle
**Kya hai:** 5 band candle ek hi taraf.

**Pakka rule**
1. 5 lagataar laal close = bullish
2. 5 lagataar hari = bearish

**Kaise use karein:** "Itna gir liya, ab chadhega" ko naapne ke liye.

**Kab dhokha deta hai:** Sikke ki yaad-daasht nahi hoti. Isko judne ka mann gambler's fallacy hai.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: streak analysis](https://www.luxalgo.com/library/concept/streak-analysis/)

---

## N04 · Autocorrelation
**Kya hai:** Kal ki chaal aaj ko kheenchti hai ya nahi.

**Pakka rule**
1. Pichle 100 % badlav ka apne se ek candle pehle wale se rishta
2. +0.2 se zyada = chaal jaari, jis taraf aakhri candle
3. -0.2 se kam = chaal palat-ti hai, ulti taraf

**Kaise use karein:** Trend rule chalayein ya wapasi wale.

**Kab dhokha deta hai:** 100 candle me 0.2 sirf kismat se bhi aa jaata hai.

**026 me:** Code bana hai (lagataar ek taraf batata hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: autocorrelation](https://www.luxalgo.com/library/concept/autocorrelation/)

---

## N05 · Hurst / variance ratio
**Kya hai:** Bazaar abhi trend wala hai ya wapasi wala.

**Pakka rule**
1. 10 candle ki chaal ka variance / (10 × 1 candle ka variance), 200 candle par
2. 1.2 se upar = chaal jaari rehti hai
3. 0.8 se neeche = lautti hai

**Kaise use karein:** Chhanni. Disha nahi deta.

**Kab dhokha deta hai:** Purana naap, kal badal sakta hai.

**026 me:** Code bana hai (sirf halat batata hai, disha nahi). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: hurst exponent](https://www.luxalgo.com/library/concept/hurst-exponent/), [LuxAlgo Library: stationarity and efficiency tests](https://www.luxalgo.com/library/concept/stationarity-and-efficiency-tests/)

---

## N06 · Change point (CUSUM)
**Kya hai:** Bazaar ka mizaaj badla.

**Pakka rule**
1. Har % badlav ko pichle 200 ke hisaab se naapo
2. 0.5 se upar ka hissa jodte jao, 0 se neeche mat jaane do
3. Jod 8 paar = badlav, usi taraf

**Kaise use karein:** Purana rule band karne ka ishara.

**Kab dhokha deta hai:** Der se bolta hai, par saaf.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: change point detection](https://www.luxalgo.com/library/concept/change-point-detection/)

---

## N07 · BTC se rishta (correlation)
**Kya hai:** Coin khud chal raha hai ya BTC ke peeche.

**Pakka rule**
1. 100 candle ke % badlav ka BTC se rishta
2. 0.7 se upar = ye asal me BTC ka hi trade hai

**Kaise use karein:** R13: aise 3 coin = ek hi trade.

**Kab dhokha deta hai:** Girawat me sab 1 ke paas pahunch jaate hain.

**026 me:** Code bana hai (sirf halat batata hai, disha nahi). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: correlation](https://www.luxalgo.com/library/concept/correlation/)

---

## N08 · Beta
**Kya hai:** BTC 1 % hile to coin kitna.

**Pakka rule**
1. Rishta × (coin ki hulchul / BTC ki hulchul)
2. Beta 2 = BTC se dugna

**Kaise use karein:** Size chhota karne ke liye.

**Kab dhokha deta hai:** Beta badalta rehta hai.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: beta](https://www.luxalgo.com/library/concept/beta/)

---

## N09 · BTC pehle, coin baad me
**Kya hai:** BTC chal gaya, juda hua coin abhi ruka hai.

**Pakka rule**
1. Rishta 0.6 ya zyada
2. BTC 3 candle me aam se 2 guna chala
3. Coin ne apne hisse ka 25 % se kam kiya
4. = BTC ki taraf ishara

**Kaise use karein:** Peeche reh gaye coin me ghusna.

**Kab dhokha deta hai:** Aksar coin isliye ruka hai kyunki uski apni buri khabar hai. Bots ye second me karte hain.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: lead lag detection](https://www.luxalgo.com/library/concept/lead-lag-detection/), [LuxAlgo Library: lead lag instrument triggers](https://www.luxalgo.com/library/concept/lead-lag-instrument-triggers/)

---

## N10 · Jodi ka trade (pairs, cointegration)
**Kya hai:** Do coin saath chalte hain, fark badhe to ek lo ek becho.

**Pakka rule**
1. Hedge ratio nikaalo
2. Fark stationary hai ye test se pakka karo (ADF)
3. Fark 2 SD door ho to trade, 0 par bahar

**Kaise use karein:** Bazaar ki disha se azaad.

**Kab dhokha deta hai:** **Code nahi kiya:** do taraf ke order chahiye. Crypto me jodi achanak toot jaati hai.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: cointegration](https://www.luxalgo.com/library/concept/cointegration/), [LuxAlgo Library: pairs trading stack](https://www.luxalgo.com/library/concept/pairs-trading-stack/)

---

## N11 · Outlier candle
**Kya hai:** Aam se 4 guna bahar wali chaal.

**Pakka rule**
1. % badlav pichli 100 ki hulchul ka 4 guna
2. Us candle par koi indicator bharosemand nahi

**Kaise use karein:** Ruko, 20 candle baad dekho.

**Kab dhokha deta hai:** Disha nahi batata.

**026 me:** Code bana hai (sirf halat batata hai, disha nahi). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: outlier detection](https://www.luxalgo.com/library/concept/outlier-detection/)

---

## N12 · Moti poonch (fat tails)
**Kya hai:** Badi girawat kitaab se bahut zyada baar aati hai.

**Pakka rule**
1. % badlav ka kurtosis 3 se bahut zyada
2. Isliye "ye ho hi nahi sakta" mat maano

**Kaise use karein:** Isi wajah se R01 1 % hai aur leverage kam.

**Kab dhokha deta hai:** Ye rule hai, signal nahi.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: distribution moments](https://www.luxalgo.com/library/concept/distribution-moments/)

---

## N13 · Saaf seedhi chaal (R²)
**Kya hai:** Price seedhi line par chal raha hai.

**Pakka rule**
1. 50 close par line lagao
2. R² 0.7 ya zyada aur dhaal upar = up, neeche = down

**Kaise use karein:** Trend ki safai ka naap.

**Kab dhokha deta hai:** Sabse saaf tab dikhta hai jab chaal khatam hone wali ho.

**026 me:** Code bana hai (lagataar ek taraf batata hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: linear regression](https://www.luxalgo.com/library/concept/linear-regression/)

---

## N14 · Monte Carlo aur probability cone
**Kya hai:** Kal ka price kis daayre me hoga.

**Pakka rule**
1. Hulchul × √samay = daayra
2. 68 % baar 1 guna ke andar, 95 % baar 2 guna ke andar (kitaab me)
3. Trades ko hazaar baar ulat-palat kar dekho sabse buri girawat kitni ho sakti thi

**Kaise use karein:** Stop, target aur wallet ka risk. Trade test tab me odds isi soch se hain.

**Kab dhokha deta hai:** Moti poonch (N12) ki wajah se asli daayra bada hai.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: monte carlo price paths](https://www.luxalgo.com/library/concept/monte-carlo-price-paths/), [LuxAlgo Library: probability cones](https://www.luxalgo.com/library/concept/probability-cones/)

---

## N15 · Entropy, Kalman, wavelet, FFT, Ehlers filter
**Kya hai:** Signal ko shor se alag karne ka bhaari ganit.

**Pakka rule**
1. Ye rule nahi, auzaar hain
2. Inse koi seedha "kharido" nahi nikalta

**Kaise use karein:** Padhne ke liye.

**Kab dhokha deta hai:** **Code nahi kiya:** jitne zyada knob, utna aasaan khud ko dhokha dena.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: entropy measures](https://www.luxalgo.com/library/concept/entropy-measures/), [LuxAlgo Library: kalman filter](https://www.luxalgo.com/library/concept/kalman-filter/), [LuxAlgo Library: fft spectral analysis](https://www.luxalgo.com/library/concept/fft-spectral-analysis/), [LuxAlgo Library: dominant cycle measurement](https://www.luxalgo.com/library/concept/dominant-cycle-measurement/)

---

## D01 · Opening range breakout (New York)
**Kya hai:** Din ke sabse vyast ghante ka daayra tootna.

**Pakka rule**
1. 13:00 se 14:00 UTC (18:30-19:30 IST) ka high-low
2. 21:00 UTC tak us ke upar pehla close = bullish
3. Neeche = bearish

**Kaise use karein:** Din ka ek hi trade.

**Kab dhokha deta hai:** Dono taraf jhoothi tooth aam hai.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: opening range and orb](https://www.luxalgo.com/library/concept/opening-range-and-orb/), [LuxAlgo Library: initial balance](https://www.luxalgo.com/library/concept/initial-balance/)

---

## D02 · Hafte ka din
**Kya hai:** Somvar, mangalvar... ka asar.

**Pakka rule**
1. Har din ka average % nikaalo
2. Do alag samay me ek jaisa ho tabhi maano

**Kaise use karein:** Sirf jaankari.

**Kab dhokha deta hai:** 7 din me se ek hamesha sabse achha dikhega. Isliye code nahi, signal nahi.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: day of week effects](https://www.luxalgo.com/library/concept/day-of-week-effects/)

---

## D03 · Mahine ka mod
**Kya hai:** Mahine ka aakhri din aur naye ke pehle 3 din.

**Pakka rule**
1. Mahine ka aakhri din + agle ke 1, 2, 3 = up

**Kaise use karein:** Shares me purana, mashhoor asar.

**Kab dhokha deta hai:** Crypto me wajah (salary, fund ka paisa) kamzor hai.

**026 me:** Code bana hai (lagataar ek taraf batata hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: turn of month effects](https://www.luxalgo.com/library/concept/turn-of-month-effects/)

---

## D04 · Din ka ghanta (21:00 UTC)
**Kya hai:** America ka bazaar band hone ke theek baad.

**Pakka rule**
1. Roz 21:00 UTC (02:30 IST) par bullish

**Kaise use karein:** Kuch purani studies me BTC ka ye ghanta achha tha.

**Kab dhokha deta hai:** Jo asar sabko pata ho wo khatam ho jaata hai.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: intraday time of day effects](https://www.luxalgo.com/library/concept/intraday-time-of-day-effects/), [LuxAlgo Library: overnight vs intraday returns](https://www.luxalgo.com/library/concept/overnight-vs-intraday-returns/)

---

## D05 · Weekend
**Kya hai:** Shaniwar aur ravivar: kam log, kam volume.

**Pakka rule**
1. Shaniwar 05:30 IST se somvar 05:30 IST
2. Breakout par bharosa kam, size chhota

**Kaise use karein:** Chetavni.

**Kab dhokha deta hai:** Badi girawat weekend me bhi aati hai aur tab bachane wale kam hote hain.

**026 me:** Code bana hai (sirf halat batata hai, disha nahi). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: weekend overnight volatility profile](https://www.luxalgo.com/library/concept/weekend-overnight-volatility-profile/)

---

## D06 · Bitcoin halving ka chakkar
**Kya hai:** Har 4 saal me naye BTC aadhe.

**Pakka rule**
1. Halving: 2012, 2016, 2020, April 2024
2. Purani kahani: 12 se 18 mahine baad choti

**Kaise use karein:** Bade samay ka sandarbh.

**Kab dhokha deta hai:** Sirf 4 misaal. 4 baar se koi rule saabit nahi hota, isliye code nahi.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: crypto halving cycle](https://www.luxalgo.com/library/concept/crypto-halving-cycle/)

---

## D07 · Options expiry ka din
**Kya hai:** Mahine ka aakhri shukravar, 13:30 IST.

**Pakka rule**
1. Mahine ke aakhri shukravar ko BTC/ETH ke bade options khatam
2. Us din breakout par bharosa kam

**Kaise use karein:** Chetavni.

**Kab dhokha deta hai:** Price ka "max pain" par chipakna saabit nahi.

**026 me:** Code bana hai (sirf halat batata hai, disha nahi). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: expiration effects](https://www.luxalgo.com/library/concept/expiration-effects/)

---

## D08 · Badi news ke din
**Kya hai:** Fed, CPI, naukri ke aankde.

**Pakka rule**
1. News se 30 minute pehle naya trade nahi (R11)
2. News ke baad pehli candle band hone do

**Kaise use karein:** A006 ka calendar app ke Events me hai, aur Market par badi news se ek din pehle likha aata hai.

**Kab dhokha deta hai:** "Pehli chaal ulti nikalti hai" hamare data me saabit nahi hua: 44 se 52 % baar, yaani sikka uchhalne jaisa (2026-12-26).

**026 me:** T01 me R11 ke saath lagu. Bitcoin ko sach me hilane wali news: Fed 2.9 guna, jobs 2.2, CPI 2.1, PCE 1.7, PPI 1.5 (`research/macro/REPORT.md`).
**Source:** [LuxAlgo Library: macro event days](https://www.luxalgo.com/library/concept/macro-event-days/)

---

## D09 · Mahina aur mausam
**Kya hai:** "September kharab, Uptober achha", Santa rally.

**Pakka rule**
1. Mahine ka purana average
2. Kam se kam 20 saal chahiye

**Kaise use karein:** Sirf jaankari.

**Kab dhokha deta hai:** Crypto ke paas 20 saal hain hi nahi. Code nahi.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: month of year seasonality](https://www.luxalgo.com/library/concept/month-of-year-seasonality/), [LuxAlgo Library: santa claus rally](https://www.luxalgo.com/library/concept/santa-claus-rally/)

---

## D10 · Chaand, grah, Gann ke samay chakkar
**Kya hai:** Aasmaan se tarikh.

**Pakka rule**
1. Purnima, amavasya, anniversary wali tarikh

**Kaise use karein:** Mat use karo.

**Kab dhokha deta hai:** Library khud likhti hai: **koi majboot saboot nahi**. Isliye code nahi.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: astro cycles](https://www.luxalgo.com/library/concept/astro-cycles/), [LuxAlgo Library: gann time cycles anniversaries](https://www.luxalgo.com/library/concept/gann-time-cycles-anniversaries/), [LuxAlgo Library: fixed time cycles](https://www.luxalgo.com/library/concept/fixed-time-cycles/)

---

## D11 · Session ka high/low kab banta hai
**Kya hai:** Din ka high ya low aksar kis ghante me.

**Pakka rule**
1. Har ghante me kitni baar din ka high/low bana, ginno

**Kaise use karein:** Us ghante se pehle stop mat kaso.

**Kab dhokha deta hai:** Ganit ki chaal: random price me bhi din ke pehle aur aakhri ghante me zyada banta hai.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: session high low statistics](https://www.luxalgo.com/library/concept/session-high-low-statistics/)

---

## D12 · ICT macro aur quarterly theory
**Kya hai:** New York ghadi ke 20 minute ke khaas samay.

**Pakka rule**
1. Macro: jaise 9:50-10:10, 10:50-11:10 NY
2. Quarterly: din ko 6-6 ghante ke 4 hisse

**Kaise use karein:** M07 jaisa.

**Kab dhokha deta hai:** 1 minute ka chart chahiye. 15 minute se neeche trade aapka apna rule mana karta hai.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: ict macros](https://www.luxalgo.com/library/concept/ict-macros/), [LuxAlgo Library: quarterly theory](https://www.luxalgo.com/library/concept/quarterly-theory/)
