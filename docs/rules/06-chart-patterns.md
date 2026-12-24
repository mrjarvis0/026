# 06 · Chart patterns

**3 rule jo har pattern par lagte hain:**
1. **Breakout pakka** = candle line ke paar **close** ho, kam se kam 0.1 ATR door. Wick nahi ginti. ([source](https://www.luxalgo.com/library/concept/breakout-confirmation/))
2. **Target (measure rule)** = pattern ki unchai, breakout ke point se utni hi door. Ye andaaza hai, waada nahi. ([source](https://www.luxalgo.com/library/concept/measure-rule/))
3. **Volume** = pattern ke andar ghatna, breakout par pichli 20 candles ke average se 1.5 guna. ([source](https://www.luxalgo.com/library/concept/volume-signature-per-pattern/))

Sab swing S01 se. **Radd** = candle wapas pattern ke andar close.

**026 me:** flag aur 20-din breakout ka daily scanner bana hai aur 171 coins par naapa gaya hai. Baaki patterns ki marking banana hai.

Thomas Bulkowski ki website [ThePatternSite](https://thepatternsite.com/) patterns ke asli aankde deti hai (shares par). Wo website automatic padhne se rokti hai, isliye uske number yahan nahi likhe. Aap khud khol kar padh sakte ho.

---

## P01 · Head and shoulders
**Kya hai:** Teen chotiyan, beech wali sabse oonchi. Tezi ka ant.
**Pakka rule:** 1) Pehle up trend. 2) Beech ka high (head) dono kandhon se upar. 3) Dono kandhon ka fark head ki unchai ke 25 % ke andar. 4) Neckline = beech ke dono low ko jodne wali line. 5) Neckline ke neeche close = poora.
**Kaise use karein:** Entry close par ya retest par. Stop daayen kandhe ke upar. Target head se neckline ki doori.
**Kab dhokha deta hai:** Neckline tootne se pehle short lena. Tab tak ye sirf ek andaaza hai.
**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library](https://www.luxalgo.com/library/concept/head-and-shoulders/)

## P02 · Inverse head and shoulders
**Kya hai:** P01 ka ulta, girawat ka ant.
**Pakka rule:** Pehle down trend, teen low jisme beech wala sabse neeche, neckline ke **upar** close.
**Kaise use karein:** Stop daayen kandhe ke neeche, target utni hi unchai.
**Kab dhokha deta hai:** Breakout par volume na badhe to shak karo.
**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library](https://www.luxalgo.com/library/concept/inverse-head-and-shoulders/)

## P03 · Double top / double bottom
**Kya hai:** Ek hi level par do baar ruka.
**Pakka rule:** 1) Pehle trend. 2) Do high 0.5 ATR ke andar, beech me kam se kam 10 candles. 3) Beech ka pullback kam se kam 2 ATR. 4) Beech ke low ke neeche close = poora.
**Kaise use karein:** Stop dono high ke upar 0.25 ATR. Target pattern ki unchai.
**Kab dhokha deta hai:** Yahi shakl equal highs (L02) bhi hai. Price pehle upar ka stop le sakta hai, phir gire.
**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library](https://www.luxalgo.com/library/concept/double-top-bottom/)

## P04 · Triple top / bottom
**Kya hai:** Teen baar ruka.
**Pakka rule:** P03 jaisa, 3 high 0.5 ATR ke andar. Koi ek saaf upar nikla ho to wo P01 hai. Sabse neeche wale beech ke low ke neeche close = poora.
**Kaise use karein:** P03 jaisa.
**Kab dhokha deta hai:** 3 touch ke baad level ghisa hua hai, ulta tootne ka khatra bhi hai.
**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library](https://www.luxalgo.com/library/concept/triple-top-bottom/)

## P05 · Triangle (ascending, descending, symmetrical)
**Kya hai:** Dabaav badhta hua dabba.
**Pakka rule:** 1) Har line par kam se kam 2 touch. 2) Ascending: upar flat, neeche ke low badhte. 3) Descending: neeche flat, upar ke high ghatte. 4) Symmetrical: dono taraf se sikudta. 5) Nok tak ki lambai ke 50 se 75 % par breakout sabse achha.
**Kaise use karein:** Breakout ki disha me. Stop aakhri andar ke swing ke peeche. Target sabse chaude hisse ki unchai.
**Kab dhokha deta hai:** Nok ke paas nikla breakout aksar bejaan hota hai.
**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library](https://www.luxalgo.com/library/concept/ascending-descending-symmetrical-triangle/)

## P06 · Rising / falling wedge
**Kya hai:** Dono line ek hi taraf jhuki aur sikudti hui.
**Pakka rule:** 1) Har line par 2 touch. 2) Rising: dono upar, neeche wali zyada khadi. 3) Falling: dono neeche, upar wali zyada khadi. 4) Rising ka neeche tootna, falling ka upar tootna = signal.
**Kaise use karein:** Stop dusri line ke paar, target wedge ki shuruaat.
**Kab dhokha deta hai:** Trend ke saath wali wedge me breakout ulti taraf bhi hota hai.
**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library](https://www.luxalgo.com/library/concept/rising-falling-wedge/)

## P07 · Bull / bear flag
**Kya hai:** Tez chaal (pole), phir chhota aaram.
**Pakka rule:** 1) Pole: 10 candles me 4 ATR ya zyada. 2) Flag: 5 se 20 candles, pole ke 50 % se kam wapasi. 3) Flag ulti disha me ya seedha jhuka ho. 4) Flag ke bahar close, pole ki disha me.
**Kaise use karein:** Stop flag ke dusre kinare. Target pole ki aadhi se poori lambai.
**Kab dhokha deta hai:** Daily chart par 171 coins ka test (10 din me 10 % chaal, phir 5 din 5 % ke andar): agle 7 din me average coin se fark **+0.28 %**, par galti ki had -0.83 se +1.23 %. Matlab kuch saabit nahi.
**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library](https://www.luxalgo.com/library/concept/bull-bear-flag/), `research/setups/`

## P08 · Pennant
**Kya hai:** Flag, par aaram wala hissa chhota triangle.
**Pakka rule:** P07 ka pole, phir 5 se 20 candle ka sikudta triangle, pole ki disha me close.
**Kaise use karein:** P07 jaisa.
**Kab dhokha deta hai:** Aaram pole se lamba ho gaya to pattern khatam.
**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library](https://www.luxalgo.com/library/concept/pennant/)

## P09 · Rectangle (box)
**Kya hai:** Range (S08) ka breakout.
**Pakka rule:** Dono kinaron par 2-2 touch, line lagbhag seedhi, bahar close.
**Kaise use karein:** Retest (S10) par entry, target box ki unchai.
**Kab dhokha deta hai:** Lagbhag aadhe breakout fail (S09).
**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library](https://www.luxalgo.com/library/concept/rectangle/)

## P10 · Cup and handle
**Kya hai:** Gol pyaala, phir chhota handle, phir upar.
**Pakka rule:** 1) Pehle tezi. 2) Pyaala gol, V nahi, dono kinare 5 % ke andar. 3) Handle pyaale ke upar ke aadhe hisse me rahe. 4) Handle ke high ke upar close.
**Kaise use karein:** Daily ya usse bada chart. Stop handle ke low ke neeche.
**Kab dhokha deta hai:** Shares ke liye bana hai, crypto me gol pyaala kam milta hai.
**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library](https://www.luxalgo.com/library/concept/cup-and-handle/)

## P11 · Rounding top / bottom
**Kya hai:** Dheere dheere mudna.
**Pakka rule:** 1) Pehle trend jo dheema pad raha ho. 2) Beech me chhoti candles aur sabse kam volume. 3) Kinare ke paar close.
**Kaise use karein:** Bade timeframe par. Entry kinara tootne par.
**Kab dhokha deta hai:** Kab poora hoga, ye pehle se kabhi pata nahi.
**Source:** [LuxAlgo Library](https://www.luxalgo.com/library/concept/rounding-top-bottom/)

## P12 · Broadening (megaphone)
**Kya hai:** Har high pichle se upar, har low pichle se neeche.
**Pakka rule:** Kam se kam 5 touch, dono line door hoti hui.
**Kaise use karein:** Yahan trade **mat** lo. Dono taraf ke stop baar baar khaaye ja rahe hain.
**Kab dhokha deta hai:** Har kinare par breakout lagta hai aur fail hota hai.
**026 me:** Code bana hai (sirf halat batata hai, disha nahi). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library](https://www.luxalgo.com/library/concept/broadening-formation/)

## P13 · Diamond
**Kya hai:** Pehle phailna, phir sikudna.
**Pakka rule:** 1) Tez chaal ke baad. 2) 2 badhte high aur 2 ghatte low, phir ghatte high aur badhte low. 3) Sikudti line ke paar close.
**Kaise use karein:** Target sabse chaudi jagah ki unchai.
**Kab dhokha deta hai:** Bahut kam milta hai aur zabardasti kheench liya jaata hai.
**Source:** [LuxAlgo Library](https://www.luxalgo.com/library/concept/diamond-top-bottom/)

## P14 · High tight flag
**Kya hai:** Price dugna, phir chhota aaram.
**Pakka rule:** 1) 8 hafte me lagbhag 100 % tezi. 2) 3-5 hafte me 25 % se kam girawat. 3) High ke upar close, zyada volume.
**Kaise use karein:** Stop flag ke low ke neeche.
**Kab dhokha deta hai:** Chhote coins me 100 % ke baad aksar poori girawat aati hai, flag nahi.
**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library](https://www.luxalgo.com/library/concept/high-tight-flag/)

## P15 · Bart pattern (crypto ka apna)
**Kya hai:** Seedha upar, sapaat, seedha neeche. Bart Simpson ke sir jaisa.
**Pakka rule:** 1) 1-3 candle me 3 ATR ki chaal. 2) Phir 10+ candle 1 ATR ke andar, kam volume. 3) Phir ulti 3 ATR ki chaal.
**Kaise use karein:** Rule 2 dikhe to naya long mat lo.
**Kab dhokha deta hai:** Rule 2 ke baad kabhi flag ban kar upar bhi jaata hai. Poora pattern baad me hi pata chalta hai.
**Source:** [LuxAlgo Library](https://www.luxalgo.com/library/concept/bart-pattern/)

## P16 · Dead cat bounce
**Kya hai:** Badi girawat ke baad ka jhootha uchhaal.
**Pakka rule:** 1) Ek din me 15 % ya zyada girawat, bure news par. 2) Uchhaal girawat ke 50 % se kam. 3) Phir uchhaal ka high na toote aur price wapas neeche.
**Kaise use karein:** Bade dump ke baad jaldi khareedne se roko.
**Kab dhokha deta hai:** ETH par hamara "dump ke baad khareedo" test: 96 me se **0** rule fayde me (`research/eth_reversal/REPORT.md`).
**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library](https://www.luxalgo.com/library/concept/dead-cat-bounce/)

---

## P17 · V top / V bottom
**Kya hai:** Tez girawat, utni hi tez wapasi.

**Pakka rule**
1. 10 candle me 5 ATR ya zyada ek taraf, naya 20 candle ka sira
2. 5 candle ke andar aadha wapas = ulti disha

**Kaise use karein:** Crypto me aam hai.

**Kab dhokha deta hai:** Aadha wapas aakar phir gir jaana bhi utna hi aam (P16).

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: v top v bottom](https://www.luxalgo.com/library/concept/v-top-v-bottom/)

---

## P18 · Island reversal
**Kya hai:** Gap se alag hui candles ka tapu.

**Pakka rule**
1. Dono taraf gap

**Kaise use karein:** Shares ke liye.

**Kab dhokha deta hai:** Crypto me gap nahi, code nahi.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: island reversal](https://www.luxalgo.com/library/concept/island-reversal/)

---

## P19 · Wolfe wave
**Kya hai:** Sikudti 5 lehar, aakhri line ke bahar jhaanka.

**Pakka rule**
1. 1-3 aur 2-4 line sikudti hui
2. Point 5 1-3 line se 1.5 ATR tak bahar
3. Point 5 pakka = ulti disha
4. Target 1-4 line

**Kaise use karein:** P06 wedge ka naap wala roop.

**Kab dhokha deta hai:** Target line bahut door hoti hai.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: wolfe waves](https://www.luxalgo.com/library/concept/wolfe-waves/)

---

## P20 · Bump and run
**Kya hai:** Dheemi tezi, phir pagal tezi, phir girawat.

**Pakka rule**
1. Dheemi trendline
2. Phir usse dugni khadi chaal
3. Dheemi line ke neeche close

**Kaise use karein:** S18 + J18 milakar yahi hai.

**Kab dhokha deta hai:** Alag code nahi.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: bump and run reversal](https://www.luxalgo.com/library/concept/bump-and-run-reversal/)

---

## P21 · Final flag
**Kya hai:** Trend ka aakhri flag, jo jhootha nikla.

**Pakka rule**
1. Lambe trend ke baad flag (P07)
2. Breakout, phir 5 candle me wapas andar

**Kaise use karein:** S09 yahi pakadta hai.

**Kab dhokha deta hai:** Alag code nahi.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: final flag](https://www.luxalgo.com/library/concept/final-flag/)

---

## P22 · Three rising valleys / falling peaks
**Kya hai:** Teen badhte low, phir breakout.

**Pakka rule**
1. 3 lagataar badhte swing low
2. Beech ki sabse unchi choti ke upar close = bullish
3. 3 ghatte high aur beech ke low ke neeche = bearish

**Kaise use karein:** S11 ka lamba roop.

**Kab dhokha deta hai:** Trend shuru hue der ho chuki hoti hai.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: three rising valleys falling peaks](https://www.luxalgo.com/library/concept/three-rising-valleys-falling-peaks/)

---

## P23 · Scallop
**Kya hai:** J shakal ka pullback.

**Pakka rule**
1. Gol girawat, phir purane high ke paar

**Kaise use karein:** P11 jaisa.

**Kab dhokha deta hai:** "Gol" ka naap marzi ka. Code nahi.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: scallop](https://www.luxalgo.com/library/concept/scallop/)

---

## P24 · Channel tootna
**Kya hai:** Do barabar line ke beech ka rasta, phir ulti taraf bahar.

**Pakka rule**
1. Dono high aur dono low ek taraf, dhaal ka fark 0.5 ATR ke andar
2. Chadhte channel ke neeche close = bearish
3. Girte channel ke upar close = bullish

**Kaise use karein:** J18 se pakka.

**Kab dhokha deta hai:** Channel ke andar hi zyada paisa banta hai, tootne par nahi.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: parallel channel](https://www.luxalgo.com/library/concept/parallel-channel/), [LuxAlgo Library: channel continuation](https://www.luxalgo.com/library/concept/channel-continuation/)

---

## P25 · Spike and channel
**Kya hai:** Tez chaal, phir dheema rasta.

**Pakka rule**
1. 3 lagataar badi candle
2. Phir dheema channel usi taraf
3. Aksar channel ki shuruaat tak wapas

**Kaise use karein:** Padhne ke liye.

**Kab dhokha deta hai:** "Channel kab khatam" ka pakka naap nahi. Code nahi.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: spike and channel](https://www.luxalgo.com/library/concept/spike-and-channel/)

---

## P26 · Flat base (O'Neil)
**Kya hai:** Tezi ke baad 5 hafte shaant.

**Pakka rule**
1. Pehle 20 % ya zyada tezi
2. 25 din ki range 15 % se kam
3. Us range ke upar close = bullish. Sirf daily

**Kaise use karein:** Majboot shares ke liye mashhoor.

**Kab dhokha deta hai:** Crypto me 25 din 15 % ke andar rehna durlabh.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: flat base](https://www.luxalgo.com/library/concept/flat-base/)

---

## P27 · Double bottom base (W, undercut)
**Kya hai:** Doosra low pehle se thoda **neeche**.

**Pakka rule**
1. Do low me 10 candle ka fasla
2. Doosra 1 ATR tak neeche
3. Beech ki choti ke upar close = bullish

**Kaise use karein:** P03 + L03 ka mel.

**Kab dhokha deta hai:** Stop doosre low ke neeche, door hota hai.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: double bottom base](https://www.luxalgo.com/library/concept/double-bottom-base/)

---

## P28 · Ascending base aur baaki O'Neil base
**Kya hai:** 3 chhote pullback, har ek upar.

**Pakka rule**
1. 3 pullback 10 se 20 % ke, low badhte hue

**Kaise use karein:** K09 (VCP) dekho.

**Kab dhokha deta hai:** Hafton ka chart chahiye. Alag code nahi.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: ascending base](https://www.luxalgo.com/library/concept/ascending-base/), [LuxAlgo Library: oneil base analysis](https://www.luxalgo.com/library/concept/oneil-base-analysis/)
