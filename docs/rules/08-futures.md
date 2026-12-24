# 08 · Futures ke rules (perpetual)

Structure, liquidity aur zones ke saare rules futures chart par bhi waise hi chalte hain. Ye file un cheezon ki hai jo **sirf futures** me hoti hain.

---

## F01 · Funding rate
**Kya hai:** Long aur short walon ke beech ka kiraya, taaki futures ka price spot ke paas rahe.

**Pakka rule**
1. Funding plus = long wale short walon ko dete hain. Minus = ulta.
2. Aam taur par har 8 ghante: 05:30, 13:30, 21:30 IST. Kuch coins me 4 ya 1 ghante par.
3. Kharch = position ka size × rate. 100 USDT par 0.01 % = 0.01 USDT.
4. Aam rate 0.01 % ke aas-paas. 0.05 % se upar = long ki bheed. -0.05 % se neeche = short ki bheed.

**Kaise use karein:** Bheed ki disha me naya trade kam karo. Trade 8 ghante se lamba ho to kharch pehle jodo.

**Kab dhokha deta hai:** Tez tezi me funding hafton tak zyada rehta hai aur price chadhta rehta hai. Ye akela palatne ka signal nahi.

**026 me:** Code bana hai (ek candle par bolta hai). Exam ka natija: [STATUS.md](STATUS.md). Data aata hai (A005, chune hue coins).
**Source:** [Binance: funding rates](https://www.binance.com/en/support/faq/360033525031), [LuxAlgo Library: funding rate](https://www.luxalgo.com/library/concept/funding-rate/)

---

## F02 · Open interest (OI) aur price
**Kya hai:** Kitne contract khule hain. Naya paisa aa raha hai ya ja raha hai.

**Pakka rule** (dono ka badlaav pichle 4 ghante me)
1. Price upar, OI upar = naye long, chaal me dum.
2. Price upar, OI neeche = short band ho rahe hain, dum kam.
3. Price neeche, OI upar = naye short.
4. Price neeche, OI neeche = long haar maan rahe hain.
5. OI ka badlaav 3 % se kam ho to "kuch nahi" maano.

**Kaise use karein:** Breakout ko parakhne ke liye: 1 ya 3 chahiye.

**Kab dhokha deta hai:** Har contract me ek long aur ek short hota hai. "Naye long" ek samajh hai, saabit baat nahi.

**026 me:** Data aata hai (A005). Ye 4 naam chart par dikhana banana hai. 3 % maine chuna hai.
**Source:** [LuxAlgo Library: open interest](https://www.luxalgo.com/library/concept/open-interest/)

---

## F03 · Liquidation
**Kya hai:** Jinka margin khatam, unki position zabardasti band. Isse price aur tez bhagta hai.

**Pakka rule**
1. 5 minute ka liquidation jod us coin ke pichle 24 ghante ke average se 5 guna = "cascade".
2. Long liquidation = girawat ke waqt. Short liquidation = tezi ke waqt.
3. Cascade ke beech entry nahi. Ruk jaane ke baad sweep (L03) dekho.

**Kaise use karein:** Sweep ke saath mile to samjho stop aur liquidation dono khaaye gaye.

**Kab dhokha deta hai:** Binance har liquidation nahi bhejta (har second me ek coin ka sirf ek), isliye jod asli se kam hota hai. "Liquidation heatmap" websites ka number andaaza hota hai.

**026 me:** Data aata hai (A005). Cascade ka rule banana hai, 5 guna maine chuna hai.
**Source:** rule 1 aur 3 mere apne hain; data A005 se.

---

## F04 · Premium / basis (futures aur spot ka fark)
**Kya hai:** Futures spot se mehnga hai ya sasta.

**Pakka rule**
1. Basis = (futures - spot) / spot × 100.
2. ± 0.05 % ke andar = aam baat.
3. 0.2 % se upar = futures me long ki bheed. Neeche = darr.

**Kaise use karein:** Funding ke saath. Dono ek hi baat bolein to bheed pakki.

**Kab dhokha deta hai:** Chhote coins me fark sirf kam liquidity ki wajah se hota hai.

**026 me:** Dono price aate hain. Fark dikhana banana hai.
**Source:** [Binance: funding rates](https://www.binance.com/en/support/faq/360033525031) (premium funding ka hi hissa hai)

---

## F05 · Long/short ratio
**Kya hai:** Kitne account long hain, kitne short.

**Pakka rule**
1. "Top trader" ka ratio aur "sab log" ka ratio alag dekho.
2. Sab log 70 % se zyada long, top trader ghata rahe hon = khatra.
3. Ek akela number nahi, 24 ghante ka badlaav dekho.

**Kab dhokha deta hai:** Account ginta hai, paisa nahi. Log hedge bhi karte hain.

**026 me:** Top trader ka long share chalta hai (A009 flow). 70 % maine chuna hai, test baaki.
**Source:** Binance futures ka khula data

---

## F06 · Order book wall
**Kya hai:** Kisi price par pada bahut bada order.

**Pakka rule**
1. Wall = us coin ki book ke average level se 10 guna ya zyada.
2. Kam se kam 10 minute tika rahe tabhi ginno.
3. Price paas aane par wall gayab ho jaaye = nakli (spoof).

**Kaise use karein:** Target wall se thoda pehle. Support maan kar entry mat lo.

**Kab dhokha deta hai:** Order kabhi bhi hataya ja sakta hai.

**026 me:** Spot par walls dikhti hain (A005). Futures par nahi. Rule 2 aur 3 banana hai.
**Source:** [LuxAlgo Library: order book imbalance](https://www.luxalgo.com/library/concept/order-book-imbalance/), `docs/manual/08-app.md`

---

## F07 · Leverage aur liquidation price
**Kya hai:** Leverage fayda nahi badhata, galti ki jagah kam karta hai.

**Pakka rule**
1. Liquidation tak ki doori lagbhag 100 / leverage % (thodi kam). 10x = 10 % se kam, 20x = 5 % se kam.
2. Stop hamesha liquidation se **pehle**, aur liquidation stop se kam se kam 2 guna door.
3. Pehle stop aur risk se size nikaalo (R02), leverage uske baad.
4. Isolated margin rakho, cross nahi, taaki ek trade poora wallet na le jaaye.

**Kab dhokha deta hai:** Fees poore size par lagti hai. 20x par 0.1 % fees tumhare margin ka 2 % hai.

**026 me:** T01 ka futures desk sirf paper par hai.
**Source:** seedha hisaab
