# 10 · Risk aur exit (sabse zaroori file)

Entry ka rule galat ho to bhi ye rules aapko bacha lete hain. Entry sahi ho aur ye na ho, to ek din sab chala jaata hai.

---

## R01 · 1R: har trade ka naap
**Kya hai:** R = is trade me jitna paisa haar sakte ho.

**Pakka rule**
1. 1R = wallet ka **1 %**. Kabhi zyada nahi.
2. Stop laga = -1R. Risk ka dugna kamaya = +2R.
3. Diary me hamesha R likho, paisa nahi.

**Kyun:** 1 % par lagataar 10 haar = lagbhag 10 % nuksaan. 10 % par lagataar 10 haar = lagbhag 65 % nuksaan.

**026 me:** Chalta hai (T01, 1 %).
**Source:** [LuxAlgo Library: R-multiple](https://www.luxalgo.com/library/concept/r-multiple-framework/)

---

## R02 · Position ka size
**Pakka rule**
1. Size (USDT) = risk ka paisa / stop ki doori (%).
2. Misaal: wallet 1000, risk 1 % = 10 USDT, stop 2 % door. Size = 10 / 0.02 = 500 USDT.
3. Aapka apna rule upar se: ek trade me wallet ka zyada se zyada 10 %. Is misaal me size 100 USDT, asli risk 2 USDT.
4. Stop pehle, size baad me. Size dekh kar stop mat khiskao.

**026 me:** Chalta hai (T01).
**Source:** seedha hisaab, `docs/superpowers/specs/2026-12-22-t05-algo-desk-rules-design.md`

---

## R03 · Structure stop
**Kya hai:** Stop wahan jahan aapka vichar galat saabit ho.

**Pakka rule**
1. Jis swing ya zone par trade tika hai use dhundo.
2. Stop uske peeche **0.25 ATR** aur.
3. Doori zyada lage to size chhota karo, stop paas mat lao.

**Kab dhokha deta hai:** Sabse saaf jagah par sabka stop hota hai (R05).
**026 me:** Aap Market screen ke plan form me khud stop daalte ho. Apne aap structure stop banana hai.
**Source:** [LuxAlgo Library: structure stop](https://www.luxalgo.com/library/concept/structure-stop/)

---

## R04 · ATR stop
**Pakka rule**
1. Stop = entry - 2 × ATR(14) (long).
2. Range wale coin me 1.5, bahut hilne wale me 3.
3. Kabhi 1 ATR se kam nahi, warna aam hulchul hi nikaal degi.

**Kaise use karein:** Jab saaf structure na ho.
**026 me:** T01 hulchul ke hisaab se stop badalta hai.
**Source:** [LuxAlgo Library: volatility stop](https://www.luxalgo.com/library/concept/volatility-stop/)

---

## R05 · Stop liquidity ke andar mat rakho
**Pakka rule**
1. Equal highs/lows, PDH/PDL aur round number ke 0.25 ATR ke andar stop nahi.
2. Aa raha ho to agle swing ke peeche le jao aur size ghatao.
3. Target ke liye ulta: level se thoda **pehle** nikal jao.

**026 me:** Banana hai (L02 aur L06 ke baad). 0.25 ATR maine chuna hai.
**Source:** [LuxAlgo Library: stop vs liquidity pools](https://www.luxalgo.com/library/concept/stop-placement-vs-liquidity-pools/)

---

## R06 · Fees ka rule (hamari sabse badi seekh)
**Pakka rule**
1. Fees R me = aana-jaana fees % / stop %.
2. **0.1 R se zyada ho to trade mat lo.**
3. Spot 0.20 %: stop kam se kam **2 %** door. Futures 0.10 %: kam se kam **1 %** door.
4. Target fees ka kam se kam 3 guna.

**Misaal:** 15m par stop 0.4 %, fees 0.2 % = 0.5 R. Trade shuru hote hi aadha risk gaya.

**026 me:** Dono chalte hain (T01 paper). Rule 2 ab entry se pehle rokta hai: `backend/safety/rule_book.py`. 15m par spot ke lagbhag 85 % coins ruk jaate hain (2026-12-23 ko 59 coins par naapa), kyunki wahan stop chhota aur fees badi hai.
**Source:** `research/fvg/REPORT.md`, `research/green_run/REPORT.md`

---

## R07 · Reward aur jeet ka hisaab
**Pakka rule**
1. Target stop se kam se kam **1.5 guna** (behtar 2).
2. Barabar par aane ke liye kitni jeet chahiye:

| Target | Bina fees | Fees 0.1 R ho to |
|---|---|---|
| 1 R | 50 % | 55 % |
| 1.5 R | 40 % | 44 % |
| 2 R | 33 % | 37 % |
| 3 R | 25 % | 28 % |

**Kab dhokha deta hai:** Bada target likh dene se wo milta nahi. Jitna door target, utni kam jeet.
**026 me:** Chalta hai (T01), aur entry se pehle dobara check hota hai.
**Source:** seedha hisaab: (1 + fees) / (1 + target)

---

## R08 · Target kahan
**Pakka rule** (is kram me)
1. Agla zinda liquidity level (L11) se 0.1 ATR pehle.
2. Na ho to pattern ki unchai (file 06).
3. Na ho to 2 R.
4. Aadha 1.5 R par le sakte ho, par pehle se tay karo.

**026 me:** T01 hulchul ke hisaab se target rakhta hai. Liquidity wala target banana hai.
**Source:** [LuxAlgo Library: profit targets](https://www.luxalgo.com/library/concept/profit-target-taxonomy/)

---

## R09 · Stop ko entry par laana (breakeven)
**Pakka rule**
1. 1R fayda hone se pehle kabhi nahi.
2. Tab bhi entry par nahi, entry + fees par.
3. Behtar: price naya swing bana de, tab stop us swing ke peeche.

**Kab dhokha deta hai:** Mann ko achha lagta hai par price aksar entry par wapas aata hai aur achhi trade bhi nikal jaati hai.
**026 me:** Hamare data par naapa nahi gaya.
**Source:** [LuxAlgo Library: breakeven rules](https://www.luxalgo.com/library/concept/breakeven-move-rules/)

---

## R10 · Trailing stop
**Pakka rule** (ek chuno, beech me mat badlo)
1. Swing wala: har naye HL ke neeche.
2. ATR wala: sabse upar ke price se 3 ATR neeche.
3. Stop sirf fayde ki taraf khiskega, wapas nahi.

**Kaise use karein:** Trend wale setup (M01, M10). Range me fixed target.
**026 me:** T01 me 1.5 % trailing hai.
**Source:** [LuxAlgo Library: trailing methods](https://www.luxalgo.com/library/concept/trailing-method-taxonomy/)

---

## R11 · Time stop
**Pakka rule**
1. 20 candle me price 0.5 R bhi nahi chala to nikal jao.
2. Badi news se 30 minute pehle naya trade nahi.

**Kyun:** Ruka hua paisa doosre trade me nahi lagta aur futures me funding bhi lagti hai.
**026 me:** News wala hissa T01 me lagu hai (2026-12-26): Fed, CPI, jobs, PCE aur PPI se 30 minute pehle se naya paper trade nahi, aur baad me
Fed ke 2 ghante, CPI ka 1 ghanta, baaki ke 30 minute tak. Naapa hua: `research/macro/REPORT.md`. 20 candle wala hissa abhi nahi bana.
**Source:** [LuxAlgo Library: fixed stops](https://www.luxalgo.com/library/concept/fixed-stops/)

---

## R12 · Din ki had
**Pakka rule**
1. Din me **3 %** nuksaan = aaj ka kaam khatam.
2. Lagataar 3 haar = 1 ghante ka break.
3. Haar ke baad size **kabhi** mat badhao.

**026 me:** Rule 1 aur 2 chalte hain (T01). Lagataar 3 haar ke baad 1 ghanta naya trade nahi, spot aur futures alag-alag.
**Source:** T01 ki setting

---

## R13 · Ek saath kitne trade
**Pakka rule**
1. Zyada se zyada 3 khule.
2. Saare altcoin ek hi trade gino. BTC gira to sab girenge.
3. Kul khula risk 3 % se zyada nahi.

**026 me:** Rule 1 aur 3 chalte hain (T01): sab khule stop milakar 3 % se zyada risk ho to naya trade nahi. Rule 2 aap dekho, N07 batata hai coin BTC ke saath hai ya nahi.
**Source:** T01 ki setting, `BUILD_LOG.md` 2026-12-23

---

## R14 · Trade NAHI lene ke 8 kaaran
**Pakka rule:** neeche ki ek bhi baat sach ho to trade nahi.

1. 15m se chhota timeframe.
2. Fees 0.1 R se zyada (R06).
3. Target 1.5 R se kam (R07).
4. Price range ke beech me (S08).
5. Coin ki delisting ya wallet band hone ki khabar (A015).
6. 24 ghante ka volume 2 crore dollar se kam (futures).
7. Setup ki ek bhi line adhoori.
8. Haar ka badla lene ka mann.

**026 me:** 1, 2, 3, 5 aur 6 T01 me chalte hain. Baaki aap khud check karo.
**Source:** T01 ki setting aur upar ke rules

---

## R15 · Kelly ka hisaab
**Kya hai:** Ganit ke hisaab se sabse bada size.

**Pakka rule**
1. Kelly % = jeet % - (haar % / (average jeet / average haar))
2. Uska bhi **chauthai** se zyada kabhi nahi
3. Minus aaye to trade hi mat karo

**Kaise use karein:** Hamare kisi rule ka Kelly abhi plus saabit nahi, isliye 1 % hi (R01).

**Kab dhokha deta hai:** Jeet % galat ho to Kelly wallet uda deta hai.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: r multiple framework](https://www.luxalgo.com/library/concept/r-multiple-framework/)

---

## R16 · Wallet ki girawat par rok
**Kya hai:** Haar ka silsila lamba ho to rukna.

**Pakka rule**
1. Sabse upar se 10 % neeche = size aadha
2. 20 % neeche = sab band, pehle galti dhundo

**Kaise use karein:** T01 me 20 % wala rokna rule engine check karta hai.

**Kab dhokha deta hai:** Rukne ka mann nahi karega, isliye pehle se tay.

**026 me:** 20 % wala rok chalta hai (T01). 10 % par size aadha karna abhi nahi bana.
**Source:** hamare apne test aur T01 ke rules

---

## R17 · Haar me aur mat jodo
**Kya hai:** Averaging down mana.

**Pakka rule**
1. Nuksaan wale trade me aur paisa **kabhi nahi**
2. Jodna ho to sirf fayde wale me, stop entry ke upar laane ke baad

**Kaise use karein:** Ek coin par ek hi trade (T01 me lagu).

**Kab dhokha deta hai:** "Average kam ho jaayega" isi se wallet khatam hote hain.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** hamare apne test aur T01 ke rules

---

## R18 · SafeZone stop (Elder)
**Kya hai:** Aam shor se thoda bahar stop.

**Pakka rule**
1. Pichli 10 candle me low kitna pichle low ke neeche gaya, average
2. Stop = pichla low - 2 × wo average
3. Sirf upar khiske

**Kaise use karein:** Trend me R10 ki jagah.

**Kab dhokha deta hai:** Shaant bazaar me stop bahut paas.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: elder safezone stop](https://www.luxalgo.com/library/concept/elder-safezone-stop/)

---

## R19 · Stop aur ulta (stop and reverse)
**Kya hai:** Stop lagte hi ulti taraf trade.

**Pakka rule**
1. Trend ulta hone ka **alag** saboot ho tabhi

**Kaise use karein:** Mat karo jab tak rule pass na ho.

**Kab dhokha deta hai:** Range me har baar dono taraf haar.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: stop and reverse](https://www.luxalgo.com/library/concept/stop-and-reverse/)

---

## R20 · Pattern galat to bahar
**Kya hai:** Stop se pehle bhi vichar galat ho sakta hai.

**Pakka rule**
1. Entry ki wajah likho
2. Wo wajah khatam = bahar, stop ka intezaar nahi

**Kaise use karein:** Breakout wapas andar band hua (S09) = bahar.

**Kab dhokha deta hai:** Har chhoti hilchul ko "wajah khatam" mat bolo.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: pattern invalidation stop](https://www.luxalgo.com/library/concept/pattern-invalidation-stop/)
