# 09 · Poore setups (entry, stop, target ke saath)

Upar ki files ke rules jod kar bane poore plan. Har setup me: **ek bhi line poori na ho to trade nahi.**

**Kisi ka bhi fayda saabit nahi hai**, sirf M01 me BTC/ETH ka natija hold karne se behtar tha. Baaki sab pehle test, phir paper.

Har setup par ye bhi lagega: R01 (risk 1 %), R06 (fees ka rule), R07 (kam se kam 1.5 R), 15m se chhota timeframe nahi.

---

## M01 · Daily trend (SMA50)
**Kya hai:** Sabse seedha aur ab tak sabse achhe natije wala.

**Pakka rule**
1. Daily close SMA50 ke upar = agle din coin rakho.
2. Neeche = cash.
3. Aur kuch nahi. Beech me chhedo mat.

**Stop:** alag stop nahi, SMA50 hi stop hai.
**Test:** BTC 2019-2026: 49 % saal ka, hold 32 %. Par beech me **58.5 % ki girawat** bhi aayi. SOL par aakhri 2 saal me nuksaan.
**Kab dhokha deta hai:** Sideways saal (2025: +3 %).
**026 me:** Naapa gaya, `research/trend/REPORT.md`.

---

## M02 · Breakout aur retest
**Pakka rule**
1. 1h trend (S03) up.
2. 1h par swing high ya range ke high ke upar close (S04).
3. Retest pakka (S10).

**Entry:** S10 ke rule 4 wali candle ke close par.
**Stop:** level se 0.5 ATR neeche.
**Target:** agla liquidity (L11), kam se kam 2 R.
**Kab dhokha deta hai:** Retest me level 10 me se 3 baar hi tika (15m).
**026 me:** Tukde naape gaye, poora trade nahi. Exam ka natija: [STATUS.md](STATUS.md).

---

## M03 · Sweep + MSS + FVG (ICT 2022 model)
**Pakka rule**
1. 1h par zinda level: PDH/PDL (L06) ya equal highs/lows (L02).
2. 15m par us level ka sweep (L03).
3. Agli 10 candle me displacement (Z01) ke saath ulti taraf ka swing toote (S05 MSS).
4. Us chaal me FVG bana ho (Z02).

**Entry:** FVG ke nazdeeki kinare par limit order. 10 candle me na bhare to cancel.
**Stop:** sweep ki wick ke peeche 0.1 ATR.
**Target:** dusri taraf ka liquidity level.
**Kab dhokha deta hai:** Har step me apni marzi chal sakti hai, isliye rules upar pakke kiye hain. Koi audited record maujood nahi.
**026 me:** **Test ho gaya, pass nahi hua** (200 coins, 2 saal, level aur entry ek hi timeframe par). Fees ke baad 1h: -0.02 aur -0.11 R, 4h: -0.12 aur +0.06 R (bade coins, baaki coins). Akele sweep se kam bura, par fayda saabit nahi. 1h level ke saath 15m entry ka test baaki hai. Report: `research/liquidity/REPORT.md`. Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: Model 2022](https://www.luxalgo.com/library/concept/model-2022/)

---

## M04 · Range deviation
**Pakka rule**
1. Range (S08), unchai 3 ATR ya zyada.
2. Kinare ke bahar close, phir 5 candle me wapas andar close (S09).

**Entry:** andar close par.
**Stop:** bahar ke sabse door point ke peeche.
**Target:** aadha range ke 50 % par, aadha dusre kinare par.
**Kab dhokha deta hai:** Trend shuru ho raha ho to.
**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: deviation](https://www.luxalgo.com/library/concept/deviation-above-below-range/)

---

## M05 · Order block retest
**Pakka rule**
1. 4h trend up.
2. 1h par bullish order block (Z06) jisme sweep **aur** FVG dono hon.
3. Zone discount me (Z11).
4. Pehla touch.

**Entry:** zone ke upar ke kinare par.
**Stop:** zone ke neeche 0.25 ATR.
**Target:** wo high jo OB ki chaal ne banaya.
**Kab dhokha deta hai:** Nakli level se behtar saabit nahi (Z06 dekho).
**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).

---

## M06 · Unicorn (breaker + FVG)
**Pakka rule**
1. Low ka sweep.
2. Displacement se swing high ke upar close, FVG ke saath.
3. Breaker (Z07) aur FVG (Z02) ek dusre par chadhe hon.

**Entry:** dono ke saajhe hisse me.
**Stop:** breaker ke neeche.
**Target:** agla liquidity.
**Kab dhokha deta hai:** Bahut kam milta hai, isliye test ke liye trades bhi kam milenge.
**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: unicorn](https://www.luxalgo.com/library/concept/unicorn/)

---

## M07 · Silver Bullet (time wala)
**Pakka rule**
1. Sirf in 3 ghanton me (India time, sardi): 13:30-14:30, 20:30-21:30, 00:30-01:30.
2. Us ghante me sweep ya structure shift.
3. **Usi ghante me** bana FVG.

**Entry:** FVG me wapasi par.
**Stop:** sweep ke peeche.
**Target:** dusri taraf ka liquidity.
**Kab dhokha deta hai:** ICT log ise 1-5 minute par karte hain, jo aapke 15m rule se mana hai. 15m par ek ghante me sirf 4 candle hoti hain, FVG kam banega.
**026 me:** Abhi nahi.
**Source:** [LuxAlgo Library: silver bullet](https://www.luxalgo.com/library/concept/silver-bullet/)

---

## M08 · AMD / Power of 3
**Kya hai:** Din ke teen hisse: jama karna, dhokha dena, asli chaal.

**Pakka rule**
1. Asia ka range (L05) 1h ATR ke 3 guna se chhota.
2. London me ek kinara sweep, wapas andar close.
3. Phir din ke open (05:30 IST) ke dusri taraf close.

**Entry:** rule 3 ke baad pehle pullback par.
**Stop:** sweep ke peeche.
**Target:** Asia ka dusra kinara, phir PDH/PDL.
**Kab dhokha deta hai:** Rule 3 hone tak dhokha aur asli breakout ek jaise dikhte hain.
**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: AMD](https://www.luxalgo.com/library/concept/accumulation-manipulation-distribution/)

---

## M09 · Candle Range Theory (CRT)
**Pakka rule**
1. Candle 1: 4h ya 1d ki badi candle. High, low, 50 % mark karo.
2. Candle 2: low ke neeche gayi, par close **wapas upar**.
3. Candle 3 me trade.

**Entry:** candle 3 ke open par ya 15m ke CISD (Z13) par.
**Stop:** candle 2 ke low ke neeche.
**Target:** pehle 50 %, phir candle 1 ka high.
**Kab dhokha deta hai:** Girte trend me baar baar.
**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md). Rule itna saaf hai ki test aasaan hoga.
**Source:** [LuxAlgo Library: CRT](https://www.luxalgo.com/library/concept/candle-range-theory/)

---

## M10 · Flag breakout
**Pakka rule**
1. Flag (P07) 1h ya 4h par.
2. Pole ki disha = 1d trend.
3. Breakout candle ka RVOL 1.5+ (I11).

**Entry:** breakout ke close par.
**Stop:** flag ke dusre kinare.
**Target:** pole ki aadhi lambai, phir trailing (R10).
**Kab dhokha deta hai:** Daily flag ka test: kuch saabit nahi (P07).
**026 me:** Daily scanner chalta hai. Exam ka natija: [STATUS.md](STATUS.md).

---

## M11 · SMT divergence (BTC aur ETH ki tulna)
**Kya hai:** Do ek jaise chalne wale coin, ek ne low toda, dusre ne nahi.

**Pakka rule**
1. BTC aur ETH, same timeframe, same samay ke swing low.
2. Ek ne swing low sweep kiya, dusre ka low bach gaya = bullish SMT.
3. Upar = bearish SMT.

**Kaise use karein:** Akela setup nahi, M03 ko strong karne ka filter.
**Kab dhokha deta hai:** Kisi ek coin ki apni news ho to tulna bekaar.
**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: SMT](https://www.luxalgo.com/library/concept/smart-money-technique-divergence/)

---

## M12 · Aapke apne do setup (test ho chuke)

**CCZ** (Z14): 16 coins, 4 timeframe. Fees ke baad kisi me pakka fayda nahi. 15m par 14 coins: -0.16 R aur -0.20 R har trade (do tareeke).

**Green run** (8+ hari candle, phir FVG ya laal candle par khareed): 200 coins. 15m: **-0.52 R** aur -0.38 R. Fees hataa dein to +0.04 se +0.06 R, yaani vichar me thoda dum hai par fees usse kai guna badi hai.

**Seekh:** 15m par stop itna paas hota hai ki fees hi aadha risk kha jaati hai. Isliye naye setup pehle **1h aur 4h** par test karenge.
Reports: `research/ccz/REPORT.md`, `research/green_run/REPORT.md`
