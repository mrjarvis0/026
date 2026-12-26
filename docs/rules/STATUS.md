# Har rule ka haal

Ye file `research/rules/publish.py` khud banata hai, haath se mat badlo.

- Book me **379 rules**. Code me **252**: 232 disha batate hain, 20 sirf halat. Baaki 127 ka kaaran neeche likha hai.
- **Exam:** har disha wala rule, 200 coins, 2 saal, 1h / 4h / 1d, fees jod kar. Sabka trade ek jaisa: stop 2 ATR, target 4 ATR.
- **Natija:** PASS 0, nuksaan 140, fayda saabit nahi 493, misaal kam 35 (rule × timeframe).
- **Trade ka ishara dene ka haq:** abhi kisi rule ko nahi. PASS hone par bhi sirf paper.
- `R` = ek trade me lagaya risk. Number = fees ke baad har trade ka average.


## Market structure

| Rule | Naam | Kaam | 1h | 4h | 1d |
|---|---|---|---|---|---|
| [S01](01-structure.md) | Swing high aur swing low | naksha | Chart par A009 khud banata hai ya aap dekhte ho; ye jagah hai, signal nahi: swing: sab rules isi par bane hain | | |
| [S02](01-structure.md) | HH, HL, LH, LL | code: ek candle par | -0.05 R, nuksaan | -0.03 R, fayda saabit nahi | +0.12 R, fayda saabit nahi |
| [S03](01-structure.md) | Trend | code: lagataar | -0.04 R, nuksaan | -0.03 R, fayda saabit nahi | +0.12 R, fayda saabit nahi |
| [S04](01-structure.md) | BOS (Break of Structure): trend jaari | code: ek candle par | -0.05 R, fayda saabit nahi | -0.04 R, fayda saabit nahi | +0.03 R, fayda saabit nahi |
| [S05](01-structure.md) | CHoCH / MSS (Change of Character): trend palatne ka pehla ishara | code: ek candle par | -0.05 R, nuksaan | +0.01 R, fayda saabit nahi | +0.15 R, fayda saabit nahi |
| [S06](01-structure.md) | Internal aur external structure | code: ek candle par | +0.02 R, fayda saabit nahi | +0.08 R, fayda saabit nahi | +0.11 R, fayda saabit nahi |
| [S07](01-structure.md) | Strong aur weak swing | naksha | Chart par A009 khud banata hai ya aap dekhte ho; ye jagah hai, signal nahi: sirf naam dene ka rule | | |
| [S08](01-structure.md) | Range (sideways) | code: halat | disha nahi batata, isliye exam nahi | | |
| [S09](01-structure.md) | False breakout / deviation (jhootha breakout) | code: ek candle par | -0.03 R, nuksaan | -0.02 R, fayda saabit nahi | -0.08 R, fayda saabit nahi |
| [S10](01-structure.md) | Breakout ke baad retest | code: ek candle par | -0.05 R, nuksaan | -0.01 R, fayda saabit nahi | +0.09 R, fayda saabit nahi |
| [S11](01-structure.md) | 1-2-3 reversal | code: ek candle par | -0.03 R, fayda saabit nahi | -0.02 R, fayda saabit nahi | +0.15 R, fayda saabit nahi |
| [S12](01-structure.md) | Bade timeframe se chhote par (top-down) | code: lagataar | -0.06 R, nuksaan | +0.03 R, fayda saabit nahi | -0.05 R, fayda saabit nahi |
| [S13](01-structure.md) | Williams fractal tootna | code: ek candle par | -0.03 R, nuksaan | -0.02 R, fayda saabit nahi | +0.09 R, fayda saabit nahi |
| [S14](01-structure.md) | Measured move | code: ek candle par | -0.05 R, nuksaan | -0.06 R, fayda saabit nahi | +0.06 R, fayda saabit nahi |
| [S15](01-structure.md) | Level ki taraf sikudna | doosre rule me | Doosra rule yahi kaam karta hai: P05 | | |
| [S16](01-structure.md) | H2 / L2 (Al Brooks) | code: ek candle par | -0.03 R, fayda saabit nahi | -0.00 R, fayda saabit nahi | +0.13 R, fayda saabit nahi |
| [S17](01-structure.md) | Livermore pivotal point | code: ek candle par | +0.03 R, fayda saabit nahi | +0.08 R, fayda saabit nahi | +0.16 R, fayda saabit nahi |
| [S18](01-structure.md) | Parabolic chaal | code: halat | disha nahi batata, isliye exam nahi | | |

## Liquidity

| Rule | Naam | Kaam | 1h | 4h | 1d |
|---|---|---|---|---|---|
| [L01](02-liquidity.md) | Liquidity level (BSL aur SSL) | naksha | Chart par A009 khud banata hai ya aap dekhte ho; ye jagah hai, signal nahi: Liquidity button | | |
| [L02](02-liquidity.md) | Equal highs / equal lows (strong liquidity) | naksha | Chart par A009 khud banata hai ya aap dekhte ho; ye jagah hai, signal nahi: Liquidity button | | |
| [L03](02-liquidity.md) | Liquidity sweep (jhootha tootna) | code: ek candle par | -0.07 R, nuksaan | -0.03 R, nuksaan | -0.05 R, fayda saabit nahi |
| [L04](02-liquidity.md) | Swing Failure Pattern (SFP) | code: ek candle par | -0.09 R, nuksaan | -0.06 R, fayda saabit nahi | -0.12 R, fayda saabit nahi |
| [L05](02-liquidity.md) | Session liquidity (Asia, London, New York) | code: ek candle par | -0.06 R, nuksaan | - | - |
| [L06](02-liquidity.md) | Kal ka high/low (PDH, PDL) aur hafte ka high/low (PWH, PWL) | code: ek candle par | -0.07 R, nuksaan | -0.03 R, nuksaan | - |
| [L07](02-liquidity.md) | Inducement (IDM, chaara) | code nahi: marzi ka naap | Definition me itni chhoot hai ki do log alag jawab denge, isliye code nahi | | |
| [L08](02-liquidity.md) | Trendline liquidity | code nahi: marzi ka naap | Definition me itni chhoot hai ki do log alag jawab denge, isliye code nahi | | |
| [L09](02-liquidity.md) | Judas swing | code: ek candle par | -0.08 R, nuksaan | - | - |
| [L10](02-liquidity.md) | Turtle Soup (20 din ka jhootha breakout) | code: ek candle par | -0.06 R, nuksaan | -0.03 R, fayda saabit nahi | -0.15 R, fayda saabit nahi |
| [L11](02-liquidity.md) | Draw on liquidity (price kahan ja raha hai) | target / naap | Target ya naap batata hai, disha nahi | | |
| [L12](02-liquidity.md) | Spring aur upthrust (Wyckoff) | code: ek candle par | -0.13 R, nuksaan | -0.07 R, fayda saabit nahi | -0.25 R, misaal kam |
| [L13](02-liquidity.md) | Andar aur bahar ki liquidity | naksha | Chart par A009 khud banata hai ya aap dekhte ho; ye jagah hai, signal nahi: PDH/PDL aur FVG pehle se dikhte hain | | |
| [L14](02-liquidity.md) | Aasaan aur mushkil rasta (LRLR / HRLR) | code nahi: marzi ka naap | Definition me itni chhoot hai ki do log alag jawab denge, isliye code nahi | | |

## Zones

| Rule | Naam | Kaam | 1h | 4h | 1d |
|---|---|---|---|---|---|
| [Z01](03-zones.md) | Displacement (tez chaal) | code: ek candle par | -0.04 R, nuksaan | -0.01 R, fayda saabit nahi | +0.13 R, fayda saabit nahi |
| [Z02](03-zones.md) | Fair Value Gap (FVG) | code: ek candle par | -0.02 R, fayda saabit nahi | -0.00 R, fayda saabit nahi | +0.09 R, fayda saabit nahi |
| [Z03](03-zones.md) | FVG ki haalat | code: ek candle par | -0.03 R, nuksaan | -0.02 R, fayda saabit nahi | +0.06 R, fayda saabit nahi |
| [Z04](03-zones.md) | Inversion FVG (IFVG) | code: ek candle par | -0.03 R, nuksaan | +0.00 R, fayda saabit nahi | +0.07 R, fayda saabit nahi |
| [Z05](03-zones.md) | Balanced Price Range (BPR) | code: ek candle par | -0.03 R, fayda saabit nahi | -0.02 R, fayda saabit nahi | +0.07 R, fayda saabit nahi |
| [Z06](03-zones.md) | Order Block (OB) | code: ek candle par | -0.05 R, nuksaan | -0.01 R, fayda saabit nahi | +0.12 R, fayda saabit nahi |
| [Z07](03-zones.md) | Breaker block | code: ek candle par | -0.04 R, nuksaan | +0.02 R, fayda saabit nahi | -0.04 R, fayda saabit nahi |
| [Z08](03-zones.md) | Mitigation block | code: ek candle par | -0.04 R, fayda saabit nahi | -0.09 R, fayda saabit nahi | -0.01 R, misaal kam |
| [Z09](03-zones.md) | Rejection block | code: ek candle par | -0.09 R, nuksaan | -0.04 R, fayda saabit nahi | -0.13 R, nuksaan |
| [Z10](03-zones.md) | Supply aur demand zone | code: ek candle par | -0.05 R, nuksaan | -0.02 R, fayda saabit nahi | +0.05 R, fayda saabit nahi |
| [Z11](03-zones.md) | Premium aur discount | code: lagataar | -0.03 R, nuksaan | -0.01 R, fayda saabit nahi | -0.04 R, fayda saabit nahi |
| [Z12](03-zones.md) | Optimal Trade Entry (OTE) | code: ek candle par | -0.06 R, nuksaan | -0.02 R, fayda saabit nahi | +0.05 R, fayda saabit nahi |
| [Z13](03-zones.md) | CISD (Change in State of Delivery) | code: ek candle par | -0.04 R, nuksaan | -0.01 R, fayda saabit nahi | +0.03 R, fayda saabit nahi |
| [Z14](03-zones.md) | CCZ (aapka apna rule: Counter Candle Zone) | code: ek candle par | -0.02 R, fayda saabit nahi | -0.03 R, fayda saabit nahi | +0.06 R, fayda saabit nahi |
| [Z15](03-zones.md) | Propulsion block | code nahi: marzi ka naap | Definition me itni chhoot hai ki do log alag jawab denge, isliye code nahi | | |
| [Z16](03-zones.md) | Volume imbalance | code: ek candle par | -0.04 R, nuksaan | -0.01 R, fayda saabit nahi | +0.15 R, fayda saabit nahi |
| [Z17](03-zones.md) | Implied FVG | code nahi: marzi ka naap | Definition me itni chhoot hai ki do log alag jawab denge, isliye code nahi | | |
| [Z18](03-zones.md) | New day / new week opening gap | code nahi: data nahi | Iska data hamare paas nahi hai: CME futures | | |
| [Z19](03-zones.md) | Gap ka 50 % (CE) | code: ek candle par | -0.04 R, nuksaan | -0.01 R, fayda saabit nahi | +0.02 R, fayda saabit nahi |
| [Z20](03-zones.md) | Bina wick wali candle | code: ek candle par | -0.06 R, nuksaan | -0.03 R, fayda saabit nahi | -0.07 R, fayda saabit nahi |
| [Z21](03-zones.md) | Reclaimed order block | code nahi: marzi ka naap | Definition me itni chhoot hai ki do log alag jawab denge, isliye code nahi | | |
| [Z22](03-zones.md) | Standard deviation projection | target / naap | Target ya naap batata hai, disha nahi | | |

## Levels aur time

| Rule | Naam | Kaam | 1h | 4h | 1d |
|---|---|---|---|---|---|
| [V01](04-levels-and-time.md) | Support aur resistance zone | code: ek candle par | -0.11 R, nuksaan | -0.08 R, nuksaan | -0.15 R, fayda saabit nahi |
| [V02](04-levels-and-time.md) | Role reversal (resistance ban gaya support) | code: ek candle par | -0.04 R, fayda saabit nahi | +0.01 R, fayda saabit nahi | +0.10 R, fayda saabit nahi |
| [V03](04-levels-and-time.md) | Level par kya hua, 4 naam | code: ek candle par | -0.04 R, fayda saabit nahi | -0.01 R, fayda saabit nahi | +0.15 R, fayda saabit nahi |
| [V04](04-levels-and-time.md) | Level taaza hai ya ghisa hua | naksha | Chart par A009 khud banata hai ya aap dekhte ho; ye jagah hai, signal nahi: zone ke touch ki ginti | | |
| [V05](04-levels-and-time.md) | Round number | naksha | Chart par A009 khud banata hai ya aap dekhte ho; ye jagah hai, signal nahi: round number ki line | | |
| [V06](04-levels-and-time.md) | Monday range | code: ek candle par | -0.03 R, fayda saabit nahi | +0.01 R, fayda saabit nahi | - |
| [V07](04-levels-and-time.md) | Fibonacci pullback aur golden pocket | code: ek candle par | -0.06 R, nuksaan | -0.02 R, fayda saabit nahi | +0.06 R, fayda saabit nahi |
| [V08](04-levels-and-time.md) | Fibonacci extension (target) | target / naap | Target ya naap batata hai, disha nahi | | |
| [V09](04-levels-and-time.md) | Volume profile aur POC | code: ek candle par | -0.02 R, fayda saabit nahi | - | - |
| [V10](04-levels-and-time.md) | Killzone (kab trade dekhna hai) | code: halat | disha nahi batata, isliye exam nahi | | |
| [V11](04-levels-and-time.md) | Hafte aur mahine ka open | code: lagataar | -0.04 R, fayda saabit nahi | +0.03 R, fayda saabit nahi | +0.07 R, fayda saabit nahi |
| [V12](04-levels-and-time.md) | Saal ka naya high / low | code: ek candle par | +0.15 R, fayda saabit nahi | +0.02 R, fayda saabit nahi | +0.13 R, fayda saabit nahi |
| [V13](04-levels-and-time.md) | Close wale level (Malaysian SNR) | doosre rule me | Doosra rule yahi kaam karta hai: V01 | | |
| [V14](04-levels-and-time.md) | Fibonacci cluster | code nahi: marzi ka naap | Definition me itni chhoot hai ki do log alag jawab denge, isliye code nahi | | |

## Candle patterns

| Rule | Naam | Kaam | 1h | 4h | 1d |
|---|---|---|---|---|---|
| [C01](05-candles.md) | Hammer | code: ek candle par | -0.10 R, nuksaan | -0.07 R, fayda saabit nahi | -0.33 R, nuksaan |
| [C02](05-candles.md) | Inverted hammer | code: ek candle par | -0.06 R, fayda saabit nahi | -0.04 R, fayda saabit nahi | -0.01 R, fayda saabit nahi |
| [C03](05-candles.md) | Shooting star | code: ek candle par | -0.06 R, fayda saabit nahi | +0.03 R, fayda saabit nahi | -0.05 R, fayda saabit nahi |
| [C04](05-candles.md) | Hanging man | code: ek candle par | -0.07 R, fayda saabit nahi | +0.00 R, fayda saabit nahi | +0.11 R, fayda saabit nahi |
| [C05](05-candles.md) | Bullish / bearish engulfing | code: ek candle par | -0.05 R, nuksaan | -0.02 R, fayda saabit nahi | -0.00 R, fayda saabit nahi |
| [C06](05-candles.md) | Harami | code: ek candle par | -0.04 R, nuksaan | +0.00 R, fayda saabit nahi | -0.09 R, fayda saabit nahi |
| [C07](05-candles.md) | Doji | code: halat | disha nahi batata, isliye exam nahi | | |
| [C08](05-candles.md) | Spinning top | code: halat | disha nahi batata, isliye exam nahi | | |
| [C09](05-candles.md) | Marubozu | code: ek candle par | -0.05 R, nuksaan | -0.10 R, nuksaan | -0.02 R, fayda saabit nahi |
| [C10](05-candles.md) | Pin bar | code: ek candle par | -0.08 R, nuksaan | -0.04 R, fayda saabit nahi | -0.14 R, nuksaan |
| [C11](05-candles.md) | Morning star | code: ek candle par | -0.06 R, fayda saabit nahi | -0.11 R, fayda saabit nahi | -0.01 R, fayda saabit nahi |
| [C12](05-candles.md) | Evening star | code: ek candle par | -0.01 R, fayda saabit nahi | +0.11 R, fayda saabit nahi | -0.02 R, fayda saabit nahi |
| [C13](05-candles.md) | Piercing line aur dark cloud cover | code: ek candle par | -0.03 R, nuksaan | -0.00 R, fayda saabit nahi | -0.04 R, fayda saabit nahi |
| [C14](05-candles.md) | Three white soldiers / three black crows | code: ek candle par | -0.01 R, fayda saabit nahi | +0.01 R, fayda saabit nahi | -0.12 R, misaal kam |
| [C15](05-candles.md) | Three inside up / down | code: ek candle par | +0.01 R, fayda saabit nahi | -0.08 R, fayda saabit nahi | -0.05 R, misaal kam |
| [C16](05-candles.md) | Three outside up / down | code: ek candle par | -0.03 R, nuksaan | -0.00 R, fayda saabit nahi | +0.03 R, fayda saabit nahi |
| [C17](05-candles.md) | Tweezer top / bottom | code: ek candle par | -0.05 R, nuksaan | -0.02 R, fayda saabit nahi | -0.02 R, fayda saabit nahi |
| [C18](05-candles.md) | Inside bar | code: ek candle par | -0.04 R, nuksaan | -0.00 R, fayda saabit nahi | -0.05 R, fayda saabit nahi |
| [C19](05-candles.md) | Outside bar | code: ek candle par | -0.08 R, nuksaan | -0.02 R, fayda saabit nahi | +0.02 R, fayda saabit nahi |
| [C20](05-candles.md) | Rising / falling three methods | code: ek candle par | -0.02 R, fayda saabit nahi | -0.06 R, fayda saabit nahi | +0.05 R, misaal kam |
| [C21](05-candles.md) | Wide range bar | code: ek candle par | -0.06 R, nuksaan | -0.01 R, fayda saabit nahi | +0.15 R, fayda saabit nahi |
| [C22](05-candles.md) | Dragonfly / gravestone | code: ek candle par | -0.10 R, nuksaan | -0.03 R, fayda saabit nahi | -0.24 R, nuksaan |
| [C23](05-candles.md) | Belt hold | code: ek candle par | -0.04 R, nuksaan | -0.07 R, fayda saabit nahi | +0.09 R, fayda saabit nahi |
| [C24](05-candles.md) | Tri-star | code: ek candle par | -0.04 R, fayda saabit nahi | -0.01 R, fayda saabit nahi | -0.10 R, misaal kam |
| [C25](05-candles.md) | High wave | code: halat | disha nahi batata, isliye exam nahi | | |
| [C26](05-candles.md) | Abandoned baby, tasuki, island | code nahi: data nahi | Iska data hamare paas nahi hai: gap crypto me nahi bante | | |
| [C27](05-candles.md) | Kicker | code: ek candle par | -0.01 R, fayda saabit nahi | +0.26 R, fayda saabit nahi | - |
| [C28](05-candles.md) | Mat hold | doosre rule me | Doosra rule yahi kaam karta hai: C20 | | |
| [C30](05-candles.md) | On-neck / in-neck / thrusting | code: ek candle par | +0.01 R, fayda saabit nahi | +0.02 R, fayda saabit nahi | +0.31 R, fayda saabit nahi |
| [C31](05-candles.md) | Matching low / high | code: ek candle par | -0.05 R, nuksaan | -0.03 R, fayda saabit nahi | -0.08 R, fayda saabit nahi |
| [C32](05-candles.md) | Two-bar reversal | code: ek candle par | -0.04 R, fayda saabit nahi | -0.02 R, fayda saabit nahi | +0.08 R, fayda saabit nahi |
| [C33](05-candles.md) | Three-bar reversal | code: ek candle par | -0.05 R, nuksaan | -0.01 R, fayda saabit nahi | +0.02 R, fayda saabit nahi |
| [C34](05-candles.md) | Hikkake | code: ek candle par | -0.03 R, fayda saabit nahi | -0.05 R, fayda saabit nahi | +0.11 R, fayda saabit nahi |
| [C35](05-candles.md) | Exhaustion bar | code: ek candle par | -0.02 R, fayda saabit nahi | -0.00 R, fayda saabit nahi | -0.09 R, fayda saabit nahi |
| [C36](05-candles.md) | The Strat 2-1-2 | code: ek candle par | -0.02 R, fayda saabit nahi | +0.03 R, fayda saabit nahi | +0.09 R, fayda saabit nahi |
| [C37](05-candles.md) | Key reversal | code: ek candle par | -0.06 R, fayda saabit nahi | +0.03 R, fayda saabit nahi | -0.11 R, fayda saabit nahi |

## Chart patterns

| Rule | Naam | Kaam | 1h | 4h | 1d |
|---|---|---|---|---|---|
| [P01](06-chart-patterns.md) | Head and shoulders | code: ek candle par | +0.03 R, fayda saabit nahi | +0.04 R, fayda saabit nahi | +0.30 R, fayda saabit nahi |
| [P02](06-chart-patterns.md) | Inverse head and shoulders | code: ek candle par | -0.04 R, fayda saabit nahi | -0.13 R, fayda saabit nahi | -0.10 R, fayda saabit nahi |
| [P03](06-chart-patterns.md) | Double top / double bottom | code: ek candle par | +0.01 R, fayda saabit nahi | +0.03 R, fayda saabit nahi | +0.08 R, fayda saabit nahi |
| [P04](06-chart-patterns.md) | Triple top / bottom | code: ek candle par | +0.00 R, fayda saabit nahi | -0.07 R, fayda saabit nahi | +0.06 R, misaal kam |
| [P05](06-chart-patterns.md) | Triangle (ascending, descending, symmetrical) | code: ek candle par | -0.03 R, fayda saabit nahi | -0.01 R, fayda saabit nahi | +0.08 R, fayda saabit nahi |
| [P06](06-chart-patterns.md) | Rising / falling wedge | code: ek candle par | -0.01 R, fayda saabit nahi | -0.02 R, fayda saabit nahi | +0.12 R, fayda saabit nahi |
| [P07](06-chart-patterns.md) | Bull / bear flag | code: ek candle par | -0.07 R, fayda saabit nahi | -0.09 R, fayda saabit nahi | +0.03 R, fayda saabit nahi |
| [P08](06-chart-patterns.md) | Pennant | code: ek candle par | -0.03 R, fayda saabit nahi | -0.02 R, fayda saabit nahi | +0.01 R, misaal kam |
| [P09](06-chart-patterns.md) | Rectangle (box) | code: ek candle par | +0.02 R, fayda saabit nahi | +0.10 R, fayda saabit nahi | +0.21 R, misaal kam |
| [P10](06-chart-patterns.md) | Cup and handle | code: ek candle par | -0.17 R, fayda saabit nahi | -0.25 R, misaal kam | - |
| [P11](06-chart-patterns.md) | Rounding top / bottom | code nahi: marzi ka naap | Definition me itni chhoot hai ki do log alag jawab denge, isliye code nahi | | |
| [P12](06-chart-patterns.md) | Broadening (megaphone) | code: halat | disha nahi batata, isliye exam nahi | | |
| [P13](06-chart-patterns.md) | Diamond | code nahi: marzi ka naap | Definition me itni chhoot hai ki do log alag jawab denge, isliye code nahi | | |
| [P14](06-chart-patterns.md) | High tight flag | code: ek candle par | - | - | -0.17 R, misaal kam |
| [P15](06-chart-patterns.md) | Bart pattern (crypto ka apna) | code nahi: marzi ka naap | Definition me itni chhoot hai ki do log alag jawab denge, isliye code nahi | | |
| [P16](06-chart-patterns.md) | Dead cat bounce | code: ek candle par | - | - | -0.04 R, fayda saabit nahi |
| [P17](06-chart-patterns.md) | V top / V bottom | code: ek candle par | -0.01 R, fayda saabit nahi | -0.03 R, fayda saabit nahi | -0.08 R, fayda saabit nahi |
| [P18](06-chart-patterns.md) | Island reversal | code nahi: data nahi | Iska data hamare paas nahi hai: gap crypto me nahi bante | | |
| [P19](06-chart-patterns.md) | Wolfe wave | code: ek candle par | +0.02 R, fayda saabit nahi | +0.04 R, fayda saabit nahi | +0.11 R, fayda saabit nahi |
| [P20](06-chart-patterns.md) | Bump and run | doosre rule me | Doosra rule yahi kaam karta hai: S18 aur J18 | | |
| [P21](06-chart-patterns.md) | Final flag | doosre rule me | Doosra rule yahi kaam karta hai: S09 | | |
| [P22](06-chart-patterns.md) | Three rising valleys / falling peaks | code: ek candle par | -0.06 R, nuksaan | -0.04 R, fayda saabit nahi | -0.05 R, fayda saabit nahi |
| [P23](06-chart-patterns.md) | Scallop | code nahi: marzi ka naap | Definition me itni chhoot hai ki do log alag jawab denge, isliye code nahi | | |
| [P24](06-chart-patterns.md) | Channel tootna | code: ek candle par | -0.02 R, fayda saabit nahi | +0.03 R, fayda saabit nahi | +0.17 R, fayda saabit nahi |
| [P25](06-chart-patterns.md) | Spike and channel | code nahi: marzi ka naap | Definition me itni chhoot hai ki do log alag jawab denge, isliye code nahi | | |
| [P26](06-chart-patterns.md) | Flat base (O'Neil) | code: ek candle par | - | - | +0.34 R, misaal kam |
| [P27](06-chart-patterns.md) | Double bottom base (W, undercut) | code: ek candle par | -0.07 R, fayda saabit nahi | -0.03 R, fayda saabit nahi | +0.06 R, misaal kam |
| [P28](06-chart-patterns.md) | Ascending base aur baaki O'Neil base | doosre rule me | Doosra rule yahi kaam karta hai: K09 | | |

## Indicators

| Rule | Naam | Kaam | 1h | 4h | 1d |
|---|---|---|---|---|---|
| [I01](07-indicators.md) | Moving average (SMA, EMA) se trend | code: lagataar | -0.03 R, nuksaan | +0.03 R, fayda saabit nahi | +0.09 R, fayda saabit nahi |
| [I02](07-indicators.md) | Golden cross / death cross | code: ek candle par | -0.00 R, fayda saabit nahi | +0.01 R, fayda saabit nahi | +0.23 R, fayda saabit nahi |
| [I03](07-indicators.md) | RSI | code: ek candle par | -0.07 R, nuksaan | -0.05 R, fayda saabit nahi | -0.13 R, fayda saabit nahi |
| [I04](07-indicators.md) | Divergence (regular aur hidden) | code: ek candle par | +0.00 R, fayda saabit nahi | -0.04 R, fayda saabit nahi | -0.06 R, fayda saabit nahi |
| [I05](07-indicators.md) | MACD | code: ek candle par | -0.04 R, nuksaan | -0.00 R, fayda saabit nahi | +0.01 R, fayda saabit nahi |
| [I06](07-indicators.md) | Bollinger Bands | code: ek candle par | -0.05 R, nuksaan | -0.01 R, fayda saabit nahi | -0.09 R, fayda saabit nahi |
| [I07](07-indicators.md) | Squeeze (hulchul ka dabna) | code: ek candle par | -0.04 R, fayda saabit nahi | +0.02 R, fayda saabit nahi | +0.05 R, fayda saabit nahi |
| [I08](07-indicators.md) | ATR | naksha | Chart par A009 khud banata hai ya aap dekhte ho; ye jagah hai, signal nahi: ATR: har rule isi me naapta hai | | |
| [I09](07-indicators.md) | Supertrend | code: lagataar | -0.05 R, nuksaan | +0.00 R, fayda saabit nahi | +0.19 R, fayda saabit nahi |
| [I10](07-indicators.md) | Donchian / 20 din ka breakout | code: ek candle par | -0.02 R, fayda saabit nahi | -0.02 R, fayda saabit nahi | +0.15 R, fayda saabit nahi |
| [I11](07-indicators.md) | Relative volume (RVOL) | code: halat | disha nahi batata, isliye exam nahi | | |
| [I12](07-indicators.md) | CVD (Cumulative Volume Delta) | code: ek candle par | -0.02 R, fayda saabit nahi | +0.03 R, fayda saabit nahi | -0.00 R, fayda saabit nahi |
| [I13](07-indicators.md) | Stochastic | code: ek candle par | -0.07 R, nuksaan | -0.00 R, fayda saabit nahi | -0.10 R, fayda saabit nahi |

## Futures ke rules

| Rule | Naam | Kaam | 1h | 4h | 1d |
|---|---|---|---|---|---|
| [F01](08-futures.md) | Funding rate | code: ek candle par | -0.05 R, fayda saabit nahi | -0.08 R, nuksaan | -0.12 R, nuksaan |
| [F02](08-futures.md) | Open interest (OI) aur price | code nahi: data nahi | Iska data hamare paas nahi hai: OI ka itihaas sirf 30 din milta hai | | |
| [F03](08-futures.md) | Liquidation | code nahi: data nahi | Iska data hamare paas nahi hai: liquidation ka itihaas nahi milta | | |
| [F04](08-futures.md) | Premium / basis (futures aur spot ka fark) | code nahi: data nahi | Iska data hamare paas nahi hai: basis ka itihaas nahi rakha | | |
| [F05](08-futures.md) | Long/short ratio | code nahi: data nahi | Iska data hamare paas nahi hai: itihaas sirf 30 din | | |
| [F06](08-futures.md) | Order book wall | code nahi: data nahi | Iska data hamare paas nahi hai: order book ka itihaas nahi | | |
| [F07](08-futures.md) | Leverage aur liquidation price | suraksha | Trade ki suraksha ka rule: T01 paper: leverage 1 | | |

## Poore setups

| Rule | Naam | Kaam | 1h | 4h | 1d |
|---|---|---|---|---|---|
| [M01](09-setups.md) | Daily trend (SMA50) | doosre rule me | Doosra rule yahi kaam karta hai: I01, daily par | | |
| [M02](09-setups.md) | Breakout aur retest | code: ek candle par | +0.00 R, fayda saabit nahi | +0.02 R, fayda saabit nahi | +0.02 R, fayda saabit nahi |
| [M03](09-setups.md) | Sweep + MSS + FVG (ICT 2022 model) | code: ek candle par | -0.11 R, nuksaan | +0.01 R, fayda saabit nahi | -0.01 R, fayda saabit nahi |
| [M04](09-setups.md) | Range deviation | code: ek candle par | -0.06 R, nuksaan | -0.11 R, fayda saabit nahi | -0.20 R, misaal kam |
| [M05](09-setups.md) | Order block retest | code: ek candle par | -0.03 R, fayda saabit nahi | +0.15 R, fayda saabit nahi | -0.57 R, misaal kam |
| [M06](09-setups.md) | Unicorn (breaker + FVG) | code: ek candle par | -0.07 R, nuksaan | +0.05 R, fayda saabit nahi | -0.26 R, nuksaan |
| [M07](09-setups.md) | Silver Bullet (time wala) | code nahi: data nahi | Iska data hamare paas nahi hai: 15m se chhota chart chahiye | | |
| [M08](09-setups.md) | AMD / Power of 3 | code: ek candle par | -0.07 R, nuksaan | - | - |
| [M09](09-setups.md) | Candle Range Theory (CRT) | code: ek candle par | -0.03 R, nuksaan | -0.03 R, fayda saabit nahi | -0.08 R, nuksaan |
| [M10](09-setups.md) | Flag breakout | code: ek candle par | -0.04 R, fayda saabit nahi | -0.02 R, fayda saabit nahi | +0.22 R, misaal kam |
| [M11](09-setups.md) | SMT divergence (BTC aur ETH ki tulna) | code: ek candle par | -0.05 R, nuksaan | -0.03 R, fayda saabit nahi | -0.11 R, fayda saabit nahi |
| [M12](09-setups.md) | Aapke apne do setup (test ho chuke) | doosre rule me | Doosra rule yahi kaam karta hai: Z14 aur research/green_run | | |

## Risk aur exit

| Rule | Naam | Kaam | 1h | 4h | 1d |
|---|---|---|---|---|---|
| [R01](10-risk-and-exit.md) | 1R: har trade ka naap | suraksha | Trade ki suraksha ka rule: T01 me lagu: 1 % | | |
| [R02](10-risk-and-exit.md) | Position ka size | suraksha | Trade ki suraksha ka rule: T01 me lagu | | |
| [R03](10-risk-and-exit.md) | Structure stop | suraksha | Trade ki suraksha ka rule: T01: bina stop trade nahi | | |
| [R04](10-risk-and-exit.md) | ATR stop | suraksha | Trade ki suraksha ka rule: T01 me lagu: 1.5 ATR | | |
| [R05](10-risk-and-exit.md) | Stop liquidity ke andar mat rakho | suraksha | Trade ki suraksha ka rule: aap khud dekho: Liquidity line par stop mat rakho | | |
| [R06](10-risk-and-exit.md) | Fees ka rule (hamari sabse badi seekh) | suraksha | Trade ki suraksha ka rule: T01 me lagu, rule engine rokta hai | | |
| [R07](10-risk-and-exit.md) | Reward aur jeet ka hisaab | suraksha | Trade ki suraksha ka rule: T01 me lagu, rule engine rokta hai | | |
| [R08](10-risk-and-exit.md) | Target kahan | suraksha | Trade ki suraksha ka rule: T01 ATR wala target rakhta hai | | |
| [R09](10-risk-and-exit.md) | Stop ko entry par laana (breakeven) | suraksha | Trade ki suraksha ka rule: T01 nahi karta | | |
| [R10](10-risk-and-exit.md) | Trailing stop | suraksha | Trade ki suraksha ka rule: T01 me 1.5 % trailing | | |
| [R11](10-risk-and-exit.md) | Time stop | suraksha | Trade ki suraksha ka rule: news wala hissa T01 me lagu (A006 ka calendar, 2026-12-26); 20 candle wala hissa abhi nahi | | |
| [R12](10-risk-and-exit.md) | Din ki had | suraksha | Trade ki suraksha ka rule: T01 me lagu, rule engine rokta hai | | |
| [R13](10-risk-and-exit.md) | Ek saath kitne trade | suraksha | Trade ki suraksha ka rule: T01 me lagu, rule engine rokta hai | | |
| [R14](10-risk-and-exit.md) | Trade NAHI lene ke 8 kaaran | suraksha | Trade ki suraksha ka rule: 1, 2, 3, 5, 6 lagu; baaki aap | | |
| [R15](10-risk-and-exit.md) | Kelly ka hisaab | suraksha | Trade ki suraksha ka rule: hisaab: koi rule pass ho tab | | |
| [R16](10-risk-and-exit.md) | Wallet ki girawat par rok | suraksha | Trade ki suraksha ka rule: 20 % par rok lagu; 10 % par size aadha abhi nahi | | |
| [R17](10-risk-and-exit.md) | Haar me aur mat jodo | suraksha | Trade ki suraksha ka rule: T01: ek coin, ek trade | | |
| [R18](10-risk-and-exit.md) | SafeZone stop (Elder) | suraksha | Trade ki suraksha ka rule: nahi lagu | | |
| [R19](10-risk-and-exit.md) | Stop aur ulta (stop and reverse) | suraksha | Trade ki suraksha ka rule: nahi lagu | | |
| [R20](10-risk-and-exit.md) | Pattern galat to bahar | suraksha | Trade ki suraksha ka rule: nahi lagu | | |

## Trend ke auzaar

| Rule | Naam | Kaam | 1h | 4h | 1d |
|---|---|---|---|---|---|
| [J01](11-trend-tools.md) | Tez average (HMA) | code: lagataar | -0.04 R, nuksaan | +0.00 R, fayda saabit nahi | +0.05 R, fayda saabit nahi |
| [J02](11-trend-tools.md) | GMMA (12 average ki do patti) | code: lagataar | -0.03 R, fayda saabit nahi | +0.04 R, fayda saabit nahi | +0.11 R, fayda saabit nahi |
| [J03](11-trend-tools.md) | Average ki dhaal (slope) | code: lagataar | -0.04 R, nuksaan | +0.03 R, fayda saabit nahi | +0.12 R, fayda saabit nahi |
| [J04](11-trend-tools.md) | Ichimoku badal | code: lagataar | -0.03 R, fayda saabit nahi | +0.02 R, fayda saabit nahi | +0.08 R, fayda saabit nahi |
| [J05](11-trend-tools.md) | Ichimoku TK cross | code: ek candle par | -0.03 R, fayda saabit nahi | +0.09 R, fayda saabit nahi | -0.00 R, fayda saabit nahi |
| [J06](11-trend-tools.md) | Parabolic SAR | code: lagataar | -0.03 R, nuksaan | +0.00 R, fayda saabit nahi | +0.04 R, fayda saabit nahi |
| [J07](11-trend-tools.md) | ADX aur DMI | code: lagataar | -0.03 R, fayda saabit nahi | -0.01 R, fayda saabit nahi | +0.12 R, fayda saabit nahi |
| [J08](11-trend-tools.md) | Aroon | code: lagataar | -0.05 R, nuksaan | -0.03 R, fayda saabit nahi | +0.08 R, fayda saabit nahi |
| [J09](11-trend-tools.md) | Vortex | code: ek candle par | -0.03 R, nuksaan | -0.00 R, fayda saabit nahi | +0.05 R, fayda saabit nahi |
| [J10](11-trend-tools.md) | Chandelier exit | code: lagataar | -0.03 R, fayda saabit nahi | -0.01 R, fayda saabit nahi | +0.11 R, fayda saabit nahi |
| [J11](11-trend-tools.md) | Kaufman efficiency ratio | code: lagataar | -0.03 R, fayda saabit nahi | -0.03 R, fayda saabit nahi | +0.06 R, fayda saabit nahi |
| [J12](11-trend-tools.md) | Linear regression channel | code: ek candle par | -0.08 R, nuksaan | -0.02 R, fayda saabit nahi | -0.19 R, fayda saabit nahi |
| [J13](11-trend-tools.md) | Alligator | code: lagataar | -0.04 R, nuksaan | +0.01 R, fayda saabit nahi | +0.13 R, fayda saabit nahi |
| [J14](11-trend-tools.md) | Heikin Ashi trend | code: lagataar | -0.02 R, fayda saabit nahi | -0.01 R, fayda saabit nahi | +0.07 R, fayda saabit nahi |
| [J15](11-trend-tools.md) | Andrews pitchfork | code nahi: marzi ka naap | Definition me itni chhoot hai ki do log alag jawab denge, isliye code nahi | | |
| [J16](11-trend-tools.md) | Trend ki thakaan | code: halat | disha nahi batata, isliye exam nahi | | |
| [J17](11-trend-tools.md) | Weinstein stage | code: lagataar | -0.00 R, fayda saabit nahi | +0.02 R, fayda saabit nahi | +0.16 R, fayda saabit nahi |
| [J18](11-trend-tools.md) | Trendline tootna | code: ek candle par | -0.03 R, nuksaan | +0.03 R, fayda saabit nahi | +0.09 R, fayda saabit nahi |
| [J19](11-trend-tools.md) | Average par pullback | code: ek candle par | -0.05 R, fayda saabit nahi | +0.03 R, fayda saabit nahi | +0.07 R, fayda saabit nahi |
| [J20](11-trend-tools.md) | Bade timeframe ka filter | code: lagataar | -0.01 R, fayda saabit nahi | +0.05 R, fayda saabit nahi | +0.04 R, fayda saabit nahi |

## Oscillators

| Rule | Naam | Kaam | 1h | 4h | 1d |
|---|---|---|---|---|---|
| [O01](12-oscillators.md) | CCI | code: ek candle par | -0.05 R, nuksaan | -0.01 R, fayda saabit nahi | -0.09 R, fayda saabit nahi |
| [O02](12-oscillators.md) | Williams %R | code: ek candle par | -0.06 R, nuksaan | -0.01 R, fayda saabit nahi | -0.07 R, fayda saabit nahi |
| [O03](12-oscillators.md) | Momentum / ROC | code: ek candle par | -0.04 R, nuksaan | -0.00 R, fayda saabit nahi | +0.04 R, fayda saabit nahi |
| [O04](12-oscillators.md) | TSI (True Strength Index) | code: ek candle par | -0.03 R, nuksaan | +0.00 R, fayda saabit nahi | -0.00 R, fayda saabit nahi |
| [O05](12-oscillators.md) | Awesome Oscillator | code: ek candle par | -0.03 R, nuksaan | +0.01 R, fayda saabit nahi | +0.09 R, fayda saabit nahi |
| [O06](12-oscillators.md) | Elder Impulse | code: lagataar | -0.03 R, nuksaan | -0.02 R, fayda saabit nahi | +0.08 R, fayda saabit nahi |
| [O07](12-oscillators.md) | RSI-2 (Connors) | code: ek candle par | -0.02 R, fayda saabit nahi | +0.03 R, fayda saabit nahi | -0.09 R, fayda saabit nahi |
| [O08](12-oscillators.md) | Connors RSI | code: ek candle par | -0.03 R, fayda saabit nahi | -0.01 R, fayda saabit nahi | -0.08 R, fayda saabit nahi |
| [O09](12-oscillators.md) | Stochastic RSI | code: ek candle par | -0.07 R, nuksaan | +0.01 R, fayda saabit nahi | -0.04 R, fayda saabit nahi |
| [O10](12-oscillators.md) | Chande Momentum (CMO) | code: ek candle par | -0.07 R, nuksaan | -0.01 R, fayda saabit nahi | -0.14 R, fayda saabit nahi |
| [O11](12-oscillators.md) | Fisher transform | code: ek candle par | -0.07 R, nuksaan | +0.03 R, fayda saabit nahi | -0.07 R, fayda saabit nahi |
| [O12](12-oscillators.md) | TRIX | code: ek candle par | -0.03 R, fayda saabit nahi | +0.02 R, fayda saabit nahi | +0.18 R, fayda saabit nahi |
| [O13](12-oscillators.md) | Ultimate Oscillator | code: ek candle par | -0.08 R, nuksaan | -0.02 R, fayda saabit nahi | +0.15 R, fayda saabit nahi |
| [O14](12-oscillators.md) | Schaff Trend Cycle | code: ek candle par | -0.04 R, nuksaan | +0.01 R, fayda saabit nahi | -0.01 R, fayda saabit nahi |
| [O15](12-oscillators.md) | WaveTrend | code: ek candle par | -0.07 R, nuksaan | +0.03 R, fayda saabit nahi | -0.10 R, fayda saabit nahi |
| [O16](12-oscillators.md) | RSI failure swing | code: ek candle par | -0.04 R, fayda saabit nahi | -0.05 R, fayda saabit nahi | +0.07 R, fayda saabit nahi |
| [O17](12-oscillators.md) | Hidden divergence (Cardwell) | code: ek candle par | -0.06 R, nuksaan | -0.01 R, fayda saabit nahi | +0.02 R, fayda saabit nahi |
| [O18](12-oscillators.md) | RSI ki trend range | code: ek candle par | -0.02 R, fayda saabit nahi | +0.04 R, fayda saabit nahi | -0.03 R, fayda saabit nahi |
| [O19](12-oscillators.md) | Stochastic pop | code: ek candle par | -0.01 R, fayda saabit nahi | +0.11 R, fayda saabit nahi | -0.03 R, fayda saabit nahi |
| [O20](12-oscillators.md) | Momentum thrust | code: ek candle par | -0.10 R, nuksaan | -0.02 R, fayda saabit nahi | +0.14 R, fayda saabit nahi |
| [O21](12-oscillators.md) | Elder Ray | code: ek candle par | -0.03 R, nuksaan | -0.01 R, fayda saabit nahi | +0.09 R, fayda saabit nahi |
| [O22](12-oscillators.md) | QQE | code: lagataar | -0.04 R, nuksaan | +0.01 R, fayda saabit nahi | -0.01 R, fayda saabit nahi |
| [O23](12-oscillators.md) | KST (Know Sure Thing) | code: ek candle par | -0.04 R, nuksaan | -0.02 R, fayda saabit nahi | -0.03 R, fayda saabit nahi |
| [O24](12-oscillators.md) | Coppock curve | code: ek candle par | -0.09 R, nuksaan | -0.08 R, fayda saabit nahi | -0.14 R, fayda saabit nahi |
| [O25](12-oscillators.md) | Balance of Power | code: ek candle par | -0.03 R, nuksaan | +0.00 R, fayda saabit nahi | +0.03 R, fayda saabit nahi |
| [O26](12-oscillators.md) | Chipka hua oscillator | code: lagataar | -0.02 R, fayda saabit nahi | -0.03 R, fayda saabit nahi | +0.10 R, fayda saabit nahi |

## Hulchul

| Rule | Naam | Kaam | 1h | 4h | 1d |
|---|---|---|---|---|---|
| [K01](13-volatility.md) | Keltner channel ka breakout | code: ek candle par | -0.02 R, fayda saabit nahi | -0.02 R, fayda saabit nahi | +0.02 R, fayda saabit nahi |
| [K02](13-volatility.md) | Double Bollinger zone | code: lagataar | -0.04 R, nuksaan | -0.01 R, fayda saabit nahi | +0.13 R, fayda saabit nahi |
| [K03](13-volatility.md) | Band walk | code: lagataar | -0.02 R, fayda saabit nahi | +0.01 R, fayda saabit nahi | -0.03 R, fayda saabit nahi |
| [K04](13-volatility.md) | TTM squeeze | code: ek candle par | -0.03 R, fayda saabit nahi | +0.03 R, fayda saabit nahi | +0.00 R, fayda saabit nahi |
| [K05](13-volatility.md) | NR7 | code: ek candle par | -0.03 R, nuksaan | -0.01 R, fayda saabit nahi | -0.01 R, fayda saabit nahi |
| [K06](13-volatility.md) | Choppiness index | code: halat | disha nahi batata, isliye exam nahi | | |
| [K07](13-volatility.md) | Hulchul ka darja | code: halat | disha nahi batata, isliye exam nahi | | |
| [K08](13-volatility.md) | Volatility breakout (Larry Williams) | code: ek candle par | -0.03 R, fayda saabit nahi | +0.00 R, fayda saabit nahi | - |
| [K09](13-volatility.md) | VCP (Minervini) | code: ek candle par | -0.08 R, fayda saabit nahi | -0.21 R, fayda saabit nahi | -0.38 R, misaal kam |
| [K10](13-volatility.md) | Williams Vix Fix | code: ek candle par | -0.10 R, nuksaan | -0.07 R, fayda saabit nahi | -0.15 R, fayda saabit nahi |
| [K11](13-volatility.md) | Mass index | code: ek candle par | -0.02 R, fayda saabit nahi | +0.03 R, fayda saabit nahi | -0.00 R, fayda saabit nahi |
| [K12](13-volatility.md) | Volatility ratio | code: halat | disha nahi batata, isliye exam nahi | | |
| [K13](13-volatility.md) | Din ki range khatam (ADR) | code: halat | disha nahi batata, isliye exam nahi | | |

## Volume aur order flow

| Rule | Naam | Kaam | 1h | 4h | 1d |
|---|---|---|---|---|---|
| [Q01](14-volume.md) | OBV | code: lagataar | -0.04 R, nuksaan | -0.01 R, fayda saabit nahi | +0.04 R, fayda saabit nahi |
| [Q02](14-volume.md) | OBV divergence | code: ek candle par | -0.03 R, nuksaan | -0.04 R, fayda saabit nahi | -0.08 R, fayda saabit nahi |
| [Q03](14-volume.md) | Accumulation/Distribution divergence | code: ek candle par | -0.03 R, fayda saabit nahi | -0.02 R, fayda saabit nahi | -0.14 R, fayda saabit nahi |
| [Q04](14-volume.md) | Chaikin Money Flow | code: lagataar | -0.03 R, nuksaan | -0.03 R, fayda saabit nahi | +0.02 R, fayda saabit nahi |
| [Q05](14-volume.md) | Money Flow Index | code: ek candle par | -0.07 R, nuksaan | -0.02 R, fayda saabit nahi | -0.06 R, fayda saabit nahi |
| [Q06](14-volume.md) | VWAP | code: lagataar | -0.04 R, nuksaan | -0.02 R, fayda saabit nahi | - |
| [Q07](14-volume.md) | VWAP patti se wapasi | code: ek candle par | -0.03 R, nuksaan | -0.02 R, fayda saabit nahi | - |
| [Q08](14-volume.md) | Anchored VWAP | code: lagataar | -0.04 R, nuksaan | +0.02 R, fayda saabit nahi | +0.06 R, fayda saabit nahi |
| [Q09](14-volume.md) | Volume ka dhamaka (climax) | code: ek candle par | -0.03 R, fayda saabit nahi | -0.03 R, fayda saabit nahi | -0.04 R, fayda saabit nahi |
| [Q10](14-volume.md) | Volume sookhna | code: halat | disha nahi batata, isliye exam nahi | | |
| [Q11](14-volume.md) | Volume ke saath breakout | code: ek candle par | -0.03 R, fayda saabit nahi | -0.02 R, fayda saabit nahi | +0.11 R, fayda saabit nahi |
| [Q12](14-volume.md) | Force Index | code: ek candle par | -0.04 R, nuksaan | -0.01 R, fayda saabit nahi | +0.07 R, fayda saabit nahi |
| [Q13](14-volume.md) | Ease of Movement | code: ek candle par | -0.03 R, nuksaan | +0.00 R, fayda saabit nahi | +0.03 R, fayda saabit nahi |
| [Q14](14-volume.md) | Klinger oscillator | code: ek candle par | -0.04 R, nuksaan | -0.01 R, fayda saabit nahi | +0.02 R, fayda saabit nahi |
| [Q15](14-volume.md) | Negative Volume Index | code: lagataar | -0.02 R, nuksaan | -0.01 R, fayda saabit nahi | +0.04 R, fayda saabit nahi |
| [Q16](14-volume.md) | Pocket pivot | code: ek candle par | -0.07 R, fayda saabit nahi | -0.09 R, fayda saabit nahi | +0.02 R, fayda saabit nahi |
| [Q17](14-volume.md) | Up/down volume | code: lagataar | -0.04 R, nuksaan | +0.02 R, fayda saabit nahi | +0.01 R, fayda saabit nahi |
| [Q18](14-volume.md) | Mehnat zyada, natija kam | code: ek candle par | -0.09 R, nuksaan | -0.14 R, nuksaan | -0.24 R, misaal kam |
| [Q19](14-volume.md) | No demand / no supply | code: ek candle par | -0.06 R, nuksaan | -0.02 R, fayda saabit nahi | +0.02 R, fayda saabit nahi |
| [Q20](14-volume.md) | Stopping volume | code: ek candle par | -0.04 R, fayda saabit nahi | +0.01 R, fayda saabit nahi | -0.02 R, fayda saabit nahi |
| [Q21](14-volume.md) | Test candle | code: ek candle par | -0.08 R, nuksaan | -0.17 R, nuksaan | -0.09 R, fayda saabit nahi |
| [Q22](14-volume.md) | 80 % rule | code: ek candle par | -0.09 R, nuksaan | - | - |
| [Q23](14-volume.md) | Naked POC | naksha | Chart par A009 khud banata hai ya aap dekhte ho; ye jagah hai, signal nahi: purane din ka POC, target ke liye | | |
| [Q24](14-volume.md) | Initial balance | doosre rule me | Doosra rule yahi kaam karta hai: D01 | | |
| [Q25](14-volume.md) | Order book ka jhukav | code nahi: data nahi | Iska data hamare paas nahi hai: order book ka itihaas nahi | | |
| [Q26](14-volume.md) | Absorption (delta se) | code: ek candle par | -0.04 R, fayda saabit nahi | -0.04 R, fayda saabit nahi | -0.00 R, fayda saabit nahi |
| [Q27](14-volume.md) | Taker ka jhukav | code: lagataar | -0.04 R, nuksaan | +0.03 R, fayda saabit nahi | +0.09 R, fayda saabit nahi |
| [Q28](14-volume.md) | Poor high, single print, TPO | code nahi: data nahi | Iska data hamare paas nahi hai: TPO chart | | |

## Wyckoff aur Elliott wave

| Rule | Naam | Kaam | 1h | 4h | 1d |
|---|---|---|---|---|---|
| [W01](15-wyckoff-elliott.md) | Accumulation / distribution poora chakkar | code: ek candle par | -0.14 R, nuksaan | -0.08 R, fayda saabit nahi | -0.31 R, misaal kam |
| [W02](15-wyckoff-elliott.md) | Range ka kaaran (cause and effect) | target / naap | Target ya naap batata hai, disha nahi | | |
| [W03](15-wyckoff-elliott.md) | Sign of strength / weakness | code: ek candle par | -0.02 R, fayda saabit nahi | +0.08 R, fayda saabit nahi | +0.08 R, misaal kam |
| [W04](15-wyckoff-elliott.md) | UTAD | doosre rule me | Doosra rule yahi kaam karta hai: L12 | | |
| [W05](15-wyckoff-elliott.md) | Shortening of the thrust | code: ek candle par | +0.01 R, fayda saabit nahi | -0.13 R, fayda saabit nahi | +0.38 R, misaal kam |
| [W06](15-wyckoff-elliott.md) | Lehar ka volume (Weis) | code nahi: marzi ka naap | Definition me itni chhoot hai ki do log alag jawab denge, isliye code nahi | | |
| [W07](15-wyckoff-elliott.md) | Wyckoff ke 9 test | code nahi: marzi ka naap | Definition me itni chhoot hai ki do log alag jawab denge, isliye code nahi | | |
| [E01](15-wyckoff-elliott.md) | Impulse poora (5 lehar) | code: ek candle par | +0.04 R, fayda saabit nahi | +0.08 R, fayda saabit nahi | +0.20 R, fayda saabit nahi |
| [E02](15-wyckoff-elliott.md) | Lehar 3 ki shuruaat | code: ek candle par | -0.04 R, fayda saabit nahi | -0.01 R, fayda saabit nahi | +0.04 R, fayda saabit nahi |
| [E03](15-wyckoff-elliott.md) | Lehar 5 ki shuruaat | code: ek candle par | -0.07 R, fayda saabit nahi | -0.01 R, fayda saabit nahi | +0.28 R, fayda saabit nahi |
| [E04](15-wyckoff-elliott.md) | Zigzag (A-B-C) | code: ek candle par | -0.03 R, fayda saabit nahi | +0.07 R, fayda saabit nahi | -0.03 R, fayda saabit nahi |
| [E05](15-wyckoff-elliott.md) | Flat | code: ek candle par | -0.04 R, fayda saabit nahi | -0.00 R, fayda saabit nahi | -0.04 R, fayda saabit nahi |
| [E06](15-wyckoff-elliott.md) | Elliott triangle | code: ek candle par | -0.02 R, fayda saabit nahi | +0.07 R, fayda saabit nahi | +0.31 R, misaal kam |
| [E07](15-wyckoff-elliott.md) | Truncation | code: ek candle par | -0.06 R, fayda saabit nahi | -0.11 R, fayda saabit nahi | -0.21 R, fayda saabit nahi |
| [E08](15-wyckoff-elliott.md) | Ending diagonal | code: ek candle par | +0.02 R, fayda saabit nahi | +0.05 R, fayda saabit nahi | +0.21 R, misaal kam |
| [E09](15-wyckoff-elliott.md) | Extension | target / naap | Target ya naap batata hai, disha nahi | | |
| [E10](15-wyckoff-elliott.md) | Baaki Elliott: combination, NeoWave, degree | code nahi: marzi ka naap | Definition me itni chhoot hai ki do log alag jawab denge, isliye code nahi | | |

## Harmonic patterns, pivots aur Gann

| Rule | Naam | Kaam | 1h | 4h | 1d |
|---|---|---|---|---|---|
| [H01](16-harmonic-gann.md) | AB=CD | code: ek candle par | -0.01 R, fayda saabit nahi | +0.06 R, fayda saabit nahi | +0.11 R, fayda saabit nahi |
| [H02](16-harmonic-gann.md) | Gartley | code: ek candle par | -0.06 R, fayda saabit nahi | -0.00 R, fayda saabit nahi | +0.12 R, misaal kam |
| [H03](16-harmonic-gann.md) | Bat | code: ek candle par | -0.11 R, fayda saabit nahi | +0.10 R, misaal kam | -0.34 R, misaal kam |
| [H04](16-harmonic-gann.md) | Butterfly | code: ek candle par | -0.05 R, fayda saabit nahi | -0.08 R, misaal kam | -0.44 R, misaal kam |
| [H05](16-harmonic-gann.md) | Crab aur Deep Crab | code: ek candle par | -0.09 R, fayda saabit nahi | -0.03 R, fayda saabit nahi | -0.27 R, misaal kam |
| [H06](16-harmonic-gann.md) | Shark | code: ek candle par | -0.05 R, fayda saabit nahi | -0.01 R, fayda saabit nahi | -0.26 R, misaal kam |
| [H07](16-harmonic-gann.md) | Cypher | code: ek candle par | -0.11 R, fayda saabit nahi | +0.09 R, misaal kam | -0.20 R, misaal kam |
| [H08](16-harmonic-gann.md) | 5-0 | code: ek candle par | -0.11 R, nuksaan | +0.09 R, fayda saabit nahi | +0.12 R, misaal kam |
| [H09](16-harmonic-gann.md) | Three drives | code: ek candle par | -0.02 R, fayda saabit nahi | -0.06 R, fayda saabit nahi | +0.42 R, misaal kam |
| [H10](16-harmonic-gann.md) | PRZ | target / naap | Target ya naap batata hai, disha nahi | | |
| [H11](16-harmonic-gann.md) | Nen Star, White/Black Swan, RSI BAMM | code nahi: marzi ka naap | Definition me itni chhoot hai ki do log alag jawab denge, isliye code nahi | | |
| [G01](16-harmonic-gann.md) | Floor pivot | code: ek candle par | -0.05 R, nuksaan | -0.03 R, nuksaan | -0.04 R, nuksaan |
| [G02](16-harmonic-gann.md) | Camarilla ulta (H3 / L3) | code: ek candle par | -0.04 R, nuksaan | -0.04 R, nuksaan | -0.06 R, nuksaan |
| [G03](16-harmonic-gann.md) | Camarilla breakout (H4 / L4) | code: ek candle par | -0.02 R, fayda saabit nahi | +0.01 R, fayda saabit nahi | +0.05 R, fayda saabit nahi |
| [G04](16-harmonic-gann.md) | Woodie pivot | code: lagataar | -0.04 R, nuksaan | -0.02 R, fayda saabit nahi | +0.01 R, fayda saabit nahi |
| [G05](16-harmonic-gann.md) | Fibonacci pivot | code: ek candle par | -0.05 R, nuksaan | -0.02 R, fayda saabit nahi | -0.02 R, fayda saabit nahi |
| [G06](16-harmonic-gann.md) | CPR (Central Pivot Range) | code: lagataar | -0.03 R, nuksaan | -0.02 R, fayda saabit nahi | +0.02 R, fayda saabit nahi |
| [G07](16-harmonic-gann.md) | Gann fan aur 1x1 angle | code nahi: marzi ka naap | Definition me itni chhoot hai ki do log alag jawab denge, isliye code nahi | | |
| [G08](16-harmonic-gann.md) | Square of 9 | code nahi: marzi ka naap | Definition me itni chhoot hai ki do log alag jawab denge, isliye code nahi | | |
| [G09](16-harmonic-gann.md) | Murrey math | code nahi: marzi ka naap | Definition me itni chhoot hai ki do log alag jawab denge, isliye code nahi | | |
| [G10](16-harmonic-gann.md) | DiNapoli level | target / naap | Target ya naap batata hai, disha nahi: V07 aur V08 yahi karte hain | | |

## Statistics aur samay

| Rule | Naam | Kaam | 1h | 4h | 1d |
|---|---|---|---|---|---|
| [N01](17-statistics-and-time.md) | Z-score | code: ek candle par | -0.06 R, fayda saabit nahi | -0.07 R, fayda saabit nahi | -0.11 R, fayda saabit nahi |
| [N02](17-statistics-and-time.md) | Sabse badi chaal ka darja | code: ek candle par | -0.06 R, nuksaan | +0.04 R, fayda saabit nahi | -0.06 R, fayda saabit nahi |
| [N03](17-statistics-and-time.md) | Lagataar 5 candle | code: ek candle par | -0.06 R, nuksaan | -0.11 R, nuksaan | -0.03 R, fayda saabit nahi |
| [N04](17-statistics-and-time.md) | Autocorrelation | code: lagataar | -0.05 R, nuksaan | -0.02 R, fayda saabit nahi | -0.01 R, fayda saabit nahi |
| [N05](17-statistics-and-time.md) | Hurst / variance ratio | code: halat | disha nahi batata, isliye exam nahi | | |
| [N06](17-statistics-and-time.md) | Change point (CUSUM) | code: ek candle par | -0.10 R, nuksaan | -0.09 R, fayda saabit nahi | -0.15 R, fayda saabit nahi |
| [N07](17-statistics-and-time.md) | BTC se rishta (correlation) | code: halat | disha nahi batata, isliye exam nahi | | |
| [N08](17-statistics-and-time.md) | Beta | target / naap | Target ya naap batata hai, disha nahi: size ke liye | | |
| [N09](17-statistics-and-time.md) | BTC pehle, coin baad me | code: ek candle par | -0.06 R, fayda saabit nahi | +0.28 R, fayda saabit nahi | +0.07 R, misaal kam |
| [N10](17-statistics-and-time.md) | Jodi ka trade (pairs, cointegration) | code nahi: data nahi | Iska data hamare paas nahi hai: do taraf ke order chahiye | | |
| [N11](17-statistics-and-time.md) | Outlier candle | code: halat | disha nahi batata, isliye exam nahi | | |
| [N12](17-statistics-and-time.md) | Moti poonch (fat tails) | test ka tareeka | Test karne ka tareeka, signal nahi | | |
| [N13](17-statistics-and-time.md) | Saaf seedhi chaal (R²) | code: lagataar | -0.02 R, fayda saabit nahi | +0.03 R, fayda saabit nahi | +0.13 R, fayda saabit nahi |
| [N14](17-statistics-and-time.md) | Monte Carlo aur probability cone | target / naap | Target ya naap batata hai, disha nahi: Trade test tab isi soch se bana hai | | |
| [N15](17-statistics-and-time.md) | Entropy, Kalman, wavelet, FFT, Ehlers filter | code nahi: marzi ka naap | Definition me itni chhoot hai ki do log alag jawab denge, isliye code nahi | | |
| [D01](17-statistics-and-time.md) | Opening range breakout (New York) | code: ek candle par | -0.06 R, nuksaan | - | - |
| [D02](17-statistics-and-time.md) | Hafte ka din | code nahi: saboot nahi | Bharose layak saboot hi nahi, ya misaal bahut kam: 7 din me se ek hamesha achha dikhega | | |
| [D03](17-statistics-and-time.md) | Mahine ka mod | code: lagataar | -0.21 R, fayda saabit nahi | -0.08 R, fayda saabit nahi | -0.02 R, fayda saabit nahi |
| [D04](17-statistics-and-time.md) | Din ka ghanta (21:00 UTC) | code: ek candle par | -0.07 R, nuksaan | - | - |
| [D05](17-statistics-and-time.md) | Weekend | code: halat | disha nahi batata, isliye exam nahi | | |
| [D06](17-statistics-and-time.md) | Bitcoin halving ka chakkar | code nahi: saboot nahi | Bharose layak saboot hi nahi, ya misaal bahut kam: sirf 4 halving | | |
| [D07](17-statistics-and-time.md) | Options expiry ka din | code: halat | disha nahi batata, isliye exam nahi | | |
| [D08](17-statistics-and-time.md) | Badi news ke din | suraksha | Trade ki suraksha ka rule: T01 me R11 ke saath lagu: Fed ke baad 2 ghante, CPI ke baad 1 ghanta, jobs, PCE aur PPI ke baad 30 minute | | |
| [D09](17-statistics-and-time.md) | Mahina aur mausam | code nahi: saboot nahi | Bharose layak saboot hi nahi, ya misaal bahut kam: 20 saal ka data chahiye | | |
| [D10](17-statistics-and-time.md) | Chaand, grah, Gann ke samay chakkar | code nahi: saboot nahi | Bharose layak saboot hi nahi, ya misaal bahut kam: library khud kehti hai saboot nahi | | |
| [D11](17-statistics-and-time.md) | Session ka high/low kab banta hai | code nahi: saboot nahi | Bharose layak saboot hi nahi, ya misaal bahut kam: random price me bhi yahi dikhta hai | | |
| [D12](17-statistics-and-time.md) | ICT macro aur quarterly theory | code nahi: data nahi | Iska data hamare paas nahi hai: 1 minute ka chart chahiye | | |

## Options, sentiment aur on-chain

| Rule | Naam | Kaam | 1h | 4h | 1d |
|---|---|---|---|---|---|
| [U01](18-options-sentiment-onchain.md) | Max pain | code nahi: data nahi | Iska data hamare paas nahi hai: Deribit | | |
| [U02](18-options-sentiment-onchain.md) | Put/Call ratio | code nahi: data nahi | Iska data hamare paas nahi hai: Deribit | | |
| [U03](18-options-sentiment-onchain.md) | IV rank | code nahi: data nahi | Iska data hamare paas nahi hai: Deribit | | |
| [U04](18-options-sentiment-onchain.md) | IV term structure | code nahi: data nahi | Iska data hamare paas nahi hai: Deribit | | |
| [U05](18-options-sentiment-onchain.md) | Skew / risk reversal | code nahi: data nahi | Iska data hamare paas nahi hai: Deribit | | |
| [U06](18-options-sentiment-onchain.md) | Gamma exposure (GEX) | code nahi: data nahi | Iska data hamare paas nahi hai: Deribit | | |
| [U07](18-options-sentiment-onchain.md) | Strike wall | code nahi: data nahi | Iska data hamare paas nahi hai: Deribit | | |
| [U08](18-options-sentiment-onchain.md) | Expected move | target / naap | Target ya naap batata hai, disha nahi | | |
| [B01](18-options-sentiment-onchain.md) | Kitne coin apne average ke upar | code nahi: data nahi | Iska data hamare paas nahi hai: sab coins ek saath chahiye | | |
| [B02](18-options-sentiment-onchain.md) | Advance / decline | code nahi: data nahi | Iska data hamare paas nahi hai: sab coins ek saath chahiye | | |
| [B03](18-options-sentiment-onchain.md) | Naye high / naye low | code nahi: data nahi | Iska data hamare paas nahi hai: sab coins ek saath chahiye | | |
| [B04](18-options-sentiment-onchain.md) | Breadth thrust (Zweig) | code nahi: data nahi | Iska data hamare paas nahi hai: sab coins ek saath chahiye | | |
| [B05](18-options-sentiment-onchain.md) | BTC ke mukable taakat | code: lagataar | -0.03 R, nuksaan | -0.00 R, fayda saabit nahi | -0.03 R, fayda saabit nahi |
| [B06](18-options-sentiment-onchain.md) | BTC dominance | code nahi: data nahi | Iska data hamare paas nahi hai: CoinGecko | | |
| [B07](18-options-sentiment-onchain.md) | Fear & Greed index | code nahi: data nahi | Iska data hamare paas nahi hai: alternative.me | | |
| [B08](18-options-sentiment-onchain.md) | Exchange me coin aana-jaana | code nahi: data nahi | Iska data hamare paas nahi hai: on-chain data | | |
| [B09](18-options-sentiment-onchain.md) | Stablecoin ka bahav | code nahi: data nahi | Iska data hamare paas nahi hai: on-chain data | | |
| [B10](18-options-sentiment-onchain.md) | MVRV | code nahi: data nahi | Iska data hamare paas nahi hai: paid data | | |
| [B11](18-options-sentiment-onchain.md) | NVT | code nahi: data nahi | Iska data hamare paas nahi hai: paid data | | |
| [B12](18-options-sentiment-onchain.md) | SOPR | code nahi: data nahi | Iska data hamare paas nahi hai: paid data | | |
| [B13](18-options-sentiment-onchain.md) | Whale wallet | code nahi: data nahi | Iska data hamare paas nahi hai: A001 | | |
| [B14](18-options-sentiment-onchain.md) | COT report | code nahi: data nahi | Iska data hamare paas nahi hai: CFTC | | |
| [B15](18-options-sentiment-onchain.md) | Dollar (DXY) | code nahi: saboot nahi | Bharose layak saboot hi nahi, ya misaal bahut kam: 2026-12-26 ko naapa: rishta sirf 12 % dino me, aur tab bhi agla din 47 % sahi (211 din) | | |
| [B16](18-options-sentiment-onchain.md) | Exchange ke beech price ka fark | code nahi: data nahi | Iska data hamare paas nahi hai: A013 | | |
| [B17](18-options-sentiment-onchain.md) | Power law / rainbow chart | code nahi: saboot nahi | Bharose layak saboot hi nahi, ya misaal bahut kam: 10 saal par kheenchi line | | |
| [B18](18-options-sentiment-onchain.md) | Liquidation cluster | code nahi: data nahi | Iska data hamare paas nahi hai: andaaza hi hota hai | | |

## Alag chart, machine learning aur test ke rule

| Rule | Naam | Kaam | 1h | 4h | 1d |
|---|---|---|---|---|---|
| [X01](19-charts-ml-testing.md) | Renko | code: lagataar | -0.03 R, nuksaan | -0.01 R, fayda saabit nahi | +0.02 R, fayda saabit nahi |
| [X02](19-charts-ml-testing.md) | Point and figure | code: lagataar | -0.01 R, fayda saabit nahi | -0.01 R, fayda saabit nahi | +0.02 R, fayda saabit nahi |
| [X03](19-charts-ml-testing.md) | Three line break | code: lagataar | -0.04 R, nuksaan | -0.01 R, fayda saabit nahi | +0.04 R, fayda saabit nahi |
| [X04](19-charts-ml-testing.md) | Kagi | doosre rule me | Doosra rule yahi kaam karta hai: X02 | | |
| [X05](19-charts-ml-testing.md) | Teen timeframe ek taraf | code: lagataar | +0.01 R, fayda saabit nahi | +0.03 R, fayda saabit nahi | - |
| [X06](19-charts-ml-testing.md) | Rules ka jod (confluence) | test ka tareeka | Test karne ka tareeka, signal nahi: Rules tab ki ginti | | |
| [X07](19-charts-ml-testing.md) | Trend hai ya range | code: halat | disha nahi batata, isliye exam nahi | | |
| [Y01](19-charts-ml-testing.md) | Seekhne aur jaanchne ka data alag | test ka tareeka | Test karne ka tareeka, signal nahi: exam me lagu | | |
| [Y02](19-charts-ml-testing.md) | Setting badalne par rule tike | test ka tareeka | Test karne ka tareeka, signal nahi: pass hone ke baad ka kadam | | |
| [Y03](19-charts-ml-testing.md) | Bahut saare test ka daam | test ka tareeka | Test karne ka tareeka, signal nahi: exam me lagu | | |
| [Y04](19-charts-ml-testing.md) | Future mat dekho | test ka tareeka | Test karne ka tareeka, signal nahi: exam me lagu | | |
| [Y05](19-charts-ml-testing.md) | Nakli se tulna | test ka tareeka | Test karne ka tareeka, signal nahi: exam me lagu | | |
| [Y06](19-charts-ml-testing.md) | Fees aur slippage pehle | test ka tareeka | Test karne ka tareeka, signal nahi: exam me lagu | | |
| [Y07](19-charts-ml-testing.md) | Mare hue coin | test ka tareeka | Test karne ka tareeka, signal nahi: exam ki kami, likhi hui | | |
| [Y08](19-charts-ml-testing.md) | Kitne trade kaafi | test ka tareeka | Test karne ka tareeka, signal nahi: exam me lagu | | |
| [Y09](19-charts-ml-testing.md) | Machine learning | test ka tareeka | Test karne ka tareeka, signal nahi: boom detector me fail | | |
| [Y10](19-charts-ml-testing.md) | Reinforcement learning | test ka tareeka | Test karne ka tareeka, signal nahi: T04 | | |
