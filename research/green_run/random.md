# Green-run pullback: results on RANDOM prices (nothing should pass)

60 coins, 105 weeks (70 train). R = the amount risked on one trade. Cost 0.20 % round trip.
Signals a day across all coins (N=8, K=2): {'15m N=8 K=2': 224.5, '1h N=8 K=2': 56.4, '4h N=8 K=2': 13.9}.

## His rules, not tuned

| | trades | winners % | R after cost, per trade (95 %) | of which fee, R | came back % (fake) | R before fee, real (fake): difference (95 %) |
|---|---|---|---|---|---|---|
| 15m FVG, all coins and weeks | 104053 | 19.4 | **-0.452** [-0.465, -0.438] | 0.38 | 68.4 (67.2) | -0.072 (-0.059): -0.013 [-0.028, +0.002] |
| 15m FVG, unseen coins and weeks | 10997 | 19.4 | **-0.44** [-0.473, -0.407] | 0.38 | 68.5 (67.9) | -0.06 (-0.061): +0.0 [-0.041, +0.041] |
| 15m RED, all coins and weeks | 130543 | 27.4 | **-0.291** [-0.305, -0.277] | 0.237 | 69.7 (68.4) | -0.054 (-0.056): +0.002 [-0.009, +0.014] |
| 15m RED, unseen coins and weeks | 13935 | 27.2 | **-0.281** [-0.322, -0.242] | 0.237 | 70.1 (69.1) | -0.045 (-0.069): +0.024 [-0.014, +0.061] |
| 15m both, all coins and weeks | 234596 | 23.8 | **-0.362** [-0.374, -0.351] | 0.3 | 69.1 (67.9) | -0.062 (-0.057): -0.004 [-0.015, +0.005] |
| 15m both, unseen coins and weeks | 24932 | 23.7 | **-0.351** [-0.383, -0.32] | 0.3 | 69.4 (68.6) | -0.052 (-0.065): +0.014 [-0.015, +0.041] |
| 1h FVG, all coins and weeks | 20721 | 19.7 | **-0.213** [-0.245, -0.182] | 0.183 | 69.7 (68.4) | -0.031 (-0.032): +0.002 [-0.031, +0.035] |
| 1h FVG, unseen coins and weeks | 2181 | 20.5 | **-0.153** [-0.244, -0.061] | 0.185 | 69.9 (68.0) | +0.032 (+0.001): +0.031 [-0.057, +0.119] |
| 1h RED, all coins and weeks | 32223 | 29.0 | **-0.141** [-0.167, -0.114] | 0.106 | 71.1 (69.5) | -0.035 (-0.035): +0.0 [-0.024, +0.025] |
| 1h RED, unseen coins and weeks | 3362 | 29.5 | **-0.115** [-0.191, -0.036] | 0.106 | 71.2 (69.2) | -0.009 (-0.018): +0.01 [-0.049, +0.072] |
| 1h both, all coins and weeks | 52944 | 25.4 | **-0.169** [-0.19, -0.148] | 0.136 | 70.6 (69.1) | -0.033 (-0.034): +0.001 [-0.019, +0.021] |
| 1h both, unseen coins and weeks | 5543 | 26.0 | **-0.13** [-0.189, -0.077] | 0.137 | 70.7 (68.7) | +0.007 (-0.011): +0.018 [-0.03, +0.068] |

## Tuned: chosen on train, judged on unseen

### FVG: 4h, N=8, K=3, every zone, wait 200, stop 0.5 ATR, target 3R

| | trades | winners % | R after cost, per trade (95 %) | of which fee, R | came back % (fake) | R before fee, real (fake): difference (95 %) |
|---|---|---|---|---|---|---|
| train (where it was chosen) | 1668 | 25.3 | **-0.041** [-0.119, +0.037] | 0.05 | 80.3 (80.4) | +0.009 (+0.04): -0.03 [-0.121, +0.063] |
| unseen | 396 | 24.2 | **-0.08** [-0.274, +0.098] | 0.05 | 82.5 (83.3) | -0.03 (-0.073): +0.042 [-0.143, +0.225] |

### RED: 4h, N=8, K=2, nearest only, wait 50, stop 0.5 ATR, target 3R

| | trades | winners % | R after cost, per trade (95 %) | of which fee, R | came back % (fake) | R before fee, real (fake): difference (95 %) |
|---|---|---|---|---|---|---|
| train (where it was chosen) | 1647 | 26.4 | **+0.009** [-0.094, +0.117] | 0.036 | 81.2 (78.2) | +0.045 (+0.011): +0.034 [-0.064, +0.133] |
| unseen | 404 | 23.0 | **-0.119** [-0.26, +0.024] | 0.037 | 83.7 (80.7) | -0.082 (-0.0): -0.082 [-0.257, +0.086] |

### both: the two above, traded side by side

| | trades | winners % | R after cost, per trade (95 %) | of which fee, R | came back % (fake) | R before fee, real (fake): difference (95 %) |
|---|---|---|---|---|---|---|
| train (where it was chosen) | 3315 | 25.9 | **-0.016** [-0.094, +0.061] | 0.043 |  | +0.027 (+0.026): +0.001 [-0.066, +0.066] |
| unseen | 800 | 23.6 | **-0.1** [-0.232, +0.024] | 0.043 |  | -0.056 (-0.038): -0.019 [-0.146, +0.12] |

## The whole grid

| zones | settings with 200+ train trades | positive on train | positive on unseen | positive on both |
|---|---|---|---|---|
| FVG | 1152 | 0 | 6 | 0 |
| RED | 1152 | 4 | 70 | 0 |
