# 16 · Harmonic patterns, pivots aur Gann

Harmonic = 5 mod, jinke beech ke fibonacci ratio tay hain. Code me har ratio par ±5 % ki chhoot hai (maine chuni). Aakhri mod D pakka hone (5 candle baad) par hi rule bolta hai. Itne ratio hain ki koi na koi hamesha mil jaata hai, isliye STATUS dekhe bina bharosa mat karo.

---

## H01 · AB=CD
**Kya hai:** Do barabar chaal, beech me pullback.

**Pakka rule**
1. C, AB ka 0.618 se 0.786 wapas
2. CD, AB ke barabar (±8 %)
3. C, A ke paar na jaaye
4. D par ulti taraf ishara

**Kaise use karein:** Sab harmonic ki neev.

**Kab dhokha deta hai:** Tez trend me CD ruk kar nahi, daud kar nikalta hai.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: abcd](https://www.luxalgo.com/library/concept/abcd/)

---

## H02 · Gartley
**Kya hai:** Trend ke andar gehra pullback.

**Pakka rule**
1. B = XA ka 0.618
2. C = AB ka 0.382 se 0.886, A ke andar
3. D = XA ka 0.786
4. D par X se A ki taraf ishara

**Kaise use karein:** Stop X ke peeche, target C phir A.

**Kab dhokha deta hai:** X toota to pattern khatam, der mat karo.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: gartley](https://www.luxalgo.com/library/concept/gartley/)

---

## H03 · Bat
**Kya hai:** Gartley se halka B, gehra D.

**Pakka rule**
1. B = XA ka 0.382 se 0.50
2. C = AB ka 0.382 se 0.886
3. D = XA ka 0.886

**Kaise use karein:** Stop X ke theek peeche, isliye risk chhota.

**Kab dhokha deta hai:** X ke itne paas ki liquidity sweep (L03) stop kha jaata hai.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: bat](https://www.luxalgo.com/library/concept/bat/)

---

## H04 · Butterfly
**Kya hai:** D, X ke bahar.

**Pakka rule**
1. B = XA ka 0.786
2. C = AB ka 0.382 se 0.886
3. D = XA ka 1.27 (±0.08)

**Kaise use karein:** Naye high ya low par ulta trade.

**Kab dhokha deta hai:** Trend ke khilaf hai.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: butterfly](https://www.luxalgo.com/library/concept/butterfly/)

---

## H05 · Crab aur Deep Crab
**Kya hai:** D bahut door.

**Pakka rule**
1. Crab: B = XA ka 0.382 se 0.618. Deep: B = 0.886
2. C = AB ka 0.382 se 0.886
3. D = XA ka 1.618 (±0.1)

**Kaise use karein:** Sabse door wala, sabse kam milne wala.

**Kab dhokha deta hai:** 1.618 ke baad 2.618 bhi ho sakta hai.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: crab](https://www.luxalgo.com/library/concept/crab/)

---

## H06 · Shark
**Kya hai:** B, X ke bahar jaata hai.

**Pakka rule**
1. B = XA ka 1.13 se 1.618
2. Aakhri leg = AB ka 1.618 se 2.24
3. Ant 0X ke 0.886 se 1.13 par

**Kaise use karein:** H08 (5-0) ki shuruaat bhi ho sakta hai.

**Kab dhokha deta hai:** Naam ke akshar har website par alag hain.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: shark](https://www.luxalgo.com/library/concept/shark/)

---

## H07 · Cypher
**Kya hai:** C, A ke bahar.

**Pakka rule**
1. B = XA ka 0.382 se 0.618
2. C = XA ka 1.272 se 1.414, A ke paar
3. D = **XC** ka 0.786

**Kaise use karein:** Stop X ke peeche.

**Kab dhokha deta hai:** D ko XA se naapna aam galti hai, XC se naapo.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: cypher](https://www.luxalgo.com/library/concept/cypher/)

---

## H08 · 5-0
**Kya hai:** Shark ke baad ka pullback.

**Pakka rule**
1. B = XA ka 1.13 se 1.618
2. C = AB ka 1.618 se 2.24
3. D = BC ka 0.50

**Kaise use karein:** Naye trend me pehla pullback.

**Kab dhokha deta hai:** Sirf ek ratio D ko tay karta hai, isliye kamzor.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: 5 0](https://www.luxalgo.com/library/concept/5-0/)

---

## H09 · Three drives
**Kya hai:** Teen barabar dhakke.

**Pakka rule**
1. Har pullback pichle dhakke ka 0.618 se 0.786 (±0.1)
2. Har dhakka pullback ka 1.27 se 1.618
3. Teesra dhakka pura = ulti taraf

**Kaise use karein:** W05 ka naap wala roop.

**Kab dhokha deta hai:** Itna barabar chart bahut kam milta hai.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: three drives](https://www.luxalgo.com/library/concept/three-drives/)

---

## H10 · PRZ
**Kya hai:** Jahan 2-3 ratio ek jagah milte hain.

**Pakka rule**
1. Pattern ka D level + BC ka extension + AB=CD ka level
2. Teeno ke beech ki patti = PRZ
3. Pehli candle patti me ghus kar wapas close kare = pakka

**Kaise use karein:** D ko ek line nahi, patti maano.

**Kab dhokha deta hai:** Patti jitni choudi, utni bekaar.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: potential reversal zone](https://www.luxalgo.com/library/concept/potential-reversal-zone/), [LuxAlgo Library: prz execution](https://www.luxalgo.com/library/concept/prz-execution/)

---

## H11 · Nen Star, White/Black Swan, RSI BAMM
**Kya hai:** Kam mashhoor harmonic.

**Pakka rule**
1. Har lekhak ke ratio alag hain
2. Ek source pakdo, use badlo mat

**Kaise use karein:** Padhne ke liye.

**Kab dhokha deta hai:** **Code nahi kiya:** definition par log sehmat nahi, to test ka koi matlab nahi.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: exotic harmonics](https://www.luxalgo.com/library/concept/exotic-harmonics/), [LuxAlgo Library: rsi bamm](https://www.luxalgo.com/library/concept/rsi-bamm/)

---

## G01 · Floor pivot
**Kya hai:** Kal ke high, low, close se aaj ke level.

**Pakka rule**
1. P = (H + L + C) / 3
2. R1 = 2P - L, S1 = 2P - H, R2 = P + (H - L), S2 = P - (H - L)
3. Wick S1 ke neeche, close upar = bullish. R1 par ulta = bearish

**Kaise use karein:** Din ke target aur palatne ki jagah.

**Kab dhokha deta hai:** Trend wale din seedha R3 tak jaata hai.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: floor pivots](https://www.luxalgo.com/library/concept/floor-pivots/)

---

## G02 · Camarilla ulta (H3 / L3)
**Kya hai:** Kinare se wapasi.

**Pakka rule**
1. H3/L3 = close ± (H - L) × 1.1 / 4
2. Wick L3 ke neeche, close upar = bullish
3. H3 par ulta = bearish

**Kaise use karein:** Range wale din.

**Kab dhokha deta hai:** Trend wale din G03 dekho.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: camarilla](https://www.luxalgo.com/library/concept/camarilla/)

---

## G03 · Camarilla breakout (H4 / L4)
**Kya hai:** Bada kinara tootna.

**Pakka rule**
1. H4/L4 = close ± (H - L) × 1.1 / 2
2. Close H4 ke upar = bullish, L4 ke neeche = bearish

**Kaise use karein:** Trend wale din.

**Kab dhokha deta hai:** Pehle ghante me mat lo.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: camarilla](https://www.luxalgo.com/library/concept/camarilla/)

---

## G04 · Woodie pivot
**Kya hai:** Close ko dugna vazan.

**Pakka rule**
1. P = (H + L + 2C) / 4
2. Price upar = up, neeche = down

**Kaise use karein:** Din ka jhukav.

**Kab dhokha deta hai:** G01 se bahut thoda alag.

**026 me:** Code bana hai (lagataar ek taraf batata hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: woodie pivots](https://www.luxalgo.com/library/concept/woodie-pivots/)

---

## G05 · Fibonacci pivot
**Kya hai:** P se fibonacci doori par level.

**Pakka rule**
1. P ± 0.382, 0.618, 1.0 × (H - L)
2. S2 (0.618) par wick aur wapas close = bullish, R2 par ulta

**Kaise use karein:** Din ke andar palatna.

**Kab dhokha deta hai:** Teen tarah ke pivot saath lagao to har jagah line hogi.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: fibonacci pivots](https://www.luxalgo.com/library/concept/fibonacci-pivots/)

---

## G06 · CPR (Central Pivot Range)
**Kya hai:** Pivot ki patti: India me bahut mashhoor.

**Pakka rule**
1. P = (H + L + C) / 3, BC = (H + L) / 2, TC = 2P - BC
2. Close patti ke upar = up, neeche = down
3. Patti patli = trend wala din aa sakta hai, choudi = range

**Kaise use karein:** Subah patti ki chaudai dekho.

**Kab dhokha deta hai:** Nifty ke liye mashhoor, crypto 24 ghante chalta hai.

**026 me:** Code bana hai (lagataar ek taraf batata hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: central pivot range](https://www.luxalgo.com/library/concept/central-pivot-range/)

---

## G07 · Gann fan aur 1x1 angle
**Kya hai:** Ek candle me ek "unit" price.

**Pakka rule**
1. Bade low se line, dhaal = 1 unit per candle
2. 1x2, 2x1 adi upar neeche

**Kaise use karein:** Padhne ke liye.

**Kab dhokha deta hai:** **Code nahi kiya:** unit kya ho, ye marzi ka hai. Unit badlo to rule kuch bhi bolta hai.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: gann fan and angles](https://www.luxalgo.com/library/concept/gann-fan-and-angles/), [LuxAlgo Library: gann method](https://www.luxalgo.com/library/concept/gann-method/)

---

## G08 · Square of 9
**Kya hai:** Price ke square root me 0.25, 0.5, 1, 2 jodo.

**Pakka rule**
1. √price lo
2. 0.25 (45°), 0.5 (90°), 1 (180°), 2 (360°) jodo ya ghatao
3. Wapas square karo = level

**Kaise use karein:** Level ki line ki tarah.

**Kab dhokha deta hai:** **Code nahi kiya:** koi pakka karan ya saboot nahi mila.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: gann square of 9 levels](https://www.luxalgo.com/library/concept/gann-square-of-9-levels/)

---

## G09 · Murrey math
**Kya hai:** Price ko 8 hisson me baanto.

**Pakka rule**
1. Ek frame ka high-low, 8 barabar hisse
2. 0/8 aur 8/8 bade level, 4/8 beech

**Kaise use karein:** Line ki tarah.

**Kab dhokha deta hai:** **Code nahi kiya:** frame chunna marzi ka hai.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: murrey math levels](https://www.luxalgo.com/library/concept/murrey-math-levels/)

---

## G10 · DiNapoli level
**Kya hai:** 38.2 aur 61.8 % pullback, aur A-B-C se target.

**Pakka rule**
1. Target: COP = C + 0.618 × (B - A), OP = C + (B - A), XOP = C + 1.618 × (B - A)

**Kaise use karein:** Target ke liye V08 ke saath.

**Kab dhokha deta hai:** V07 aur V08 yahi karte hain, isliye alag code nahi.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: dinapoli levels](https://www.luxalgo.com/library/concept/dinapoli-levels/)
