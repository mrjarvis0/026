# 026 ki rule book

**379 trading rules**, har ek poori detail me. Likha gaya: 2026-12-23.

- Kaunsa rule pass hua, kaunsa fail: [STATUS.md](STATUS.md)
- LuxAlgo Library ke saare 801 concepts ka hisaab: [CATALOG.md](CATALOG.md)
- App me: Market > neeche **Rules** tab. Coin select karte hi sab rules us coin se khud pooch liye jaate hain.

## Kahan se shuru karein

1. Pehle [10 · Risk aur exit](10-risk-and-exit.md). Sabse zaroori.
2. Phir [01 · Structure](01-structure.md) aur [02 · Liquidity](02-liquidity.md). Baaki sab inhi par bana hai.
3. Phir [09 · Setups](09-setups.md), jahan sab jud kar entry, stop aur target banta hai.
4. Aur [19 · Test ke rule](19-charts-ml-testing.md): kis rule par bharosa karna hai, ye yahi batata hai.

| File | Kya hai | Rules |
|---|---|---|
| [01 · Structure](01-structure.md) | Swing, trend, BOS, CHoCH, range, retest, H2/L2 | 18 |
| [02 · Liquidity](02-liquidity.md) | Equal highs/lows, sweep, SFP, kal ka high/low | 14 |
| [03 · Zones](03-zones.md) | FVG, order block, breaker, supply/demand, OTE, CCZ | 22 |
| [04 · Levels aur time](04-levels-and-time.md) | Support/resistance, fib, POC, killzone, hafte ka open | 14 |
| [05 · Candles](05-candles.md) | Hammer, engulfing, star, hikkake, The Strat | 36 |
| [06 · Chart patterns](06-chart-patterns.md) | Head & shoulders, triangle, flag, wedge, Wolfe wave | 28 |
| [07 · Indicators](07-indicators.md) | SMA, RSI, divergence, MACD, volume, CVD | 13 |
| [08 · Futures](08-futures.md) | Funding, open interest, liquidation, leverage | 7 |
| [09 · Setups](09-setups.md) | Poore plan: entry + stop + target | 12 |
| [10 · Risk aur exit](10-risk-and-exit.md) | Size, stop, fees, target, din ki had | 20 |
| [11 · Trend ke auzaar](11-trend-tools.md) | Ichimoku, ADX, SAR, GMMA, Weinstein stage | 20 |
| [12 · Oscillators](12-oscillators.md) | CCI, Williams %R, RSI-2, WaveTrend, KST | 26 |
| [13 · Hulchul](13-volatility.md) | Keltner, TTM squeeze, NR7, VCP, choppiness | 13 |
| [14 · Volume aur order flow](14-volume.md) | OBV, VWAP, CMF, climax, absorption, 80 % rule | 28 |
| [15 · Wyckoff aur Elliott](15-wyckoff-elliott.md) | Accumulation, spring, 5 lehar, zigzag, flat | 17 |
| [16 · Harmonic, pivot, Gann](16-harmonic-gann.md) | Gartley, Bat, Crab, Camarilla, CPR | 21 |
| [17 · Statistics aur samay](17-statistics-and-time.md) | Z-score, streak, Hurst, ORB, din aur ghanta | 27 |
| [18 · Options, sentiment, on-chain](18-options-sentiment-onchain.md) | Max pain, IV, breadth, MVRV, whale | 26 |
| [19 · Chart, ML, test ke rule](19-charts-ml-testing.md) | Renko, P&F, confluence, aur dhokhe se bachne ke rule | 17 |
| | **Kul** | **379** |

## Har rule kaise padhein

- **Kya hai:** ek line me matlab.
- **Pakka rule:** number ke saath, taaki bot aur aap dono ek hi jawab pao.
- **Kaise use karein** aur **Kab dhokha deta hai.**
- **026 me:** bana hai, naapa gaya hai, ya banana hai.
- **Source:** kahan se liya.

**Numbers ke baare me:** log ek hi rule ko alag tarah se bolte hain. Jahan source me pakka number nahi tha (jaise "0.2 ATR ke andar barabar"), wahan number maine chuna hai. Wo shuruaati number hain, test se pehle sahi nahi maane ja sakte. Test ke baad natija dekh kar unhe baar baar badalna mana hai, warna purane data par jhootha fayda dikhega.

## Ab tak ke test ka sach

| Kya | Natija | Report |
|---|---|---|
| Daily SMA50 trend (M01) | BTC, ETH, SOL par hold se behtar, par girawat bhi badi | `research/trend/` |
| FVG (Z02) | Fees ke baad loss: 15m -0.44 R, 1h -0.21 R, 4h -0.10 R | `research/fvg/` |
| CCZ (Z14) | Pakka fayda nahi | `research/ccz/` |
| Green run (M12) | Loss: 15m -0.52 R aur -0.38 R | `research/green_run/` |
| Breakout, flag, RSI, SMA20 (daily) | 171 coins, 50 shares, 20 currency: 64 test me se 0 pass | `research/setups/` |
| Retest (S10) | 15m par level 30 % tika, nakli level 27 % | `research/fvg/` |
| Dump ke baad khareed (P16) | 96 me se 0 rule fayde me | `research/eth_reversal/` |
| Sweep (L03) akela | 200 coins, fees ke baad loss: 1h -0.12 se -0.20 R, 4h -0.08 se -0.16 R | `research/liquidity/` |
| Sweep + tez candle + FVG (M03) | Lagbhag zero, fayda saabit nahi | `research/liquidity/` |
| Rules ko tune karna aur ML se jodna | Pehle saal +0.2 se +1.6 R, agle saal -0.07 se +0.21 R: 5 me se 0 pass | `research/rules/REPORT.md` |
| **Saare 232 disha wale rules, ek hi exam** | **200 coins, 2 saal, 626 test: 0 pass.** 1h par 121 rules fees ke baad nuksaan me | `research/rules/` |

**Seedhi baat:** zyada rules ka matlab zyada fayda nahi. 626 test me 0 pass hua. Sabse kareeb daily trend wale rules aaye (Supertrend, SMA50), par wo bhi saabit nahi. Rule book ka kaam hai ki aap chart saaf padho, aur hum ek-ek karke asli data par parkhein.

## 026 ke agents in rules par kaise chalte hain

1. **A009** har coin par 252 rules khud poochta hai (Market ka Rules tab). Baaki 127 ke aage kaaran likha hai.
2. **T01 (paper bot)** har naye trade se pehle rule book se poochta hai:
   - *Suraksha ke rule* **rok dete hain**: bina stop (R03), fees 0.1 R se zyada (R06), target 1.5 R se kam (R07), lagataar 3 haar (R12), kul khula risk 3 % se zyada (R13), wallet 20 % neeche (R16).
   - *Baaki rule gawah hain*: kaun haan bola, kaun na, trade ki diary me likha jaata hai, taaki baad me usse seekhein.
   - Sirf **pass** hua rule trade rok ya sujha sakta hai. Abhi koi pass nahi hai.
3. Naya rule sikhao: file me likho, code, exam, phir STATUS khud badlega.

## Security

- Rule book sirf **rok** sakti hai. Na order de sakti hai, na size badha sakti hai, na stop chhed sakti hai.
- Asli paise wala taala alag hai aur is kaam me chhua nahi gaya.
- Engine me na key hai, na internet, na file likhna. Ek test har baar code padh kar ye jaanchta hai.
- "Pass" kisi file me likh dene se nahi milta. Har baar exam ke number se dobara nikala jaata hai.
- Suraksha rule check na ho paaye to naya trade nahi hota.

## Rules wale platforms (2026-12-23 ko dhunde)

| Platform | Kya milta hai | Hum kaise use kar sakte hain |
|---|---|---|
| [LuxAlgo Library](https://www.luxalgo.com/library/) | 17 hisse, 800+ concepts, saaf likhe hue | **Mukhya source.** Likha hua text credit dekar free ([licence](https://www.luxalgo.com/library/license/)). Indicator ka code alag licence: bechna mana |
| [TradingView scripts](https://www.tradingview.com/scripts/) | [1 lakh se zyada](https://www.tradingview.com/blog/en/indicators-editors-picks-20161) public scripts (2020 ka number) | Vichar lene ke liye. Har script ka apna licence. Koi check nahi karta ki fayda deti hai |
| [smart-money-concepts](https://github.com/joshyattridge/smart-money-concepts) | FVG, BOS, CHoCH, order block, liquidity ka Python code | MIT licence, code bhi le sakte hain credit dekar |
| [ThePatternSite](https://thepatternsite.com/) | Bulkowski ke chart pattern ke aankde (shares) | Aap khud padho, website automatic padhne se rokti hai |
| [StockCharts ChartSchool](https://chartschool.stockcharts.com/) | Candle aur chart patterns ki free class | Padhne ke liye |
| [QuantConnect](https://www.quantconnect.com/docs/v2/writing-algorithms/strategy-library) + [Quantpedia](https://quantpedia.com/) | Research papers wali strategies, code ke saath | Vichar aur test ka tareeka |
| [Quantified Strategies](https://quantifiedstrategies.substack.com/p/100-free-trading-strategies) | 100 free strategy ideas, baaki paid | Number unke apne hain, khud test karna hoga |
| [Freqtrade strategies](https://github.com/freqtrade/freqtrade-strategies) | Crypto bot ki strategies | GPL-3.0 licence, isliye code copy nahi, sirf vichar |
| [Wealth-Lab](https://www.wealth-lab.com/) | Unke hisaab se hazaaron strategies | Paid software, daava check nahi kiya |

**Kya nahi hai:** ThePatternSite ke aankde (website automatic padhna rokti hai, isliye nahi liye; aap khud padh sakte ho) aur TradingView ki 1 lakh scripts (wo code hain, rules nahi).

Credit: zyada tar definitions [LuxAlgo Library](https://www.luxalgo.com/library/) se samajh kar apne shabdon me likhi hain. Kisi bhi rule ko trading ki salaah mat samjho.
