# 02 · Liquidity (jahan sabke stop pade hain)

**Ek line me:** har saaf dikhne wale high ke upar aur low ke neeche logon ke stop aur breakout order pade hote hain. Price aksar wahan jaata hai. Wahan pahunch kar **palta ya chala gaya**, yahi asli sawaal hai.

Dhyan: "bade log jaan-boojh kar stop maarte hain" ye chart se saabit nahi hota. Hum sirf jo dikhta hai use mark karte hain.

---

## L01 · Liquidity level (BSL aur SSL)
**Kya hai:** BSL (buy-side) = high ke upar pade order. SSL (sell-side) = low ke neeche pade order.

**Pakka rule**
1. Har pakka swing high (S01) = ek BSL level.
2. Har pakka swing low = ek SSL level.
3. Level **zinda** hai jab tak price use paar nahi karta. Paar hote hi "khatam".
4. Chart par sirf price ke sabse paas ke 3 upar aur 3 neeche ke zinda level dikhao.

**Kaise use karein:** Target ke liye agla zinda level. Stop kabhi theek is level par mat rakho (R05).

**Kab dhokha deta hai:** Level hona ka matlab ye nahi ki price wahan zaroor jaayega, ya wahan se palatega.

**026 me:** Chalta hai (Market chart, button "Liquidity"). Halki dashed line = zinda swing.
**Source:** [LuxAlgo Library: liquidity pool](https://www.luxalgo.com/library/concept/liquidity-pool/)

---

## L02 · Equal highs / equal lows (strong liquidity)
**Kya hai:** 2 ya zyada high ek hi price par. Itna saaf level sabko dikhta hai, isliye wahan zyada order hote hain.

**Pakka rule**
1. Do swing high jinka fark **0.2 ATR ya kam** ho.
2. Dono ke beech kam se kam 5 candles ka fasla.
3. Beech me koi candle us level ke upar close na hui ho.
4. Level = dono me se **upar wala** high (lows me neeche wala).
5. 3 ya zyada barabar high ho to aur strong.

**Kaise use karein:** Target ke liye sabse achha level. Ya sweep (L03) ka intezaar.

**Kab dhokha deta hai:** Purani kitaab ise "double top, yahan se girega" kehti hai, SMC "yahan tak jaayega" kehta hai. Dono ho sakta hai. Level akela disha nahi batata.

**026 me:** Chalta hai (Market chart, "Equal highs" / "Equal lows"). 0.2 ATR maine chuna hai. Open-source SMC library poore chart ki range ka 1 % leti hai, jo coin aur chart ki lambai se badal jaata hai, isliye ATR behtar hai.
**Source:** [LuxAlgo Library: equal highs/lows](https://www.luxalgo.com/library/concept/equal-highs-lows-as-liquidity/), [smart-money-concepts (MIT)](https://github.com/joshyattridge/smart-money-concepts)

---

## L03 · Liquidity sweep (jhootha tootna)
**Kya hai:** Price level ke paar gaya, stop khaaye, aur tik nahi paya.

**Pakka rule**
1. Ek zinda level ho (L01 ya L02).
2. Wick level ke paar jaaye.
3. **Usi candle ya agli candle** ka close wapas andar ho.
4. Neeche ka level sweep = bullish ishara. Upar ka level sweep = bearish ishara.
5. Do candle tak andar close na aaye to ye sweep nahi, breakout hai (S04).

**Kaise use karein:** Akele sweep par trade mat lo. Sweep ke baad CHoCH (S05) ya tez candle (Z01) chahiye. Stop sweep ki wick ke peeche.

**Kab dhokha deta hai:** Tez trend me har level sweep jaisa dikhta hai, phir price aage nikal jaata hai.

**026 me:** Chalta hai (Market chart par rangeen naam: laal ▼ = upar ka sweep, hara ▲ = neeche ka). **Test ho gaya (200 coins, 2 saal):** sirf sweep dekh kar trade lene par fees ke baad loss, 1h par -0.12 se -0.20 R aur 4h par -0.08 se -0.16 R. Bina level wali waisi hi candle bhi utna hi deti hai. Report: `research/liquidity/REPORT.md`. Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: liquidity sweep](https://www.luxalgo.com/library/concept/liquidity-sweep/)

---

## L04 · Swing Failure Pattern (SFP)
**Kya hai:** Sweep ka sabse sakht roop: sab ek hi candle me.

**Pakka rule**
1. Swing kam se kam 20 candle purana ho.
2. Candle ki wick uske paar gayi.
3. **Usi** candle ka close wapas andar.
4. Wick (level ke bahar ka hissa) kam se kam 0.25 ATR.

**Kaise use karein:** Entry us candle ke dusre sire ke tootne par, stop wick ke peeche.

**Kab dhokha deta hai:** 15m par ye bahut baar banta hai. 1h aur 4h par kam aur saaf.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: swing failure pattern](https://www.luxalgo.com/library/concept/swing-failure-pattern/)

---

## L05 · Session liquidity (Asia, London, New York)
**Kya hai:** Har session ka high aur low bhi liquidity level hota hai.

**Pakka rule (India time, sardi me)**
1. Asia: 05:30 se 13:30.
2. London: 13:30 se 18:30.
3. New York: 18:30 se 02:30.
4. Session khatam hone par uska high aur low mark karo. Paar hote hi khatam.

**Kaise use karein:** Asia ka high/low London me sweep hota hai ya nahi, ye dekho.

**Kab dhokha deta hai:** Crypto 24 ghante chalta hai, isliye session ka asar forex se kamzor hai. Session ke time har website par alag milte hain; hamne ek tay kar liya, bas wahi use karna hai. America me garmi ka time badalne par New York 1 ghanta pehle.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: session liquidity](https://www.luxalgo.com/library/concept/session-liquidity/), [killzones](https://www.luxalgo.com/library/concept/killzones/)

---

## L06 · Kal ka high/low (PDH, PDL) aur hafte ka high/low (PWH, PWL)
**Kya hai:** Sabse zyada dekhe jaane wale level.

**Pakka rule**
1. PDH/PDL = poore ho chuke pichle UTC din ka high/low (India me din 05:30 par badalta hai).
2. PWH/PWL = poore ho chuke pichle hafte ka (somvar 05:30 IST se).
3. Aaj ka chalta hua high/low isme mat ginno.
4. Paar hone par L03 ya S04 se faisla.

**Kaise use karein:** Din shuru hote hi ye 4 line kheencho. Target aur "yahan dhyan do" ki jagah.

**Kab dhokha deta hai:** Trend wale din price PDH ko tod kar chalta hi rehta hai.

**026 me:** Chalta hai (Market chart, "Yesterday high/low", "Last week high/low"). Inke sweep par trade ka test: fees ke baad loss (L03 dekho). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: prior period levels](https://www.luxalgo.com/library/concept/prior-period-levels/)

---

## L07 · Inducement (IDM, chaara)
**Kya hai:** Asli zone se pehle ka chhota swing, jahan log jaldi entry le lete hain.

**Pakka rule**
1. Ek zone ho (order block ya FVG) jahan aap entry chahte ho.
2. Price aur zone ke beech pehla internal swing (S06) = inducement.
3. Zone tabhi "chalu" maano jab ye swing sweep ho jaaye.

**Kaise use karein:** Jaldi entry se bachne ka filter.

**Kab dhokha deta hai:** Kabhi price inducement ko chhue bina hi chala jaata hai aur trade chhoot jaati hai.

**026 me:** Banana hai (S06 ke baad).
**Source:** [LuxAlgo Library: inducement](https://www.luxalgo.com/library/concept/inducement/)

---

## L08 · Trendline liquidity
**Kya hai:** Saaf trendline ke peeche bhi stop pade hote hain.

**Pakka rule**
1. Line kam se kam 3 swing ko chhue (har swing line se 0.2 ATR ke andar).
2. Line ke paar close = trendline tooti.
3. 3 candle ke andar wapas line ke andar close = trendline sweep.

**Kaise use karein:** Trendline tootte hi entry mat lo, rule 3 ka intezaar karo.

**Kab dhokha deta hai:** Do log ek hi chart par alag trendline kheenchte hain. Isliye ye rule sabse kam pakka hai.

**026 me:** Abhi nahi. Aap Market screen par trendline khud kheench sakte ho.
**Source:** [LuxAlgo Library: trendline liquidity](https://www.luxalgo.com/library/concept/trendline-liquidity/)

---

## L09 · Judas swing
**Kya hai:** Session khulte hi pehli chaal jhoothi, asli chaal ulti.

**Pakka rule**
1. London ya New York session (L05) ke pehle 2 ghante.
2. Price Asia ka high/low ya PDH/PDL paar kare.
3. Wapas andar close ho (L03).
4. Phir tez candle ke saath chhota swing toote (S05).
5. Level ke bahar tik gaya to Judas nahi, asli trend hai.

**Kaise use karein:** M01 jaisi entry.

**Kab dhokha deta hai:** Forex aur index ke liye sikhaya gaya hai. Crypto me hamare paas iska koi test nahi.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: judas swing](https://www.luxalgo.com/library/concept/judas-swing/)

---

## L10 · Turtle Soup (20 din ka jhootha breakout)
**Kya hai:** 20 din ka naya low/high bana, par tika nahi.

**Pakka rule**
1. Aaj ka low pichle 20 din ke low se neeche gaya.
2. Pichla 20-din wala low kam se kam 4 din purana ho.
3. Price wapas us purane low ke upar aaye = entry.
4. Stop naye low ke peeche. Purane low ke neeche phir close to bahar.

**Kaise use karein:** Daily chart. Pehla target range ka beech.

**Kab dhokha deta hai:** Girte bazaar me naye low lagataar bante hain. Hamare test me 20-din breakdown ke baad ka move average coin jaisa hi tha, na ulta na seedha.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md). 20-din breakout/breakdown scanner bana hai (`research/setups/`).
**Source:** [LuxAlgo Library: turtle soup](https://www.luxalgo.com/library/concept/turtle-soup/)

---

## L11 · Draw on liquidity (price kahan ja raha hai)
**Kya hai:** Agla sabse kheenchne wala level.

**Pakka rule**
1. Trend up: price ke upar ka sabse paas ka zinda strong level (L02, phir L06, phir L01).
2. Trend down: neeche ka.
3. Target us level se **0.1 ATR pehle** rakho, theek us par nahi.
4. Level tak ki doori stop ki doori ka 1.5 guna se kam ho to trade chhodo.

**Kaise use karein:** Har trade ka target yahin se.

**Kab dhokha deta hai:** Ye andaaza hai, waada nahi.

**026 me:** Banana hai.
**Source:** [LuxAlgo Library: draw on liquidity](https://www.luxalgo.com/library/concept/draw-on-liquidity/)

---

## L12 · Spring aur upthrust (Wyckoff)
**Kya hai:** Range ke kinare ka sweep, Wyckoff ka naam.

**Pakka rule**
1. Range ho (S08).
2. Price range ke low ke neeche jaaye aur 3 candle me wapas andar close kare = spring (bullish).
3. Upar ka ulta = upthrust (bearish).
4. Uske baad ka test: price dobara neeche aaye, par **kam volume** ke saath aur upar hi ruke.

**Kaise use karein:** Entry rule 4 ke baad, stop spring ke low ke neeche, target range ka dusra kinara.

**Kab dhokha deta hai:** Volume ka test crypto me bot trading ki wajah se kam bharosemand hai.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: spring](https://www.luxalgo.com/library/concept/spring/)

---

## L13 · Andar aur bahar ki liquidity
**Kya hai:** Range ke bahar ke stop (external) aur andar ke gap (internal).

**Pakka rule**
1. Bade range ka high-low = external
2. Beech ke FVG = internal
3. Price aksar ek se doosre ki taraf jaata hai: external liya to internal ki taraf

**Kaise use karein:** Agla target chunne ke liye (L11).

**Kab dhokha deta hai:** Chart par dono pehle se dikhte hain, alag signal nahi.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: internal vs external range liquidity](https://www.luxalgo.com/library/concept/internal-vs-external-range-liquidity/)

---

## L14 · Aasaan aur mushkil rasta (LRLR / HRLR)
**Kya hai:** Target tak beech me kitni rukawat.

**Pakka rule**
1. Beech ke zinda swing aur gap ginno
2. Kam = aasaan rasta, zyada = mushkil

**Kaise use karein:** Do target me se chunne ke liye.

**Kab dhokha deta hai:** "Kitni kam" ka koi pakka number kisi source me nahi, isliye code nahi.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: low resistance vs high resistance liquidity runs](https://www.luxalgo.com/library/concept/low-resistance-vs-high-resistance-liquidity-runs/)
