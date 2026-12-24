# 05 · Candle patterns

**Naap ke shabd (sab rules me yahi):**
- **Body** = open se close. **Range** = high se low. **Wick** = body ke bahar ka hissa.
- **Badi body** = pichli 20 candles ki average body se 1.5 guna ya zyada. **Chhoti body** = 0.5 guna ya kam.
- **Pehle girawat** = close pichli 10 candles ke high se kam se kam 2 ATR neeche. **Pehle tezi** = ulta.

**Crypto ka farq:** market band nahi hota, isliye ek candle ka close aur agli ka open lagbhag barabar hote hain. Kitaabon ki "gap" wali shart yahan hata di gayi hai.

**Pehle sach:** ek Belgian study me 83 candle rules me se sirf 5 ka average fayda trading kharch se zyada nikla. Thailand ki study me bhi zyada tar palatne wale pattern ka return zero se alag nahi tha. Isliye candle pattern **akela trade nahi hai**, wo kisi level par "haan" bolne wala gawah hai. ([UCLouvain](https://dial.uclouvain.be/pr/boreal/en/object/boreal%3A136070/datastream/PDF_02/view), [Tharavanij 2017](https://doaj.org/article/230169f722c64e89ad4ebc38d827d23e); maine inka saar padha hai, poore paper nahi.)

**026 me:** in candles ka code bana hai. Market ke Rules tab me dikhta hai kaunsi abhi bani hai. Test ka natija [STATUS.md](STATUS.md) me.

---

## C01 · Hammer
**Kya hai:** Neeche dhakela gaya, wapas khareed liya gaya.
**Pakka rule:** 1) Pehle girawat. 2) Neeche ki wick body se 2 guna ya zyada. 3) Body range ke upar ke 1/3 me. 4) Upar ki wick range ka 10 % ya kam.
**Kaise use karein:** Agli candle hammer ke high ke upar close ho to entry, stop hammer ke low ke neeche.
**Kab dhokha deta hai:** Beech chart me, jahan koi level nahi.
**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: hammer](https://www.luxalgo.com/library/concept/hammer/)

## C02 · Inverted hammer
**Kya hai:** Girawat ke baad upar jaane ki pehli koshish.
**Pakka rule:** 1) Pehle girawat. 2) Upar ki wick body se 2 guna ya zyada. 3) Body range ke neeche ke 1/3 me. 4) Neeche ki wick 10 % ya kam.
**Kaise use karein:** Agli candle iske high ke upar close ho tabhi. Stop low ke neeche.
**Kab dhokha deta hai:** Bina agli candle ke ye kamzori dikhata hai, taakat nahi.
**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: inverted hammer](https://www.luxalgo.com/library/concept/inverted-hammer/)

## C03 · Shooting star
**Kya hai:** Upar gaya, wahan se bech diya gaya.
**Pakka rule:** C02 jaisi hi shakl, par **pehle tezi** ke baad.
**Kaise use karein:** Agli candle iske low ke neeche close ho to short. Stop wick ke upar. Equal highs (L02) ke sweep par sabse achha.
**Kab dhokha deta hai:** Tez up trend me kai aise star bante hain aur price chalta rehta hai.
**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: shooting star](https://www.luxalgo.com/library/concept/shooting-star/)

## C04 · Hanging man
**Kya hai:** Hammer jaisi shakl, par tezi ke upar.
**Pakka rule:** 1) Pehle tezi. 2) C01 ke rule 2 se 4. 3) Agli candle body ke neeche close ho, tabhi chalu.
**Kaise use karein:** Long ka stop kasne ke liye. Stop high ke upar.
**Kab dhokha deta hai:** Rule 3 ke bina ye aksar sirf ek aam pullback hota hai.
**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: hanging man](https://www.luxalgo.com/library/concept/hanging-man/)

## C05 · Bullish / bearish engulfing
**Kya hai:** Dusri candle pehli ko poora nigal gayi.
**Pakka rule:** 1) Pehle girawat (bullish ke liye). 2) Pehli candle laal. 3) Dusri hari, uska close pehli ke **open ke upar**. 4) Dusri ki body badi. 5) Bearish = sab ulta.
**Kaise use karein:** Close par ya aadhe wapas aane par entry. Stop dono candles ke low ke neeche.
**Kab dhokha deta hai:** Bahut badi candle ho to stop door ho jaata hai aur target chhota.
**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: engulfing](https://www.luxalgo.com/library/concept/bullish-bearish-engulfing/)

## C06 · Harami
**Kya hai:** Badi candle ke andar chhoti candle. Raftaar tham gayi.
**Pakka rule:** 1) Pehle girawat ya tezi. 2) Pehli candle us disha me badi body. 3) Dusri ki body poori pehli ki body ke andar. 4) Dusri doji ho to "harami cross".
**Kaise use karein:** Teesri candle palatne ki disha me range ke bahar close ho, tabhi (dekho C15).
**Kab dhokha deta hai:** Aksar bas aaram hota hai aur trend chalta rehta hai.
**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: harami](https://www.luxalgo.com/library/concept/harami/)

## C07 · Doji
**Kya hai:** Khareedar aur bechne wale barabar.
**Pakka rule:** 1) Body range ka 10 % ya kam. 2) Neeche ki wick lambi aur upar ki 10 % se kam = dragonfly. 3) Ulta = gravestone. 4) Dono lambi = long-legged.
**Kaise use karein:** Doji khud disha nahi batata. Agli candle jis taraf doji ke bahar close kare, wahi.
**Kab dhokha deta hai:** Range me har thodi der me doji banta hai.
**026 me:** Code bana hai (sirf halat batata hai, disha nahi). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: doji](https://www.luxalgo.com/library/concept/doji/)

## C08 · Spinning top
**Kya hai:** Chhoti body, dono taraf lambi wick.
**Pakka rule:** 1) Body range ka 10 se 33 %. 2) Dono wick body se badi. 3) Body range ke beech ke 1/3 me.
**Kaise use karein:** Lambi chaal ke baad ye thakaan ka ishara. Agli candle ka intezaar.
**Kab dhokha deta hai:** Sideways me bekaar.
**026 me:** Code bana hai (sirf halat batata hai, disha nahi). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: spinning top](https://www.luxalgo.com/library/concept/spinning-top/)

## C09 · Marubozu
**Kya hai:** Bina wick ki candle, ek taraf ka poora kabza.
**Pakka rule:** 1) Body range ka 95 % ya zyada. 2) Badi body.
**Kaise use karein:** Level todte waqt bane to breakout ko taakat. Uske beech tak pullback par entry.
**Kab dhokha deta hai:** Lambi tezi ke ant me aakhri dhakka bhi aisa hi dikhta hai.
**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: marubozu](https://www.luxalgo.com/library/concept/marubozu/)

## C10 · Pin bar
**Kya hai:** Ek lambi poonchh wali candle jo level ko chhoo kar laut aayi.
**Pakka rule:** 1) Ek wick range ka 66 % ya zyada. 2) Body dusre sire par. 3) Wick pichli 5 candles ke low (ya high) se bahar nikle.
**Kaise use karein:** Body wale sire ke tootne par entry, stop poonchh ke peeche. Sweep (L03) ke saath mile to sabse achha.
**Kab dhokha deta hai:** Bina level ke.
**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: pin bar](https://www.luxalgo.com/library/concept/pin-bar/)

## C11 · Morning star
**Kya hai:** Girawat, thehrav, phir tezi. 3 candles.
**Pakka rule:** 1) Pehle girawat. 2) Pehli laal, badi body. 3) Dusri chhoti body, pehli ke close ke aas-paas ya neeche. 4) Teesri hari, close pehli ki body ke **beech ke upar**.
**Kaise use karein:** Teesri ke close par entry, stop dusri ke low ke neeche.
**Kab dhokha deta hai:** Teesri candle tak aadha move ho chuka hota hai.
**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: morning star](https://www.luxalgo.com/library/concept/morning-star/)

## C12 · Evening star
**Kya hai:** Morning star ka ulta, tezi ke upar.
**Pakka rule:** 1) Pehle tezi. 2) Pehli hari badi. 3) Dusri chhoti. 4) Teesri laal, close pehli ki body ke beech ke neeche.
**Kaise use karein:** Teesri ke close par short, stop dusri ke high ke upar.
**Kab dhokha deta hai:** Mazboot trend me ye aksar chhota pullback nikalta hai.
**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: evening star](https://www.luxalgo.com/library/concept/evening-star/)

## C13 · Piercing line aur dark cloud cover
**Kya hai:** Engulfing ka aadha roop.
**Pakka rule (piercing):** 1) Pehle girawat. 2) Pehli laal badi. 3) Dusri hari, close pehli ki body ke 50 % se upar par open se neeche. 4) Dark cloud = ulta, tezi ke baad.
**Kaise use karein:** Agli candle ka close usi disha me ho tabhi.
**Kab dhokha deta hai:** Asli rule gap maangta hai, crypto me gap nahi hota, isliye yahan ye kamzor hai.
**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: piercing line](https://www.luxalgo.com/library/concept/piercing-line/), [dark cloud cover](https://www.luxalgo.com/library/concept/dark-cloud-cover/)

## C14 · Three white soldiers / three black crows
**Kya hai:** Lagataar 3 taakatwar candles.
**Pakka rule:** 1) Pehle girawat ya sideways. 2) 3 lagataar hari, har ek average se badi body. 3) Har close pichle se upar. 4) Har candle ki upar ki wick range ka 20 % ya kam. 5) Crows = ulta.
**Kaise use karein:** Seedha mat khareedo, teesri candle ke beech tak pullback par.
**Kab dhokha deta hai:** 3 candle ke baad price pehle hi door hota hai, stop bada.
**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: three white soldiers](https://www.luxalgo.com/library/concept/three-white-soldiers/), [three black crows](https://www.luxalgo.com/library/concept/three-black-crows/)

## C15 · Three inside up / down
**Kya hai:** Harami + pakka karne wali candle.
**Pakka rule:** 1) C06 harami. 2) Teesri candle pehli candle ke **high ke upar** close (down me low ke neeche).
**Kaise use karein:** Teesri ke close par, stop pattern ke low ke neeche.
**Kab dhokha deta hai:** Entry der se hoti hai.
**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: three inside](https://www.luxalgo.com/library/concept/three-inside-up-down/)

## C16 · Three outside up / down
**Kya hai:** Engulfing + pakka karne wali candle.
**Pakka rule:** 1) C05 engulfing. 2) Teesri candle dusri ke close se aage close.
**Kaise use karein:** Teesri ke close par, stop engulfing candle ke peeche.
**Kab dhokha deta hai:** Johannesburg ki ek study me sirf "three outside down" me kuch dum mila, par fees ke baad wo bhi market se behtar nahi raha.
**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: three outside](https://www.luxalgo.com/library/concept/three-outside-up-down/), [UCT study](https://open.uct.ac.za/bitstreams/85e5328d-4d5e-4fcd-83fe-4c6416aeb231/download)

## C17 · Tweezer top / bottom
**Kya hai:** Do candles ka ek hi high ya low.
**Pakka rule:** 1) Pehle girawat ya tezi. 2) Do lagataar candles ke low (ya high) ka fark 0.05 ATR ya kam. 3) Dusri candle ulti disha me close.
**Kaise use karein:** Stop us barabar level ke peeche.
**Kab dhokha deta hai:** Ye barabar level khud liquidity hai (L02), sweep ho sakta hai.
**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: tweezer](https://www.luxalgo.com/library/concept/tweezer-top-bottom/)

## C18 · Inside bar
**Kya hai:** Candle poori pichli candle ke andar. Bazaar saans le raha hai.
**Pakka rule:** 1) High pichli ke high se neeche. 2) Low pichli ke low se upar. 3) Pichli = "mother bar".
**Kaise use karein:** Mother bar ke high ya low ke paar close ki disha me. Stop dusre sire par.
**Kab dhokha deta hai:** Pehla tootna aksar jhootha hota hai (Hikkake).
**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: inside bar](https://www.luxalgo.com/library/concept/inside-bar/)

## C19 · Outside bar
**Kya hai:** Candle ne pichli ka high aur low dono tode.
**Pakka rule:** 1) High upar aur low neeche. 2) Close range ke upar ke 25 % me = bullish, neeche ke 25 % me = bearish, beech me = kuch nahi.
**Kaise use karein:** Swing high/low par bane to dhyan do.
**Kab dhokha deta hai:** Stop bahut bada hota hai.
**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: outside bar](https://www.luxalgo.com/library/concept/outside-bar/)

## C20 · Rising / falling three methods
**Kya hai:** Badi candle, chhota aaram, phir badi candle. Trend jaari.
**Pakka rule:** 1) Badi hari candle. 2) 2 se 5 chhoti candles jo uske high-low ke andar rahein. 3) Phir badi hari jo pehli ke close ke upar close.
**Kaise use karein:** Aakhri candle ke close par, stop pehli candle ke low ke neeche. Aapka CCZ (Z14) isi ka rishtedaar hai.
**Kab dhokha deta hai:** Stop door, isliye R kam banta hai.
**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: three methods](https://www.luxalgo.com/library/concept/rising-falling-three-methods/)

## C21 · Wide range bar
**Kya hai:** Aas-paas ki sabse badi candle.
**Pakka rule:** 1) Range pichli 7 candles me sabse badi **aur** 1.5 ATR ya zyada. 2) Close range ke upar ke 25 % me = khareedar, neeche ke 25 % me = bechne wale.
**Kaise use karein:** Shaant bazaar ke baad bane to shuruaat, lambi chaal ke baad bane to ant ho sakta hai.
**Kab dhokha deta hai:** Boom report me badi hulchul ki chetavni mili thi, par **disha** ki nahi (`research/boom/REPORT.md`).
**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: wide-range bar](https://www.luxalgo.com/library/concept/wide-range-bar/)

---

## C22 · Dragonfly / gravestone
**Kya hai:** Doji jiski ek hi taraf lambi wick.

**Pakka rule**
1. Body range ka 10 % ya kam
2. Upar ki wick 10 % ya kam, girawat ke baad = bullish (dragonfly)
3. Neeche ki wick 10 % ya kam, tezi ke baad = bearish (gravestone)

**Kaise use karein:** Level par ho tabhi dekho.

**Kab dhokha deta hai:** Bina level ke aam doji.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: dragonfly doji](https://www.luxalgo.com/library/concept/dragonfly-doji/), [LuxAlgo Library: gravestone doji](https://www.luxalgo.com/library/concept/gravestone-doji/)

---

## C23 · Belt hold
**Kya hai:** Khulte hi ek taraf bhaagi badi candle.

**Pakka rule**
1. Badi body, range ka 70 % ya zyada
2. Girawat ke baad hari, neeche ki wick 2 % se kam = bullish
3. Tezi ke baad laal, upar ki wick 2 % se kam = bearish

**Kaise use karein:** C09 ka rishtedaar.

**Kab dhokha deta hai:** Crypto me open ka koi khaas matlab nahi.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: belt hold](https://www.luxalgo.com/library/concept/belt-hold/)

---

## C24 · Tri-star
**Kya hai:** 3 lagataar doji.

**Pakka rule**
1. 3 doji (body 10 % ya kam)
2. Pehle girawat = bullish, pehle tezi = bearish

**Kaise use karein:** Kam milta hai.

**Kab dhokha deta hai:** Kam volume wale coin me roz milta hai, matlab kuch nahi.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: tri star](https://www.luxalgo.com/library/concept/tri-star/)

---

## C25 · High wave
**Kya hai:** Dono taraf lambi wick, chhoti body.

**Pakka rule**
1. Body range ka 25 % ya kam
2. Dono wick body se 2 guna
3. Range 1 ATR ya zyada
4. = koi nahi jaanta kahan jaana hai

**Kaise use karein:** Trade mat lo.

**Kab dhokha deta hai:** Disha nahi deta.

**026 me:** Code bana hai (sirf halat batata hai, disha nahi). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: high wave candle](https://www.luxalgo.com/library/concept/high-wave-candle/)

---

## C26 · Abandoned baby, tasuki, island
**Kya hai:** Gap wale pattern.

**Pakka rule**
1. Beech ki candle dono taraf gap se alag

**Kaise use karein:** Shares ke liye.

**Kab dhokha deta hai:** Crypto me gap nahi bante, isliye code nahi.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: abandoned baby](https://www.luxalgo.com/library/concept/abandoned-baby/), [LuxAlgo Library: upside downside tasuki gap](https://www.luxalgo.com/library/concept/upside-downside-tasuki-gap/)

---

## C27 · Kicker
**Kya hai:** Ulti disha ki do poori candle.

**Pakka rule**
1. Pehli candle: body range ka 90 %, badi
2. Doosri ulti disha me waisi hi
3. Doosri ki disha = ishara

**Kaise use karein:** Kitaab me sabse majboot.

**Kab dhokha deta hai:** Asli kicker me gap chahiye jo crypto me nahi. Bahut kam milta hai.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: kicking](https://www.luxalgo.com/library/concept/kicking/)

---

## C28 · Mat hold
**Kya hai:** C20 jaisa, pehle gap ke saath.

**Pakka rule**
1. Badi hari, gap se upar chhoti candles, phir badi hari

**Kaise use karein:** C20 dekho.

**Kab dhokha deta hai:** Gap nahi, isliye C20 hi use karo.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: mat hold](https://www.luxalgo.com/library/concept/mat-hold/)

---

## C30 · On-neck / in-neck / thrusting
**Kya hai:** Girawat me kamzor wapasi.

**Pakka rule**
1. Girawat ke beech badi laal
2. Agli hari candle uski body ke beech tak bhi na pahunche = girawat jaari, bearish

**Kaise use karein:** C13 (piercing) ka kamzor bhai: beech paar = piercing, nahi paar = ye.

**Kab dhokha deta hai:** Sirf neeche ke liye.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: on neck in neck thrusting](https://www.luxalgo.com/library/concept/on-neck-in-neck-thrusting/)

---

## C31 · Matching low / high
**Kya hai:** Do candle ka close ek hi jagah.

**Pakka rule**
1. Do laal, close 0.05 ATR ke andar, girawat ke baad = bullish
2. Do hari, tezi ke baad = bearish

**Kaise use karein:** Chhota sahara.

**Kab dhokha deta hai:** C17 jaisa, close se.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: matching low high](https://www.luxalgo.com/library/concept/matching-low-high/)

---

## C32 · Two-bar reversal
**Kya hai:** Badi laal, phir utni hi badi hari.

**Pakka rule**
1. Pehli badi, close range ke neeche ke 25 % me, girawat ke baad
2. Doosri badi, close upar ke 25 % me = bullish
3. Upar ulta

**Kaise use karein:** Bade chart par yahi pin bar hai.

**Kab dhokha deta hai:** Doosri candle badi hai to stop bhi door.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: two bar reversal](https://www.luxalgo.com/library/concept/two-bar-reversal/)

---

## C33 · Three-bar reversal
**Kya hai:** Beech wali candle ka low sabse neeche.

**Pakka rule**
1. Beech ka low dono se neeche
2. Teesri ka close beech wali ke high ke upar, girawat ke baad = bullish
3. Upar ulta

**Kaise use karein:** Sabse seedha palatne wala pattern.

**Kab dhokha deta hai:** Bahut baar milta hai.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: three bar reversal](https://www.luxalgo.com/library/concept/three-bar-reversal/)

---

## C34 · Hikkake
**Kya hai:** Inside bar ki jhoothi tooth.

**Pakka rule**
1. Inside bar (C18)
2. Agli candle ek taraf todti hai
3. 3 candle ke andar doosri taraf close = asli disha

**Kaise use karein:** Phanse hue logon ka trade.

**Kab dhokha deta hai:** Dono taraf phansa sakta hai.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: hikkake](https://www.luxalgo.com/library/concept/hikkake/)

---

## C35 · Exhaustion bar
**Kya hai:** Aakhri badi candle jo palat gayi.

**Pakka rule**
1. Range 2 ATR ya zyada
2. Naya 20 candle ka sira
3. Close wapas aadhe se zyada andar

**Kaise use karein:** Q09 ka bina volume roop.

**Kab dhokha deta hai:** Volume bhi dekho.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: exhaustion bar](https://www.luxalgo.com/library/concept/exhaustion-bar/)

---

## C36 · The Strat 2-1-2
**Kya hai:** Disha, ruk, phir wahi disha.

**Pakka rule**
1. 2U = sirf high toota, 1 = inside, 2D = sirf low toota
2. 2U, 1, 2U = bullish
3. 2D, 1, 2D = bearish

**Kaise use karein:** Bade timeframe ke saath.

**Kab dhokha deta hai:** Rang aur close nahi dekhta, isliye shor bahut.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: the strat](https://www.luxalgo.com/library/concept/the-strat/)

---

## C37 · Key reversal
**Kya hai:** Naya sira, par close pichli candle ke paar ulta.

**Pakka rule**
1. Naya 10 candle ka low, girawat ke baad
2. Usi candle ka close pichli ke **high** ke upar = bullish
3. Upar ulta

**Kaise use karein:** Badi, saaf candle.

**Kab dhokha deta hai:** Stop bahut door.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: key reversal](https://www.luxalgo.com/library/concept/key-reversal/)
