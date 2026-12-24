# 04 · Levels aur time

---

## V01 · Support aur resistance zone
**Kya hai:** Jahan price pehle bhi kai baar ruka ya palta.

**Pakka rule**
1. Kam se kam 2 alag swing jinka price 0.5 ATR ke andar ho.
2. Zone ka bahar ka kinara = sabse door ki wick. Andar ka kinara = sabse paas ki body.
3. Zone 1 ATR se mota ho to entry ke kaam ka nahi.
4. Do touch ke beech kam se kam 5 candles.

**Kaise use karein:** Zone par pahunchne par V03 se faisla karo.

**Kab dhokha deta hai:** Kisi bhi chart par itne level milte hain ki koi na koi "kaam karta" dikh hi jaata hai.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: S/R zone](https://www.luxalgo.com/library/concept/s-r-zone/)

---

## V02 · Role reversal (resistance ban gaya support)
**Kya hai:** Tootne ke baad level ulta kaam karta hai.

**Pakka rule**
1. Level par pehle 2 ya zyada touch ho chuke hon.
2. Poori body ke saath level ke paar close.
3. Wapas aaye aur galat taraf close na ho.
4. Galat taraf close = false breakout (S09).

**Kaise use karein:** S10 jaisa.

**Kab dhokha deta hai:** Hamare test me 15m par 10 me se sirf 3 baar tika.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: role reversal](https://www.luxalgo.com/library/concept/role-reversal/)

---

## V03 · Level par kya hua, 4 naam
**Kya hai:** Wick ka tootna aur close ka tootna alag cheez hai. Ye rule wahi farq pakka karta hai.

**Pakka rule** (level = 0.1 ATR ki patti)
1. **Rejection:** wick paar, close andar.
2. **Break:** close paar.
3. **Hold:** break ke baad agli 2 candle bhi paar close.
4. **Reclaim:** break ke baad 5 candle me wapas andar close.

**Kaise use karein:** Rejection ya reclaim = ulti disha. Hold = usi disha.

**Kab dhokha deta hai:** Candle band hone se pehle naam mat do. Chalti candle me sab kuch break lagta hai.

**026 me:** Break ka rule chalta hai (A009). Baaki 3 banane hain. Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: level interaction rules](https://www.luxalgo.com/library/concept/level-interaction-rules/)

---

## V04 · Level taaza hai ya ghisa hua
**Kya hai:** Har touch ka hisaab.

**Pakka rule**
1. Naya level = 0 touch.
2. Zone me wick aana = 1 touch. Agla touch tabhi ginno jab 5 candle beet jaayein.
3. S/R zone: 2 se 3 touch sabse achha, 4 ke baad tootne ka khatra.
4. Supply/demand aur order block: sirf 0 se 1 touch.

**Kaise use karein:** Ghise level par palatne ki jagah tootne ka plan rakho.

**Kab dhokha deta hai:** Ginti ka rule badaloge to jawab badal jaayega. Isliye tay rakho.

**026 me:** Banana hai.
**Source:** [LuxAlgo Library: level freshness & decay](https://www.luxalgo.com/library/concept/level-freshness-and-decay/)

---

## V05 · Round number
**Kya hai:** 100000, 5000, 1.00 jaise gol number.

**Pakka rule**
1. Price ke pehle ank ke hisaab se step: price 87,000 ho to 5,000 aur 10,000 ke step. Price 0.42 ho to 0.05 aur 0.10.
2. Chart par sabse paas ke 2 upar, 2 neeche.
3. Kisi aur level ke 0.2 ATR ke andar ho to dono strong.

**Kaise use karein:** Target round number se thoda pehle rakho. Stop theek uske peeche mat rakho.

**Kab dhokha deta hai:** Akela round number kamzor wajah hai.

**026 me:** Banana hai.
**Source:** [LuxAlgo Library: round numbers](https://www.luxalgo.com/library/concept/round-numbers/)

---

## V06 · Monday range
**Kya hai:** Somvar ka high aur low, poore hafte ke liye.

**Pakka rule**
1. Somvar (UTC din) band hone par high, low aur beech mark karo.
2. Ravivar tak chalao, phir hata do.
3. Bahar jaakar andar close = L03 jaisa sweep. Bahar tikna = V03 hold.

**Kaise use karein:** Crypto traders me mashhoor. Sweep ke baad dusre kinare ka target.

**Kab dhokha deta hai:** Trend wale hafte me ek hi taraf nikal jaata hai.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: monday range](https://www.luxalgo.com/library/concept/monday-range/)

---

## V07 · Fibonacci pullback aur golden pocket
**Kya hai:** Leg ka kitna hissa wapas hua.

**Pakka rule**
1. Aakhri saaf leg (swing low se swing high).
2. Line: 0.382, 0.5, 0.618, 0.786. Golden pocket = 0.618 se 0.65.
3. 0.786 ke paar close = pullback ka vichar galat.

**Kaise use karein:** Kisi aur level ke saath mile tabhi.

**Kab dhokha deta hai:** Test: 50-61.8 % band wale gap baaki se behtar nahi nikle.

**026 me:** 50 aur 61.8 aate hain (A009). Baaki aap Draw menu se kheench sakte ho. Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: golden pocket](https://www.luxalgo.com/library/concept/golden-pocket/)

---

## V08 · Fibonacci extension (target)
**Kya hai:** High tootne ke baad kahan tak.

**Pakka rule**
1. Leg ka 100 % (high) toot chuka ho.
2. Target: 1.272, 1.618, 2.0, 2.618.
3. Har target par rukne ke ishare dekho, andha bharosa nahi.

**Kab dhokha deta hai:** Itne saare number hain ki koi na koi price ke paas hoga hi.

**026 me:** Banana hai.
**Source:** [LuxAlgo Library: fib extension](https://www.luxalgo.com/library/concept/fib-extension/)

---

## V09 · Volume profile aur POC
**Kya hai:** Kis price par sabse zyada kharid-bech hui.

**Pakka rule**
1. Ek tay samay (jaise pichla 1 din ya range) ka volume price ke 50 khaano me baanto.
2. POC = sabse zyada volume wala khaana.
3. Value area = POC ke aas-paas ka hissa jisme 70 % volume ho.
4. Naked POC = pichle din ka POC jise abhi tak chhua nahi gaya.

**Kaise use karein:** POC magnet ki tarah, value area ke kinare S/R ki tarah.

**Kab dhokha deta hai:** Candle se banaya profile andaaza hota hai, asli trades se banaya sahi.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: volume profile](https://www.luxalgo.com/library/concept/volume-profile/), [point of control](https://www.luxalgo.com/library/concept/point-of-control/)

---

## V10 · Killzone (kab trade dekhna hai)
**Kya hai:** Din ke wo ghante jab hulchul zyada hoti hai.

**Pakka rule (New York time; bracket me India time, sardi me)**
1. London open: 02:00-05:00 (12:30-15:30).
2. New York subah: 07:00-10:00 (17:30-20:30).
3. London close: 10:00-12:00 (20:30-22:30).
4. New York dopahar: 13:30-16:00 (00:00-02:30).
5. America me garmi ka time hone par India time 1 ghanta pehle.

**Kaise use karein:** Filter: in ghanton ke bahar setup ko kam number do.

**Kab dhokha deta hai:** Koi official list nahi hai, har website ke time thode alag hain.

**026 me:** Code bana hai (sirf halat batata hai, disha nahi). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: killzones](https://www.luxalgo.com/library/concept/killzones/)

---

## V11 · Hafte aur mahine ka open
**Kya hai:** Is hafte aur is mahine wale fayde me hain ya nahi.

**Pakka rule**
1. Somvar 05:30 IST ka open aur mahine ki pehli candle ka open
2. Close dono ke upar = up, dono ke neeche = down

**Kaise use karein:** Bada jhukav ek nazar me.

**Kab dhokha deta hai:** Hafte ke shuru me open aur price ek hi jagah hote hain, matlab kuch nahi.

**026 me:** Code bana hai (lagataar ek taraf batata hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: period opens](https://www.luxalgo.com/library/concept/period-opens/)

---

## V12 · Saal ka naya high / low
**Kya hai:** 365 din me sabse upar ya neeche.

**Pakka rule**
1. Close pichle 365 din ke har close se upar, pehli baar = bullish
2. Sabse neeche = bearish

**Kaise use karein:** Upar koi purana bechne wala nahi bacha.

**Kab dhokha deta hai:** Aakhri kharidne wale bhi yahin aate hain.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: all time and 52 week extremes](https://www.luxalgo.com/library/concept/all-time-and-52-week-extremes/)

---

## V13 · Close wale level (Malaysian SNR)
**Kya hai:** Wick nahi, sirf close se level.

**Pakka rule**
1. Line chart ki choti (A) aur ghaati (V)
2. Wick bhi na chhua ho = taaza

**Kaise use karein:** V01 ka doosra tareeka.

**Kab dhokha deta hai:** V01 aur V04 yahi kaam karte hain. Code nahi.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: malaysian snr](https://www.luxalgo.com/library/concept/malaysian-snr/)

---

## V14 · Fibonacci cluster
**Kya hai:** Do alag chaal ke fib ek jagah.

**Pakka rule**
1. 2-3 alag leg ke level
2. 0.25 ATR ke andar mile = strong

**Kaise use karein:** V07 ke saath.

**Kab dhokha deta hai:** Jitni leg jodo, utne cluster banenge.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: fib clusters](https://www.luxalgo.com/library/concept/fib-clusters/)
