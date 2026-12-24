# T05 Algo Desk - rulebook (DRAFT)

Date: 2026-12-22. Status: draft with the operator's first changes (rev 2). The desk itself is not built. The size,
coin-price, timeframe and wallet rules are already in T01's paper code (15 m also in T03 and T04).
Name "T05 Algo Desk" is a working name.

## Maqsad
Ek desk, kai bots, har bot ka ek kaam. Paper money par saboot jama karna ki kaunsi strategy kharche ke baad
kamati hai. Jo saabit na ho wo band.

## Goals / non-goals / anti-goals
- Goal: har signal aur trade ka hisaab (gross, kharcha, net), strategy-wise faisla.
- Non-goal: real order. T01 ka real engine aur gate jaisa hai waisa, haath nahi lagega.
- Anti-goal: trade ginti badhana; bot ka apne rules khud badalna; profit ka vaada.

## Teen raaste
| Raasta | Fayda | Nuksaan |
|---|---|---|
| A. Sab kuch naya | saaf shuruaat | T01/T03/T04 dobara banega, saboot wahi rahega |
| **B. Ek desk, purane hisse bots (meri salah)** | kam naya code, ek rulebook, ek scoreboard | purane code ki seemayein saath aayengi |
| C. Bahar ka framework (freqtrade GPL-3.0, hummingbot Apache-2.0) | exchange plumbing tayyar | 4 GB RAM par doosra system; GPL code copy nahi kar sakte |

## Bots
"Bot" = ek process ke andar ek module, alag program nahi (laptop 4 GB).

| # | Bot | Kab | Kaam | Kahan se |
|---|---|---|---|---|
| 1 | Data | har second | price, book, funding, OI | A005 |
| 2 | Watchdog | har minute | data/service band to nayi trade band | supervisor |
| 3 | Mausam | roz 05:30 IST (daily close) | har coin: trend upar/neeche, hulchal | A005 turbulence + SMA50 |
| 4 | Khabar Guard | har 2 min | delisting/wallet/maintenance: buy block, khuli trade band | A015 |
| 5 | Trend | roz ek baar | S1 | research/trend |
| 6 | Delisting | announcement par | S2 | A015 |
| 7 | Arbitrage | har 3 s | S3 | A013 |
| 8 | Lab (shadow) | signal par | naye idea sirf likhta hai, paisa nahi | T03 lab, direction15, ETH scanner |
| 9 | Kharcha Gate | har order se pehle | R9 | naya |
| 10 | Risk Boss | har order se pehle + har second | R1-R8, veto | naya |
| 11 | Paper Trader | order par | fee + slippage ke saath nakli fill | T01 paper engine |
| 12 | Munshi | har signal/trade | kyun, us waqt ka data, nateeja | T01 `entry_context` + journal |
| 13 | Judge | roz / hafte | scoreboard, strategy pause | `bootstrap.study` |
| 14 | Reporter | raat ko | ek chhota Hindi report, problems pehle | app |

Order ka raasta: Strategy bot -> Khabar Guard -> Kharcha Gate -> Risk Boss -> Paper Trader -> Munshi.
Koi bot is line ko bypass nahi karta.

## Rules (number bolkar badlo)

### Risk
- R1 Paper wallet: 10 USDT (spot aur futures alag-alag). *Aapka badlaav; code mein hai.*
- R2 Ek trade ka max nuksaan: wallet ka 1% (fee samet). Stop ke paar gap ho to is se zyada ho sakta hai. *Code mein hai.*
- R3 Din mein 3% nuksaan = aaj nayi trade band.
- R4 Hafte mein 6% = hafta band.
- R5 Peak se 15% girawat = desk OFF, sirf aap chalu karoge.
- R6 Kai trades ek saath (T01 spot max 3, futures max 5), ek coin par 1. *Aapka badlaav; "same disha 2%" hata diya.*
  Spot bot har band candle par sabhi 1 USDT minimum wale coins dekhta hai (2026-12-23); sabse zyada score pehle, 3 tak.
- R7 Leverage 1x (hard max 2x).
- R8 Stop-loss entry ke saath; nuksaan wali trade mein aur paisa nahi; martingale kabhi nahi.
  Bot Stop par bhi stop-loss/target chalte rahenge; Stop sirf nayi kharid rokta hai. *Aapka rule 2026-12-23; T01 code mein.*
- R8a Trade band hone ke baad wahi coin agli candle se pehle nahi. *Aapka rule 2026-12-23; T01 spot code mein.*

### Trade lene ke
- R9 Target move >= 3 x kul kharcha (fee + slippage + funding), warna trade nahi.
  T01 spot paper: spread bhi kharche mein; khareed ask par, bikri bid par (2026-12-23). 29 coins ka spread 0.02% se 0.52%.
- R9a Koi trade quota nahi. Signal nahi to trade nahi.
- R9c 15 min se chhota time frame nahi. *Aapka rule; T01, T03, T04 mein code hai.*
- R9d Sirf wo coin jiski price wallet ki capital se kam ho (10 USDT wallet = 10 USDT se sasta coin). *Aapka rule; code mein.*
  Note: sasta coin zyada kamayi nahi deta; faisla percent chaal se hota hai, aur sasti coins aksar zyada tez aur risky hain.
- R9e Ek trade mein capital ka max 10%. 100 munafe wali trades ke baad max 26%. *Aapka rule; code mein.*
  Note: ginti "munafe wali trades" ki hai, net kamayi ki nahi; nuksaan wala bot bhi 100 jeet tak pahunch sakta hai.
- R9f Exchange ke minimum order se chhoti trade nahi. 10% minimum se thoda kam pade to minimum tak badhao, par
  capital ke 12% se zyada nahi (warna pehle hi nuksaan ke baad trading band ho jaati). *Maine joda; badal sakte ho.*
- R9b Data 5 s se purana to nayi trade nahi.

### Strategies
- R10 S1 Trend: daily close 50-din average ke upar = kharido, neeche = becho. Test sirf BTC/ETH/SOL par hua hai, aur
  teeno 10 USDT se mehenge hain, isliye **10 USDT wallet par S1 band**. Saste coins par ye rule test nahi hua.
- R11 S2 Delisting short: Binance delisting announcement, perp ho to, 60 s baad entry, 24 h baad exit, stop 10%,
  funding gino. Test ke niyam pehle likhe jayenge. **10 USDT par band:** futures ka minimum order 5 USDT hai, 10% sirf 1 USDT.
- R12 S3 Arbitrage: sirf contract-verified coin, 50 USDT per trade, 3 s baad dobara book check, withdrawal/rebalance
  kharcha ghatao, sirf wo exchange jo aap India se kanooni use kar sakte ho. **10 USDT par band** (50 USDT probe).

### Saboot
- R13 Seedhi: Shadow -> Paper -> Real. Upar jaane ke liye pehle se likha test, anjaan data, kharche ke baad.
- R14 30 band trades se kam = koi faisla nahi.
- R15 Saboot ke saath haar (n>=30, t<=-2) = strategy 7 din pause.
- R16 Har strategy ka muqabla "kuch na karo / bas pakde raho" se.
- R17 Bot rule nahi badalta; sirf suggestion, faisla aapka.
- R18 Real paisa: maujooda gate + aapka apna switch. Ye rulebook use nahi chhoota.

## Saboot jo is draft ke peeche hai (22 Dec 2026)
- Paper: T01 spot 29 trades, 5 jeet, -27.42 USDT; futures 58 band, 24 jeet, -31.16 USDT.
- Binance, 10 coins, pichhli 1000 candles, median |open->close|: 1m 0.041%, 5m 0.083%, 15m 0.158%, 1h 0.400%,
  4h 0.594%, 1d 2.271%. Round trip taker: spot 0.20%, futures 0.10% (slippage alag).
- Funding, 365 din, short ko mila: BTC 3.5%, ETH 2.4%, SOL 0.1% saalana (gross). Isliye carry bot nahi.
- A013: 12.8 observed ghante, 421 confirmed episodes, 364 confirm par positive; har route/ghante ek: 173,
  +51.21 USDT (50 USDT probe). Kalpnik: fill nahi hui, withdrawal fee nahi ghati, dono exchange par maal chahiye.
- Trend: research/trend/REPORT.md. T01 vote: research/t01_study/REPORT.md (koi threshold nahi kamata).

## 10 USDT par aaj kya chal sakta hai
Sirf T01 ka spot "vote" signal, un 29 Binance spot coins par jinka minimum order 1 USDT hai (DOGE, PEPE, SHIB,
BONK jaisi). Us vote mein koi saabit edge nahi (research/t01_study). Futures desk scan karega par order 5 USDT se
chhota hone se refuse karega. Futures chahiye to faisla: leverage 5x (margin 1 USDT, order 5 USDT, 2% stop = 1%
nuksaan), ya badi capital.

## Dusron ki galtiyan, hamare niyam
38 AI bots ka asli record (research/alpha_arena/REPORT.md): 38 mein 5 fayde mein; fee se pehle bhi -75,863 USD.

| Galti | Aankda | Hamara niyam | T01 code mein? |
|---|---|---|---|
| Ek trade mein bada nuksaan hone dena | kul nuksaan ka 48% "1% line" ke paar | R2 1% + R8 stop | haan |
| Bada size / leverage bina saboot | har trade nuksaan: 0.26x tak -1$, 3x-10x -64$ | R7, R9e | haan |
| Haarti position mein aur daalna | aisi trades 21%, nuksaan 56% (pakka kaaran nahi) | R8, R6 ek coin par 1 | haan |
| Bahut trading, fee | fee 42,997$; zyada trade wale 19 mein 1 fayde mein | R9, R9a | fee gate haan |
| Chhoti hold | 15 min se kam: jeet 25% | R9c | haan (chart 15m) |
| Girte bazaar mein zyada long | 76% trades long | Mausam bot | nahi |
| Signal mein edge hi nahi | fee se pehle bhi ghaata | R13, R15, R16 | hisaab haan, hamara vote bhi saabit nahi |

Abhi code mein nahi: R4 (hafte ka 6%), R5 (15% par desk OFF).

## Khule sawaal
- Aap India se trade karte ho? Spot crypto: 30% + cess, 1% TDS, loss set-off nahi. Futures ka tax tay nahi. CA se poochho.
- R18 ka gate 70% accuracy maangta hai; trend strategy aam taur par kam baar jeetti hai, to S1 use shayad kabhi paar
  na kare. Gate badalna alag faisla (ADR) hoga, is kaam ka hissa nahi.
- A013 `cli report` Windows console par UnicodeEncodeError se girta hai (PYTHONIOENCODING=utf-8 se chalta hai).

## Banane ka kram (approval ke baad, plan alag likha jayega)
1. Desk + Risk Boss + Kharcha Gate + Munshi. 2. Trend + Delisting. 3. Arbitrage paper. 4. Judge + Reporter + app page.
