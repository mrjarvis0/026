# 18 · Options, sentiment aur on-chain

Ye rule price ke bahar ka data maangte hain. Jahan data hamare paas nahi hai wahan saaf likha hai kahan se aa sakta hai. Bina data ke 026 in par **chup** rehta hai, andaaza nahi lagata.

---

## U01 · Max pain
**Kya hai:** Wo price jahan options kharidne walon ka sabse zyada nuksaan ho.

**Pakka rule**
1. Har strike par: agar price wahan band ho to sab call + put ka kul paisa
2. Sabse kam paisa jahan = max pain

**Kaise use karein:** Expiry ke din, sirf BTC/ETH.

**Kab dhokha deta hai:** Price ka wahan khichna saabit nahi.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: max pain](https://www.luxalgo.com/library/concept/max-pain/)

---

## U02 · Put/Call ratio
**Kya hai:** Daar ka naap.

**Pakka rule**
1. Put ka volume / call ka volume
2. 1 se bahut upar = daar, 0.5 se neeche = laalach

**Kaise use karein:** Sire par ulta socho.

**Kab dhokha deta hai:** Bade log put bechte bhi hain, matlab ulta ho sakta hai.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: put call ratio](https://www.luxalgo.com/library/concept/put-call-ratio/)

---

## U03 · IV rank
**Kya hai:** Options mehenge hain ya saste.

**Pakka rule**
1. (aaj ka IV - saal ka low) / (saal ka high - low) × 100
2. 80 se upar = bahut hulchul ki ummeed

**Kaise use karein:** K07 ke saath.

**Kab dhokha deta hai:** Disha nahi batata.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: implied volatility](https://www.luxalgo.com/library/concept/implied-volatility/)

---

## U04 · IV term structure
**Kya hai:** Paas ki expiry door wali se mehengi hai kya.

**Pakka rule**
1. Paas ka IV > door ka IV = abhi koi khatra dikh raha hai

**Kaise use karein:** Chetavni.

**Kab dhokha deta hai:** Badi khabar se pehle hamesha aisa hota hai.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: vix term structure](https://www.luxalgo.com/library/concept/vix-term-structure/)

---

## U05 · Skew / risk reversal
**Kya hai:** Girawat ka bima mehenga ya tezi ka ticket.

**Pakka rule**
1. 25-delta call IV - put IV
2. Minus = log girawat se dar rahe

**Kaise use karein:** Bheed ka mizaaj.

**Kab dhokha deta hai:** Shares me hamesha minus rehta hai, crypto me badalta hai.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: skew index](https://www.luxalgo.com/library/concept/skew-index/), [LuxAlgo Library: risk reversals](https://www.luxalgo.com/library/concept/risk-reversals/)

---

## U06 · Gamma exposure (GEX)
**Kya hai:** Option bechne wale price ko thaamenge ya dhakelenge.

**Pakka rule**
1. Har option: gamma × open interest × price² × 1 %, call plus put minus
2. Plus = shaant, minus = tez chaal

**Kaise use karein:** Hulchul ka andaaza.

**Kab dhokha deta hai:** "Dealer ne kya becha" ye andaaza hai, data nahi.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: gamma exposure](https://www.luxalgo.com/library/concept/gamma-exposure/)

---

## U07 · Strike wall
**Kya hai:** Jis strike par sabse zyada open interest.

**Pakka rule**
1. Sabse bada call OI = upar ki deewar, sabse bada put OI = neeche ki

**Kaise use karein:** Level ki tarah.

**Kab dhokha deta hai:** F06 ki deewar jaisi hi baat.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: option strike walls](https://www.luxalgo.com/library/concept/option-strike-walls/)

---

## U08 · Expected move
**Kya hai:** Bazaar khud kitni chaal ki ummeed kar raha hai.

**Pakka rule**
1. Price × IV × √(din / 365)
2. Usse door ka target usi din mat rakho

**Kaise use karein:** Target ko asli rakhne ke liye.

**Kab dhokha deta hai:** Moti poonch (N12).

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: expected move](https://www.luxalgo.com/library/concept/expected-move/)

---

## B01 · Kitne coin apne average ke upar
**Kya hai:** Poora bazaar saath hai ya sirf BTC.

**Pakka rule**
1. Top 200 me se kitne % SMA50 ke upar
2. 70 % se upar = sab saath, 30 % se neeche = sab kamzor

**Kaise use karein:** Naya long lene se pehle.

**Kab dhokha deta hai:** 80 % ke upar aksar thakaan.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: percent stocks above 20 50 200 day ma](https://www.luxalgo.com/library/concept/percent-stocks-above-20-50-200-day-ma/)

---

## B02 · Advance / decline
**Kya hai:** Aaj kitne chadhe, kitne gire.

**Pakka rule**
1. Chadhne wale - girne wale, roz ka jod

**Kaise use karein:** B01 jaisa.

**Kab dhokha deta hai:** Stablecoin aur mare hue coin hata kar ginno.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: advance decline internals](https://www.luxalgo.com/library/concept/advance-decline-internals/)

---

## B03 · Naye high / naye low
**Kya hai:** Kitne coin saal ke high par, kitne low par.

**Pakka rule**
1. 52 hafte ke naye high - naye low

**Kaise use karein:** Bade trend ki sehat.

**Kab dhokha deta hai:** Crypto me zyada tar coin low par hi rehte hain.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: new highs new lows](https://www.luxalgo.com/library/concept/new-highs-new-lows/)

---

## B04 · Breadth thrust (Zweig)
**Kya hai:** 10 din me bazaar mara hua se zinda.

**Pakka rule**
1. Chadhne wale / kul ka EMA10
2. 10 din me 0.40 ke neeche se 0.615 ke upar = bullish

**Kaise use karein:** Kam milta hai, isliye mashhoor.

**Kab dhokha deta hai:** Shares ke 1000+ naam ke liye bana.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: breadth thrusts](https://www.luxalgo.com/library/concept/breadth-thrusts/)

---

## B05 · BTC ke mukable taakat
**Kya hai:** Coin BTC se tez hai ya sust.

**Pakka rule**
1. Coin ka price / BTC ka price
2. Ye number apne SMA50 ke upar = up, neeche = down

**Kaise use karein:** Kharidna ho to majboot wala, bechna ho to kamzor wala.

**Kab dhokha deta hai:** Majboot coin girawat me aakhir me girta hai, par zor se.

**026 me:** Code bana hai (lagataar ek taraf batata hai). Exam ka natija: [STATUS.md](STATUS.md).
**Source:** [LuxAlgo Library: relative strength comparative](https://www.luxalgo.com/library/concept/relative-strength-comparative/)

---

## B06 · BTC dominance
**Kya hai:** Poore crypto me BTC ka hissa.

**Pakka rule**
1. BTC market cap / kul market cap
2. Badh raha = altcoin se paisa BTC me

**Kaise use karein:** Altcoin ka long tabhi jab dominance gir rahi ho.

**Kab dhokha deta hai:** Naye coin aur stablecoin hisaab bigaadte hain.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: crypto dominance](https://www.luxalgo.com/library/concept/crypto-dominance/)

---

## B07 · Fear & Greed index
**Kya hai:** 0 se 100, daar se laalach.

**Pakka rule**
1. 25 se neeche = bahut daar, 75 se upar = bahut laalach

**Kaise use karein:** Sire par ulta socho.

**Kab dhokha deta hai:** Mandi me mahino tak "bahut daar" rehta hai.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: fear and greed index](https://www.luxalgo.com/library/concept/fear-and-greed-index/)

---

## B08 · Exchange me coin aana-jaana
**Kya hai:** Coin exchange par aaya = bechne ki taiyaari?

**Pakka rule**
1. Netflow = andar - bahar
2. Bada andar = bechne ka dabav ho sakta hai

**Kaise use karein:** A001 ka kaam.

**Kab dhokha deta hai:** Exchange apne hi wallet badalte rehte hain.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: exchange and stablecoin flows](https://www.luxalgo.com/library/concept/exchange-and-stablecoin-flows/)

---

## B09 · Stablecoin ka bahav
**Kya hai:** Kharidne ka paisa aa raha hai ya ja raha.

**Pakka rule**
1. USDT/USDC ki kul supply aur exchange par balance
2. Badhna = baarood jama

**Kaise use karein:** A003 ke paas peg aur supply ka kuch hissa hai.

**Kab dhokha deta hai:** Paisa aane ka matlab turant kharidna nahi.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: exchange and stablecoin flows](https://www.luxalgo.com/library/concept/exchange-and-stablecoin-flows/)

---

## B10 · MVRV
**Kya hai:** Market cap / sabne jis price par kharida uska jod.

**Pakka rule**
1. 1 se neeche = average log nuksaan me, 3.5 se upar = bahut fayde me

**Kaise use karein:** Saalon ke chakkar ke liye, sirf BTC/ETH.

**Kab dhokha deta hai:** Paid data.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: mvrv](https://www.luxalgo.com/library/concept/mvrv/)

---

## B11 · NVT
**Kya hai:** Crypto ka P/E ratio.

**Pakka rule**
1. Market cap / roz ka on-chain lena-dena

**Kaise use karein:** Bade samay ke liye.

**Kab dhokha deta hai:** Zyada lena-dena ab chain ke bahar hota hai.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: nvt ratio](https://www.luxalgo.com/library/concept/nvt-ratio/)

---

## B12 · SOPR
**Kya hai:** Aaj hile coin fayde me bike ya nuksaan me.

**Pakka rule**
1. 1 se upar = fayda, 1 par baar baar tikna = tezi

**Kaise use karein:** BTC ke liye.

**Kab dhokha deta hai:** Paid data.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: sopr](https://www.luxalgo.com/library/concept/sopr/)

---

## B13 · Whale wallet
**Kya hai:** Bade wallet kya kar rahe hain.

**Pakka rule**
1. Bada wallet exchange par bheje = dhyan do

**Kaise use karein:** A001 ka kaam.

**Kab dhokha deta hai:** Akela kabhi signal nahi. Label galat bhi hote hain.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: whale wallet tracking](https://www.luxalgo.com/library/concept/whale-wallet-tracking/)

---

## B14 · COT report
**Kya hai:** CME futures me bade fund kis taraf.

**Pakka rule**
1. Har shukravar aata hai
2. 3 saal ki range me net position kahan

**Kaise use karein:** Bade samay ke liye.

**Kab dhokha deta hai:** 3 din purana data.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: cot analysis](https://www.luxalgo.com/library/concept/cot-analysis/)

---

## B15 · Dollar (DXY)
**Kya hai:** Dollar majboot to crypto kamzor?

**Pakka rule**
1. DXY aur BTC ka rolling rishta
2. Rishta -0.5 se neeche ho tabhi dhyan do

**Kaise use karein:** Mat karo: naap me kuch nahi nikla.

**Kab dhokha deta hai:** Rishta aata-jaata rehta hai: 1,738 me se sirf 12 % dino me -0.5 se neeche tha.

**026 me:** Naapa (2026-12-26), code nahi: rishta ho tab bhi aaj ke dollar se kal ka Bitcoin 47 % baar sahi, yaani sikka uchhalne jaisa (`research/macro/REPORT.md`).
**Source:** [LuxAlgo Library: dxy correlation regimes](https://www.luxalgo.com/library/concept/dxy-correlation-regimes/)

---

## B16 · Exchange ke beech price ka fark
**Kya hai:** Ek exchange par mehenga, dusre par sasta.

**Pakka rule**
1. (A - B) / B × 100
2. Aam se bahut bada = kahin deposit/withdraw band hai

**Kaise use karein:** A013 yahi dekhta hai.

**Kab dhokha deta hai:** Fark dikhna matlab kamai nahi, nikaalna aksar band hota hai.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: cross exchange price spread](https://www.luxalgo.com/library/concept/cross-exchange-price-spread/)

---

## B17 · Power law / rainbow chart
**Kya hai:** BTC ka log-log seedhi line.

**Pakka rule**
1. log(price) = a + b × log(umar)

**Kaise use karein:** Mat use karo trade ke liye.

**Kab dhokha deta hai:** 10 saal ke data par line lagana aasaan hai. Koi wajah nahi ki kal bhi chale.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: power law growth curves](https://www.luxalgo.com/library/concept/power-law-growth-curves/)

---

## B18 · Liquidation cluster
**Kya hai:** Kis price par leverage wale kat-enge.

**Pakka rule**
1. Andaaza: naye OI ka price ± leverage ke hisaab se doori

**Kaise use karein:** F03 aur L01 ke saath.

**Kab dhokha deta hai:** Heatmap wali website bhi andaaza hi lagati hain, asli data kisi ke paas nahi.

**026 me:** Code nahi hai, wajah [STATUS.md](STATUS.md) me.
**Source:** [LuxAlgo Library: liquidation clusters](https://www.luxalgo.com/library/concept/liquidation-clusters/)
