# FVG as a trade, and the new coins

Rules: PREREGISTRATION_2.md. R = the amount risked on one trade.

## Every gap traded: 14 old coins (spot, 2 years)

| timeframe | target | trades | hit target % (fake) | R before cost (fake) | fees, R (average) | R after cost (fake) | real minus fake, 95 % |
|---|---|---|---|---|---|---|---|
| 15m | 1R | 100736 | 45.0 (42.5) | -0.099 (-0.15) | 0.432 | **-0.531** (-0.582) | +0.05 [+0.035, +0.066] |
| 15m | 2R | 100732 | 33.1 (31.4) | -0.004 (-0.056) | 0.431 | **-0.435** (-0.488) | +0.053 [+0.034, +0.071] |
| 1h | 1R | 21584 | 44.9 (43.1) | -0.101 (-0.139) | 0.199 | **-0.3** (-0.34) | +0.04 [+0.018, +0.062] |
| 1h | 2R | 21579 | 32.8 (31.7) | -0.013 (-0.046) | 0.200 | **-0.213** (-0.247) | +0.035 [+0.005, +0.066] |
| 4h | 1R | 5721 | 44.3 (43.4) | -0.113 (-0.131) | 0.089 | **-0.202** (-0.222) | +0.019 [-0.022, +0.058] |
| 4h | 2R | 5718 | 32.8 (31.9) | -0.014 (-0.038) | 0.090 | **-0.104** (-0.128) | +0.025 [-0.031, +0.083] |
| 1d | 1R | 906 | 43.4 (43.6) | -0.132 (-0.126) | 0.033 | **-0.165** (-0.159) | -0.006 [-0.091, +0.084] |
| 1d | 2R | 905 | 32.0 (31.5) | -0.032 (-0.053) | 0.032 | **-0.064** (-0.085) | +0.021 [-0.099, +0.143] |

### Filters, target 2R: 14 old coins (spot, 2 years)

R after cost, real gaps; in brackets real minus fake.

| filter | 15m | 1h | 4h | 1d |
|---|---|---|---|---|
| all | -0.435 (+0.053 *), n 100732 | -0.213 (+0.035 *), n 21579 | -0.104 (+0.025), n 5718 | -0.064 (+0.021), n 905 |
| gap 0.25-0.5 ATR | -0.597 (+0.074 *), n 49222 | -0.31 (+0.042 *), n 10569 | -0.164 (+0.047), n 2646 | -0.213 (-0.059), n 448 |
| gap 0.5-1 ATR | -0.326 (+0.033 *), n 38249 | -0.131 (+0.037), n 7730 | -0.027 (+0.062), n 2115 | +0.093 (+0.107), n 330 |
| gap over 1 ATR | -0.15 (+0.034), n 13261 | -0.091 (+0.007), n 3280 | -0.105 (-0.118), n 957 | +0.053 (+0.094), n 127 |
| strong volume | -0.324 (+0.069 *), n 28974 | -0.159 (+0.007), n 7224 | -0.096 (-0.006), n 1820 | -0.057 (+0.008), n 181 |
| normal volume | -0.48 (+0.047 *), n 71758 | -0.24 (+0.049 *), n 14355 | -0.107 (+0.04), n 3898 | -0.066 (+0.024), n 724 |
| with trend | -0.424 (+0.064 *), n 28479 | -0.205 (+0.029), n 6627 | -0.084 (+0.068), n 1640 | -0.155 (-0.08), n 264 |
| against trend | -0.428 (+0.063 *), n 29248 | -0.202 (+0.064 *), n 6337 | -0.11 (+0.011), n 1662 | -0.133 (-0.007), n 270 |
| sideways | -0.447 (+0.039 *), n 43005 | -0.226 (+0.018), n 8615 | -0.112 (+0.005), n 2416 | +0.051 (+0.113), n 371 |
| in fib 50-61.8 | -0.362 (+0.034 *), n 29063 | -0.184 (+0.006), n 6423 | -0.14 (-0.044), n 1607 | -0.006 (+0.067), n 262 |
| outside fib | -0.465 (+0.061 *), n 71662 | -0.225 (+0.047 *), n 15147 | -0.091 (+0.05), n 4099 | -0.089 (+0.0), n 637 |

`*` = real minus fake interval above 0.

## Every gap traded: HOMEUSDT and 龙虾USDT (perpetuals, from listing)

| timeframe | target | trades | hit target % (fake) | R before cost (fake) | fees, R (average) | R after cost (fake) | real minus fake, 95 % |
|---|---|---|---|---|---|---|---|
| 15m | 1R | 7682 | 43.2 (41.6) | -0.136 (-0.168) | 0.220 | **-0.356** (-0.387) | +0.031 [+0.007, +0.057] |
| 15m | 2R | 7682 | 32.0 (30.6) | -0.037 (-0.079) | 0.220 | **-0.257** (-0.298) | +0.041 [+0.007, +0.079] |
| 1h | 1R | 1723 | 42.1 (42.6) | -0.156 (-0.148) | 0.102 | **-0.258** (-0.252) | -0.006 [-0.056, +0.045] |
| 1h | 2R | 1723 | 31.2 (31.5) | -0.058 (-0.052) | 0.102 | **-0.16** (-0.156) | -0.004 [-0.073, +0.068] |
| 4h | 1R | 415 | 40.5 (42.8) | -0.184 (-0.141) | 0.045 | **-0.229** (-0.187) | -0.041 [-0.151, +0.064] |
| 4h | 2R | 415 | 30.1 (32.3) | -0.084 (-0.024) | 0.044 | **-0.128** (-0.07) | -0.059 [-0.201, +0.086] |
| 1d | 1R | 42 | 57.1 (38.7) | +0.143 (-0.226) | 0.015 | **+0.128** (-0.244) | +0.372 [+0.063, +0.679] |
| 1d | 2R | 42 | 47.6 (32.5) | +0.488 (-0.024) | 0.015 | **+0.473** (-0.041) | +0.514 [+0.071, +0.977] |

### Filters, target 2R: HOMEUSDT and 龙虾USDT (perpetuals, from listing)

R after cost, real gaps; in brackets real minus fake.

| filter | 15m | 1h | 4h | 1d |
|---|---|---|---|---|
| all | -0.257 (+0.041 *), n 7682 | -0.16 (-0.004), n 1723 | -0.128 (-0.059), n 415 | +0.473 (+0.514 *), n 42 |
| gap 0.25-0.5 ATR | -0.34 (+0.089 *), n 3684 | -0.204 (+0.029), n 881 | -0.205 (-0.051), n 193 | +0.558 (+0.58), n 19 |
| gap 0.5-1 ATR | -0.195 (-0.004), n 2906 | -0.162 (-0.041), n 601 | -0.104 (-0.074), n 164 | +0.301 (+0.436), n 16 |
| gap over 1 ATR | -0.146 (-0.003), n 1092 | +0.005 (-0.033), n 241 | +0.058 (-0.036), n 58 | +0.637 (+0.519), n 7 |
| strong volume | -0.172 (+0.067 *), n 2344 | -0.129 (-0.049), n 535 | -0.236 (-0.3), n 120 | +0.242 (+0.303), n 14 |
| normal volume | -0.295 (+0.03), n 5338 | -0.174 (+0.017), n 1188 | -0.085 (+0.042), n 295 | +0.589 (+0.621 *), n 28 |
| with trend | -0.237 (+0.078 *), n 2209 | -0.132 (+0.022), n 525 | +0.016 (+0.053), n 123 | +0.272 (+0.368), n 14 |
| against trend | -0.287 (-0.016), n 2193 | -0.191 (-0.088), n 512 | -0.331 (-0.233), n 131 | +0.483 (+0.534), n 12 |
| sideways | -0.251 (+0.054), n 3280 | -0.158 (+0.039), n 686 | -0.074 (-0.001), n 161 | +0.642 (+0.635 *), n 16 |
| in fib 50-61.8 | -0.202 (+0.031), n 2286 | -0.166 (-0.048), n 511 | -0.186 (-0.142), n 132 | +0.486 (+0.654), n 16 |
| outside fib | -0.281 (+0.044 *), n 5394 | -0.157 (+0.015), n 1211 | -0.109 (-0.026), n 282 | +0.524 (+0.497), n 25 |
| coin HOME | -0.298 (+0.035), n 5531 | -0.188 (-0.006), n 1257 | -0.143 (-0.067), n 280 | +0.566 (+0.643 *), n 30 |
| coin 龙虾 | -0.154 (+0.053), n 2151 | -0.085 (+0.004), n 466 | -0.098 (-0.041), n 135 | +0.241 (+0.174), n 12 |

`*` = real minus fake interval above 0.

## New coins, the first study's measures (pooled)

| timeframe | what | n | real % | fake % | difference, 95 % | verdict |
|---|---|---|---|---|---|---|
| 15m | gap: came back within 10 candles | 8503 | 78.9 | 79.1 | -0.3 [-1.2, +0.7] | no different |
| 15m | gap: came back within 50 | 8495 | 90.3 | 90.2 | +0.1 [-0.7, +0.9] | no different |
| 15m | gap: came back within 200 | 8450 | 95.2 | 95.1 | +0.1 [-0.6, +0.7] | no different |
| 15m | gap: reached the middle within 50 | 8495 | 84.9 | 84.9 | +0.0 [-0.9, +0.9] | no different |
| 15m | gap: filled completely within 50 | 8495 | 79.5 | 79.5 | -0.1 [-1.1, +1.0] | no different |
| 15m | gap: filled completely within 200 | 8450 | 90.1 | 89.9 | +0.2 [-0.8, +1.2] | no different |
| 15m | gap: after touching: turned 1 ATR away | 8093 | 49.0 | 48.0 | +1.0 [-0.1, +2.2] | no different |
| 15m | gap: after touching: closed through | 8093 | 50.1 | 50.9 | -0.9 [-2.0, +0.2] | no different |
| 15m | level: retested within 10 candles | 3656 | 84.1 | 82.1 | +1.9 [+0.7, +3.1] | no different |
| 15m | level: retested within 50 | 3654 | 92.5 | 91.6 | +0.9 [+0.1, +1.7] | no different |
| 15m | level: after retest: held | 3523 | 27.2 | 28.5 | -1.2 [-2.9, +0.5] | no different |
| 15m | level: after retest: broke | 3523 | 72.8 | 71.5 | +1.3 [-0.4, +3.0] | no different |
| 15m | level: went 1 ATR further first | 3657 | 44.0 | 44.9 | -0.9 [-2.6, +0.8] | no different |
| 15m | level: closed back first (false breakout) | 3657 | 55.3 | 54.1 | +1.2 [-0.4, +3.0] | no different |
| 1h | gap: came back within 10 candles | 1931 | 76.9 | 77.6 | -0.7 [-2.8, +1.2] | no different |
| 1h | gap: came back within 50 | 1920 | 89.4 | 89.0 | +0.4 [-1.2, +2.0] | no different |
| 1h | gap: came back within 200 | 1898 | 94.2 | 94.0 | +0.2 [-1.1, +1.6] | no different |
| 1h | gap: reached the middle within 50 | 1920 | 84.6 | 83.8 | +0.8 [-1.2, +2.7] | no different |
| 1h | gap: filled completely within 50 | 1920 | 79.4 | 78.5 | +0.9 [-1.7, +3.2] | no different |
| 1h | gap: filled completely within 200 | 1898 | 88.3 | 88.6 | -0.3 [-2.5, +1.6] | no different |
| 1h | gap: after touching: turned 1 ATR away | 1815 | 48.9 | 49.1 | -0.2 [-2.7, +2.3] | no different |
| 1h | gap: after touching: closed through | 1815 | 49.9 | 50.0 | -0.1 [-2.6, +2.5] | no different |
| 1h | level: retested within 10 candles | 943 | 85.2 | 81.7 | +3.4 [+1.2, +5.6] | DIFFERENT |
| 1h | level: retested within 50 | 935 | 94.0 | 91.3 | +2.7 [+1.0, +4.2] | no different |
| 1h | level: after retest: held | 914 | 27.7 | 29.1 | -1.4 [-4.6, +1.7] | no different |
| 1h | level: after retest: broke | 914 | 72.3 | 70.8 | +1.5 [-1.6, +4.8] | no different |
| 1h | level: went 1 ATR further first | 945 | 42.9 | 46.0 | -3.1 [-6.6, +0.5] | no different |
| 1h | level: closed back first (false breakout) | 945 | 56.6 | 53.0 | +3.6 [+0.5, +6.8] | DIFFERENT |
| 4h | gap: came back within 10 candles | 467 | 79.4 | 76.3 | +3.1 [-1.4, +7.3] | no different |
| 4h | gap: came back within 50 | 456 | 88.6 | 88.8 | -0.2 [-3.5, +3.1] | no different |
| 4h | gap: came back within 200 | 434 | 94.0 | 94.9 | -0.9 [-3.4, +1.7] | no different |
| 4h | gap: reached the middle within 50 | 456 | 84.4 | 83.3 | +1.2 [-2.7, +5.3] | no different |
| 4h | gap: filled completely within 50 | 456 | 77.4 | 78.6 | -1.1 [-5.6, +3.3] | no different |
| 4h | gap: filled completely within 200 | 434 | 88.0 | 89.0 | -1.0 [-5.4, +2.8] | no different |
| 4h | gap: after touching: turned 1 ATR away | 442 | 46.8 | 50.5 | -3.7 [-8.7, +2.0] | no different |
| 4h | gap: after touching: closed through | 442 | 51.1 | 48.2 | +2.9 [-2.4, +8.0] | no different |
| 4h | level: retested within 10 candles | 224 | 85.3 | 82.3 | +3.0 [-2.3, +8.8] | no different |
| 4h | level: retested within 50 | 219 | 91.3 | 91.6 | -0.3 [-4.3, +3.6] | no different |
| 4h | level: after retest: held | 213 | 30.0 | 27.6 | +2.5 [-3.7, +8.9] | no different |
| 4h | level: after retest: broke | 213 | 69.5 | 72.4 | -2.9 [-9.6, +4.0] | no different |
| 4h | level: went 1 ATR further first | 226 | 47.8 | 41.1 | +6.7 [-0.3, +13.7] | no different |
| 4h | level: closed back first (false breakout) | 226 | 50.9 | 57.4 | -6.6 [-13.8, +0.6] | no different |
| 1d | gap: came back within 10 candles | 49 | 69.4 | 59.6 | +9.8 [-4.3, +22.6] | no different |
| 1d | gap: came back within 50 | 45 | 84.4 | 78.6 | +5.8 [-6.5, +18.1] | no different |
| 1d | gap: came back within 200 | 27 | 96.3 | 93.9 | +2.4 [-5.4, +9.5] | no different |
| 1d | gap: reached the middle within 50 | 45 | 77.8 | 70.9 | +6.9 [-7.8, +20.8] | no different |
| 1d | gap: filled completely within 50 | 45 | 66.7 | 65.5 | +1.2 [-15.6, +17.8] | no different |
| 1d | gap: filled completely within 200 | 27 | 88.9 | 89.4 | -0.5 [-14.2, +12.3] | no different |
| 1d | gap: after touching: turned 1 ATR away | 46 | 60.9 | 53.3 | +7.6 [-9.2, +23.0] | no different |
| 1d | gap: after touching: closed through | 46 | 37.0 | 44.9 | -8.0 [-23.4, +8.4] | no different |
| 1d | level: retested within 10 candles | 33 | 69.7 | 65.1 | +4.6 [-13.9, +21.8] | no different |
| 1d | level: retested within 50 | 29 | 82.8 | 80.3 | +2.5 [-16.5, +19.4] | no different |
| 1d | level: after retest: held | 30 | 26.7 | 36.7 | -10.1 [-27.5, +8.3] | no different |
| 1d | level: after retest: broke | 30 | 73.3 | 63.3 | +10.1 [-9.3, +28.5] | no different |
| 1d | level: went 1 ATR further first | 32 | 43.8 | 53.6 | -9.8 [-24.9, +5.7] | no different |
| 1d | level: closed back first (false breakout) | 32 | 50.0 | 40.5 | +9.5 [-9.0, +27.2] | no different |
