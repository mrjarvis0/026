# Girke palatna (the 11 Dec 2026 shape) - result, 2026-12-12

Rules: `PREREGISTRATION.md`, `PREREG_2.md` (both committed before their runs). Code: `strategy.py`, `run.py`,
`run2.py`, `check.py`, `regime.py`, `scan.py`. Data: ETH/BTC 15 m 2017-08..2026-12, SOL 2020-08.. (Binance API).

**The event:** 3 h fall of 2.69 % at the 15:00 UTC bar (20:30 IST), about 4x volume, first green bar, then +3.6 % in 24 h.

| Test | Result |
|---|---|
| 96 stop/target rules | **0 positive** on train, validation or holdout |
| chosen rule, holdout 2025-26 | -0.58 % a trade, 27 % wins, **lost to all 20 random-entry runs** |
| "just as it looked" (3 %, 3x, 3R, 8 h) | -0.47 % a trade on holdout |
| 18 rules without a tight stop (second test) | chosen one -0.39 % on holdout: **FAIL**; BTC -0.58 %, SOL -0.52 % |
| 100 most similar past 12 h shapes | next 4 h up 44 % (all windows 51 %): no better than chance |

**Why the stop/target version lost:** 63 % of trades hit the stop (1.4 % away) before any bounce. Without stops
the average bounce exists but is about the size of the costs, and it was positive mainly in 2023-24.

**One lead, not a finding (exploration on 2018-2024 only):** after a 4-5 % dump the next 24 h were positive on
average only while the DAILY trend was down (+0.27 / +0.41 % a trade, 5-6 of 7 years); in an uptrend the same
signal lost 0.66-1.00 %. It was found by looking, so only future signals can judge it: `PREREG_FORWARD.md`.

**Conclusion:** there is no tradable strategy here yet. What exists is a scanner that records these moments.
