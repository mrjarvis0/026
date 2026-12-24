# Green-run pullback: report, 2026-12-23

The operator's strategy: a coin with 8+ green candles (1-2 red ones allowed in between) is in an up trend; after 2-3
red candles at the top, buy where price comes back to (a) a fair value gap of the run, or (b) the 1-2 red candles
inside the run. Both together. Rules fixed before the run: `PREREGISTRATION.md`. Full tables: `results.md`; the same
study on random prices: `random.md`.

Data: 200 Binance spot coins by volume, 15m candles, up to 2 years (117 coins have the full 2 years). R = the amount
risked on one trade. Cost 0.20 % round trip.

## Verdict: it does not make money. No setting passes.

| his rules (N=8, K=2, target the run's high) | trades | winners | R after fee per trade | R before fee | fee |
|---|---|---|---|---|---|
| 15m FVG | 138,080 | 22 % | **-0.52** | +0.06 | 0.58 |
| 15m red candles | 258,055 | 30 % | **-0.38** | +0.04 | 0.42 |
| 1h FVG | 30,891 | 21 % | **-0.26** | +0.01 | 0.27 |
| 1h red candles | 71,837 | 30 % | **-0.15** | +0.03 | 0.18 |

On coins and months never used for choosing, 15m was -0.58 (FVG) and -0.52 (red candles).

**Tuned** (1152 settings per strategy, chosen on train, judged on unseen):

| | setting | train | unseen (95 %) |
|---|---|---|---|
| FVG | 4h, N=10, K=3, nearest gap only, stop 0.5 ATR, target 2R, stop at least 1 % | +0.01 | +0.08 [-0.11, +0.27], 301 trades |
| red candles | 4h, N=10, K=3, nearest only, stop 0.5 ATR, target 1R, stop at least 1 % | -0.05 | -0.08 [-0.25, +0.07] |

The tuned FVG is the only line above zero on unseen data, and its interval includes zero: **not proven**. FVG: 16 of
1152 settings were positive on both train and unseen. Red candles: not one setting was positive on train.

## "Price comes back to the zone with higher chance"

Barely. Within 50 candles it came back to 68 % of gaps and 71 % of red-candle zones; to fake zones at the same moments,
66 % and 69 %. The zone does add a little before fee (15m: +0.085 R for gaps, +0.064 R for red candles over a fake
zone; on random prices the same code gives -0.013 and +0.002). It is real but small: the fee is 5 to 7 times larger.

## Problems

1. **The fee.** On 15m the stop is about 0.4 % away and Binance takes 0.2 % a trade. Half the risk is gone at entry.
2. **Too many signals.** 469 a day on 15m across 200 coins (134 on 1h, 34 on 4h); a scan showed 450 orders waiting.
3. **A 10 USDT wallet cannot trade this.** The smallest order is 5 USDT on 182 coins and 1 USDT on 18. His rule of
   10 % a trade (1 USDT) is possible on 18 coins only.
4. **Several zones on one coin** are filled by the same fall and stop together.
5. **Tuning fools itself.** Picking the best of 1152 settings showed +0.21 R "profit" on random prices in the first run.
6. **Flattering data.** Today's top 200 leaves out coins that died, and no slippage is counted.

## Mistakes in my own test, found and fixed

- The fake zones were first asked in calmer times than the real ones, so their fee was higher and real looked better by
  0.15 R. Fixed (see the end of `PREREGISTRATION.md`); random prices could not show this.
- The first random prices drifted upward, which pays a buy-only rule. Now a fair-game path.
- The download held 33 tokenized stocks and 2 stablecoins; replaced before any result. 6 more stocks (AMDB, AXTIB,
  HOODB, METAB, MRNAB, QNTB) were noticed afterwards: under 1 % of the candles, not rerun.

## Limits

One definition of run, zone, stop. Order of prices inside a candle unknown (the fill candle can stop, not win; on random
prices this makes results about 0.06 R too low on 15m). Trades still open at the end of the data are not counted.
Coins move together.

## The paper bot

`bot.py` runs the same code forward, on paper: `his` rules and the two tuned settings, a diary in `data/trades.csv`.
No key, no order.

    python research/green_run/bot.py scan
    python research/green_run/bot.py run
    python research/green_run/bot.py status

## Rerun the study

    python research/green_run/runup.py fetch
    python research/green_run/runup.py study
    python research/green_run/runup.py study random
    python -m pytest research/green_run -q
