# Green-run pullback: results

200 coins, 105 weeks (70 train). R = the amount risked on one trade. Cost 0.20 % round trip.
Signals a day across all coins (N=8, K=2): {'15m N=8 K=2': 468.5, '1h N=8 K=2': 133.7, '4h N=8 K=2': 33.9}.

## His rules, not tuned

| | trades | winners % | R after cost, per trade (95 %) | of which fee, R | came back % (fake) | R before fee, real (fake): difference (95 %) |
|---|---|---|---|---|---|---|
| 15m FVG, all coins and weeks | 138080 | 21.8 | **-0.517** [-0.558, -0.474] | 0.581 | 68.2 (66.4) | +0.064 (-0.021): +0.085 [+0.065, +0.105] |
| 15m FVG, unseen coins and weeks | 16146 | 21.7 | **-0.584** [-0.668, -0.495] | 0.663 | 68.0 (66.7) | +0.079 (-0.031): +0.11 [+0.057, +0.164] |
| 15m RED, all coins and weeks | 258055 | 29.5 | **-0.381** [-0.42, -0.341] | 0.42 | 70.9 (69.2) | +0.038 (-0.026): +0.064 [+0.052, +0.076] |
| 15m RED, unseen coins and weeks | 27259 | 28.0 | **-0.516** [-0.582, -0.445] | 0.546 | 70.4 (69.3) | +0.031 (-0.032): +0.062 [+0.033, +0.091] |
| 15m both, all coins and weeks | 396135 | 26.8 | **-0.429** [-0.465, -0.391] | 0.476 | 69.9 (68.2) | +0.047 (-0.024): +0.071 [+0.059, +0.084] |
| 15m both, unseen coins and weeks | 43405 | 25.7 | **-0.541** [-0.608, -0.475] | 0.59 | 69.5 (68.3) | +0.049 (-0.031): +0.08 [+0.051, +0.111] |
| 1h FVG, all coins and weeks | 30891 | 20.8 | **-0.262** [-0.328, -0.2] | 0.269 | 69.1 (67.8) | +0.007 (-0.019): +0.026 [-0.002, +0.054] |
| 1h FVG, unseen coins and weeks | 3489 | 21.5 | **-0.24** [-0.38, -0.092] | 0.326 | 66.6 (65.1) | +0.086 (+0.005): +0.081 [+0.012, +0.16] |
| 1h RED, all coins and weeks | 71837 | 29.5 | **-0.152** [-0.217, -0.085] | 0.176 | 72.0 (70.8) | +0.025 (-0.013): +0.038 [+0.013, +0.065] |
| 1h RED, unseen coins and weeks | 7760 | 28.5 | **-0.211** [-0.316, -0.114] | 0.224 | 71.1 (69.3) | +0.013 (-0.021): +0.034 [-0.035, +0.103] |
| 1h both, all coins and weeks | 102728 | 26.9 | **-0.185** [-0.247, -0.122] | 0.204 | 71.1 (69.9) | +0.02 (-0.015): +0.034 [+0.015, +0.056] |
| 1h both, unseen coins and weeks | 11249 | 26.3 | **-0.22** [-0.324, -0.105] | 0.256 | 69.6 (68.0) | +0.036 (-0.012): +0.048 [-0.011, +0.106] |

## Tuned: chosen on train, judged on unseen

### FVG: 4h, N=10, K=3, nearest only, wait 50, stop 0.5 ATR, target 2R, stop at least 1 %

| | trades | winners % | R after cost, per trade (95 %) | of which fee, R | came back % (fake) | R before fee, real (fake): difference (95 %) |
|---|---|---|---|---|---|---|
| train (where it was chosen) | 1205 | 35.9 | **+0.012** [-0.146, +0.169] | 0.062 | 80.6 (75.6) | +0.074 (-0.042): +0.116 [+0.012, +0.216] |
| unseen | 301 | 38.5 | **+0.083** [-0.112, +0.267] | 0.065 | 77.2 (70.7) | +0.148 (-0.056): +0.204 [+0.034, +0.365] |

### RED: 4h, N=10, K=3, nearest only, wait 50, stop 0.5 ATR, target 1R, stop at least 1 %

| | trades | winners % | R after cost, per trade (95 %) | of which fee, R | came back % (fake) | R before fee, real (fake): difference (95 %) |
|---|---|---|---|---|---|---|
| train (where it was chosen) | 1746 | 49.9 | **-0.049** [-0.158, +0.06] | 0.048 | 80.9 (79.2) | -0.001 (-0.034): +0.034 [-0.04, +0.1] |
| unseen | 441 | 48.5 | **-0.08** [-0.241, +0.072] | 0.051 | 77.2 (75.7) | -0.029 (-0.074): +0.045 [-0.055, +0.151] |

### both: the two above, traded side by side

| | trades | winners % | R after cost, per trade (95 %) | of which fee, R | came back % (fake) | R before fee, real (fake): difference (95 %) |
|---|---|---|---|---|---|---|
| train (where it was chosen) | 2951 | 44.2 | **-0.024** [-0.147, +0.094] | 0.054 |  | +0.03 (-0.037): +0.067 [+0.007, +0.124] |
| unseen | 742 | 44.5 | **-0.014** [-0.183, +0.135] | 0.057 |  | +0.043 (-0.067): +0.11 [+0.023, +0.195] |

## The whole grid

| zones | settings with 200+ train trades | positive on train | positive on unseen | positive on both |
|---|---|---|---|---|
| FVG | 1152 | 17 | 129 | 16 |
| RED | 1152 | 0 | 0 | 0 |
