# 01 · Market structure (chart ka dhaancha)

Sabse pehle ye seekho. Liquidity, zones aur setups sab isi par khade hain.
Shabd: **ATR** = pichli 14 candles ka average size. **Close** = candle band hone ka price. Har rule sirf **band ho chuki** candle par chalta hai.

---

## S01 · Swing high aur swing low
**Kya hai:** Chart ka mod. Jahan price upar jaakar ruka (swing high) ya neeche jaakar ruka (swing low).

**Pakka rule**
1. Swing high: candle ka high apne pehle ki 5 candles ke high se upar ho, aur baad ki 5 candles me se koi use paar na kare.
2. Swing low: iska ulta.
3. Swing 5 candle **baad** pakka hota hai. Usse pehle use "swing" mat bolo.

**Kaise use karein:** Baaki sab rules (trend, liquidity, stop) isi point se naape jaate hain.

**Kab dhokha deta hai:** Log chart dekh kar bolte hain "yahin se palat gaya", par us waqt kisi ko pata nahi tha. 5 candle ki deri asli hai.

**026 me:** Chalta hai (A009, `swings`).
**Source:** [LuxAlgo Library: swing high/low](https://www.luxalgo.com/library/concept/swing-high-low/)

---

## S02 · HH, HL, LH, LL
**Kya hai:** Har naye swing ka naam, pichle swing se tulna karke.

**Pakka rule**
1. HH (higher high): naya swing high pichle swing high se upar.
2. LH (lower high): naya swing high pichle se neeche.
3. HL (higher low): naya swing low pichle swing low se upar.
4. LL (lower low): naya swing low pichle se neeche.

**Kaise use karein:** HH + HL aa rahe hain to khareedar haavi. LH + LL aa rahe hain to bechne wale haavi.

**Kab dhokha deta hai:** Range me ye naam har thodi der me badalte hain. Akele ek HH ka koi matlab nahi.

**026 me:** Chalta hai (A009, chart par naam likhe aate hain). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: swing high/low](https://www.luxalgo.com/library/concept/swing-high-low/)

---

## S03 · Trend
**Kya hai:** Bazaar kis taraf ja raha hai.

**Pakka rule**
1. Up: aakhri 2 swing high badhte hue **aur** aakhri 2 swing low badhte hue.
2. Down: dono ghatte hue.
3. Baaki sab sideways.

**Kaise use karein:** Up trend me sirf long dhundo, down me sirf short, sideways me range ke kinare.

**Kab dhokha deta hai:** Trend ka pata hamesha der se chalta hai, kyunki swing 5 candle baad pakka hota hai.

**026 me:** Chalta hai (A009). Test: gap ko trend ke saath ya khilaf lene se koi pakka fark nahi mila (`research/fvg/REPORT.md`). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: break of structure](https://www.luxalgo.com/library/concept/break-of-structure/)

---

## S04 · BOS (Break of Structure): trend jaari
**Kya hai:** Trend ki hi taraf pichla swing toot gaya. Matlab trend abhi zinda hai.

**Pakka rule**
1. Trend up ho (S03).
2. Candle pichle pakke swing high ke upar **close** ho. Sirf wick ho to BOS nahi, wo sweep ho sakta hai (L03).
3. Ek level ek hi baar tootta hai.
4. Down trend me ulta: pichle swing low ke neeche close.

**Kaise use karein:** BOS par seedha mat kudo. Wapas aane (pullback) ka intezaar karo, phir entry (M02).

**Kab dhokha deta hai:** Hamare test me lagbhag aadhe breakout 1 ATR aage jaane se pehle hi wapas andar close ho gaye.

**026 me:** Chalta hai (A009, chart par "BO" line). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: break of structure](https://www.luxalgo.com/library/concept/break-of-structure/)

---

## S05 · CHoCH / MSS (Change of Character): trend palatne ka pehla ishara
**Kya hai:** Trend ke **khilaf** pehla swing tootna.

**Pakka rule**
1. Trend up ho.
2. Wo swing low dekho jisse aakhri HH bana tha (protected low).
3. Candle uske neeche **close** ho to bearish CHoCH.
4. Down trend me ulta: aakhri LL banane wale swing high ke upar close.
5. **MSS** = wahi cheez, par tez candle (Z01 displacement) ke saath aur sweep (L03) ke turant baad. Ye zyada majboot mani jaati hai.

**Kaise use karein:** Pehle se long ho to stop kasna ya nikalna. Naye short ke liye akela CHoCH kaafi nahi, M01 dekho.

**Kab dhokha deta hai:** Achhe trend bhi gehre pullback me ek chhota low tod kar wapas chal dete hain. Isliye ye chetavni hai, entry nahi.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: change of character](https://www.luxalgo.com/library/concept/change-of-character/)

---

## S06 · Internal aur external structure
**Kya hai:** Bade swing (external) aur unke beech ke chhote swing (internal).

**Pakka rule**
1. External swing: dono taraf 20 candles wala swing.
2. Internal swing: dono taraf 5 candles wala swing jo do external swing ke beech ho.
3. External ka tootna bada event, internal ka tootna chhota event.

**Kaise use karein:** Disha external se lo, entry ka time internal se.

**Kab dhokha deta hai:** Chhote internal CHoCH ko bada reversal samajh lena sabse aam galti hai.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: internal vs external structure](https://www.luxalgo.com/library/concept/internal-vs-external-structure/)

---

## S07 · Strong aur weak swing
**Kya hai:** Kaunsa high/low bachega aur kaunsa tootne layak hai.

**Pakka rule**
1. Strong low: wo swing low jisse nikal kar price ne pichla high toda (BOS diya).
2. Weak high: up trend ka wo high jo naya high nahi bana paya.
3. Har naye BOS ya CHoCH ke baad dobara naam do.

**Kaise use karein:** Stop strong swing ke peeche, target weak swing par.

**Kab dhokha deta hai:** "Strong" ka matlab "tootega nahi" bilkul nahi hai.

**026 me:** Banana hai.
**Source:** [LuxAlgo Library: strong vs weak swings](https://www.luxalgo.com/library/concept/strong-vs-weak-swings/)

---

## S08 · Range (sideways)
**Kya hai:** Price ek dabbe me upar-neeche ghoom raha hai.

**Pakka rule**
1. Kam se kam 2 swing high ek hi zone me (aapas me 0.5 ATR ke andar).
2. Kam se kam 2 swing low ek hi zone me.
3. Dabbe ki unchai kam se kam 3 ATR ho, warna fees kha jaayegi.
4. Beech ki line = 50 %.

**Kaise use karein:** Kinaron par kaam karo. Beech me trade mat lo.

**Kab dhokha deta hai:** Range hamesha tootti hai. Jitni baar kinara chhua, utna kamzor.

**026 me:** Code bana hai (sirf halat batata hai, disha nahi). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: trading range](https://www.luxalgo.com/library/concept/trading-range/)

---

## S09 · False breakout / deviation (jhootha breakout)
**Kya hai:** Price range ya level ke bahar gaya, ruka nahi, wapas andar aa gaya.

**Pakka rule**
1. Candle level ke bahar **close** hui.
2. Agli 5 candles me koi candle wapas andar close ho gayi.
3. Bahar ka sabse door ka point = galat sabit hone ki jagah (stop).

**Kaise use karein:** Wapas andar close hone par ulti taraf. Pehla target range ka 50 %, doosra dusra kinara.

**Kab dhokha deta hai:** Kabhi price andar aakar phir se bahar nikal jaata hai aur asli breakout ban jaata hai.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md). Naapa gaya hai: lagbhag aadhe breakout fail hote hain.
**Source:** [LuxAlgo Library: false breakout](https://www.luxalgo.com/library/concept/false-breakout/), [deviation](https://www.luxalgo.com/library/concept/deviation-above-below-range/)

---

## S10 · Breakout ke baad retest
**Kya hai:** Level toota, price wapas us level ko chhoone aaya, aur wahan se aage badha.

**Pakka rule**
1. Level ke bahar candle close (S04).
2. Agli 20 candles me price level ke 0.25 ATR ke andar wapas aaye.
3. Koi candle level ke galat taraf close na ho.
4. Phir ek candle breakout ki disha me close ho = retest pakka.

**Kaise use karein:** Entry rule 4 par, stop level ke 0.5 ATR peeche.

**Kab dhokha deta hai:** Hamare test me 15m par toota hua level retest me sirf **30 %** baar tika, 70 % baar phir toot gaya (nakli level 27 %). Fayda hai par bahut chhota.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md). Naapa gaya hai (`research/fvg/REPORT.md`).
**Source:** [LuxAlgo Library: breakout-pullback-continuation](https://www.luxalgo.com/library/concept/breakout-pullback-continuation/)

---

## S11 · 1-2-3 reversal
**Kya hai:** Trend palatne ka purana aur saaf pattern.

**Pakka rule (neeche se upar)**
1. Point 1: girawat ka sabse neeche ka swing low.
2. Point 2: uske baad ka pehla swing high.
3. Point 3: wapas gira, par point 1 ke **upar** ruka (HL).
4. Candle point 2 ke upar close = pattern poora. Point 1 toota to pattern radd.

**Kaise use karein:** Entry rule 4 par, stop point 3 ke neeche, target point 1 se 2 ki doori jitna upar.

**Kab dhokha deta hai:** Range me ye pattern baar baar banta hai aur fail hota hai. Pehle asli trend hona chahiye.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: 1-2-3 reversal](https://www.luxalgo.com/library/concept/1-2-3-reversal/)

---

## S12 · Bade timeframe se chhote par (top-down)
**Kya hai:** Pehle bada chart, phir chhota.

**Pakka rule**
1. Disha: 1d ya 4h ka trend (S03).
2. Jagah: 1h par level ya zone.
3. Entry ka time: 15m.
4. Teeno alag bolein to trade nahi.

**Kaise use karein:** Har setup se pehle ye 4 line check karo.

**Kab dhokha deta hai:** Itne timeframe dekhoge to koi na koi aapki marzi ka bolega. Isliye teeno timeframe pehle se tay rakho.

**026 me:** Code bana hai (lagataar ek taraf batata hai). Exam ka natija: [STATUS.md](STATUS.md). 15m se chhota timeframe aapke apne rule me mana hai.
**Source:** [LuxAlgo Library: top-down analysis](https://www.luxalgo.com/library/concept/top-down-analysis/)

---

## S13 · Williams fractal tootna
**Kya hai:** Sirf 2 candle wala chhota swing.

**Pakka rule**
1. Candle ka high apne 2 pehle aur 2 baad wali se upar = up fractal
2. Uske upar pehla close = bullish, down fractal ke neeche = bearish

**Kaise use karein:** Jaldi entry.

**Kab dhokha deta hai:** S01 se 2.5 guna zyada signal, utna hi zyada shor.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: williams fractal](https://www.luxalgo.com/library/concept/williams-fractal/)

---

## S14 · Measured move
**Kya hai:** Pullback ke baad doosri chaal pehli jitni.

**Pakka rule**
1. Pehli chaal, phir uska 1/3 se 2/3 pullback
2. Pehli chaal ke sire ke paar close = ishara
3. Target = pullback ke ant se pehli chaal jitna

**Kaise use karein:** Target tay karne ka sabse aasaan tareeka.

**Kab dhokha deta hai:** Doosri chaal aksar pehli se chhoti hoti hai.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: measured move](https://www.luxalgo.com/library/concept/measured-move/)

---

## S15 · Level ki taraf sikudna
**Kya hai:** Har dhakka chhota, level ke theek neeche jama.

**Pakka rule**
1. Level par 2 ya zyada touch
2. Har pullback pichle se chhota
3. Level ke paar close

**Kaise use karein:** P05 (ascending triangle) isi ka pakka naap hai.

**Kab dhokha deta hai:** Alag code nahi.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: compression into level](https://www.luxalgo.com/library/concept/compression-into-level/)

---

## S16 · H2 / L2 (Al Brooks)
**Kya hai:** Pullback me doosri koshish.

**Pakka rule**
1. Close EMA20 ke upar
2. Pullback: candle ka high pichle se neeche
3. Pehli baar high pichle se upar = H1, dobara pullback ke baad doosri baar = H2 = bullish
4. Neeche ulta L2 = bearish

**Kaise use karein:** Trend me sabse mashhoor price action entry.

**Kab dhokha deta hai:** Range me H1-H2 ginna bekaar.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: bar counting h1 h2](https://www.luxalgo.com/library/concept/bar-counting-h1-h2/)

---

## S17 · Livermore pivotal point
**Kya hai:** Bada swing volume ke saath toota.

**Pakka rule**
1. 20-20 candle wala bada swing (S06)
2. Uske paar pehla close
3. RVOL 1.5 ya zyada

**Kaise use karein:** Toote bina kabhi mat ghuso, yahi uska rule tha.

**Kab dhokha deta hai:** Bade swing kam hote hain, isliye sabr chahiye.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: livermore pivotal point](https://www.luxalgo.com/library/concept/livermore-pivotal-point/)

---

## S18 · Parabolic chaal
**Kya hai:** Price apne average se bahut door bhaag gaya.

**Pakka rule**
1. Close SMA50 se 6 ATR ya zyada door
2. = naya trade mat lo

**Kaise use karein:** Chetavni: peeche mat bhaago.

**Kab dhokha deta hai:** Isme ulta trade lena sabse mehngi galti hai.

**026 me:** Code bana hai (sirf halat batata hai, disha nahi). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: parabolic phase](https://www.luxalgo.com/library/concept/parabolic-phase/)
