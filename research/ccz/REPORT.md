# CCZ (Counter Candle Zone): report, 2026-12-22

Name chosen by the operator. Not the "order block" of the A009 board design, whose rule is different.

Rules fixed before the run (`PREREGISTRATION.md`, including version B, added after looking at the example day and
before any result). Full tables: `results.md`.

**Idea tested:** in a run of 3+ candles of one colour, 1 or 2 candles of the other colour; price goes on to a peak,
comes back to those candles and goes on again. Trade: limit at their edge, stop just beyond them, target the old peak,
0.10 % cost. A = swing trend required, waits 50 candles. B = the run is the trend, waits 200 candles.

## Result: average per trade after cost, in R (R = the amount risked)

| coins | 15m | 1h | 4h | 1d |
|---|---|---|---|---|
| A, 14 coins (2 years) | -0.16 (3,069) | +0.05 (866) | -0.10 (214) | -0.65 (42) |
| B, 14 coins | -0.20 (13,086) | -0.08 (3,559) | -0.04 (1,008) | -0.18 (152) |
| A, HOME + 龙虾 | -0.09 (305) | -0.34 (85) | +0.35 (20) | +0.38 (3) |
| B, HOME + 龙虾 | -0.25 (1,255) | -0.26 (302) | +0.10 (68) | +0.02 (13) |
| A, HOME, operator's year | -0.13 (148) | -0.73 (40) | +0.41 (8) | none |
| B, HOME, operator's year | -0.31 (547) | -0.39 (133) | -0.08 (31) | -0.55 (5) |

In brackets: number of trades. **No row's 95 % interval lies above zero**: the positive ones are too few or too close
to zero (14 coins 1h: -0.10 to +0.19).

- **Coming back to the candles happens, but not because of them.** After the peak, price returned in about 66 % of
  cases within 50 candles (fake zone 65 %) and about 83 % within 200 (fake 83 %).
- **After coming back**, the old peak was reached before the stop about 1 time in 4 (27 % on A 15m, fake 27 %).
- **Against fake zones:** no timeframe clears the bar. Up and down trends behave alike; 1 or 2 counter candles too.
- **The method check held this time:** on random prices real minus fake is +0.012 (A) and -0.007 (B), both around 0.

## How many such patterns, and how often price came back (`counts.md`, `count.py`)
All 16 coins, four timeframes: 52,869 patterns. In 23,572 (45 %) price first got 2 average candles away; in the rest it
broke the counter candle first (checked on 1h: 99.9 % of them). Of those that got away, 22,985 (98 %) came back to the
candle at some time, 65 % within 50 candles, 83 % within 200. Fake zones: 97 % ever.

## Two red candles in one trend (`stairs.md`, `stairs.py`, addendum 2)
Red 1 = the pause nearer the peak, red 2 = the deeper one. 16 coins, four timeframes, 4,174 two-zone trends, 1,928
got away first. Within 200 candles: back to red 1 81 % (fake 82), on to red 2 63 % (65); of those that reached red 1,
78 % went on to red 2 (79). Within 50: 65 % (63) and 38 % (37). Up: 83 / 63. Down: 80 / 63. Random prices: the same
pattern (84 / 70). HOME alone is higher than its fake zones (88 v 82, 71 v 66) but the 95 % intervals include zero.
On the 21 Dec example the rule finds both zones; to 22 Dec 22:15 price reached red 1 (low 0.00549) and not red 2.

## The operator's example (HOME, 21 Dec 2026, 15:00-18:45 India time)
15m, from 0.0030 to 0.0082; on spot one pattern completes (zone 0.00561-0.00598, known 17:30). No HH/HL trend had
formed, so A takes nothing. B: peak seen 18:15, price back in the zone 22 Dec 08:00 (entry), stop at 0.00557 hit
18:15 (low 0.00554), then up to 0.0068; the old peak 0.0082 not reached by 21:45.

## Limits
One definition of run, zone, peak and stop; a wider stop or other numbers were not tried, and doing so on this data
would be fitting to the answer. Order of prices inside a candle unknown (fill candle can only lose). Funding not
counted. 4h and 1d samples on two coins are tiny.

## Rerun

    python -I research/fvg/check_random.py <empty scratch folder>
    python -I research/ccz/pullback.py <folder of the 14 old coins> data/research/fvg_new <that scratch folder>
