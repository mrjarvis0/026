# Crowding study: report, 2026-12-25

Rules were fixed before the run (`PLAN.md`). Numbers: `results.json`, `second.json`, `plain.json`.

## Answer
**One of six states says something, and only about size, never about side.** When open interest jumps (its 24 h change is in
the top 5 % of the coin's own last 30 days), the next 24 h move further than usual.

| State (against the coin's own past) | Events | Size of the next 24 h, beyond what the turbulence says | Side |
|---|---|---|---|
| **Open interest jumps** | 968 | **+0.18 of a usual day (0.02 to 0.36)** | -0.09 %, not proven |
| Open interest collapses | 1,020 | +0.05, not proven | +0.01 %, not proven |
| Funding very high | 1,118 | +0.13, not proven | +0.04 %, not proven |
| Funding very low | 12,867 | +0.08, not proven | -0.11 %, not proven |
| Everybody long | 999 | +0.08, not proven | +0.19 %, not proven |
| Everybody short | 1,068 | -0.02, not proven | +0.04 %, not proven |

Intervals are 99.6 % (12 tries). Funding: 184 coins; the others: 12 coins; two years to 2026-12-23.

**Tried once more on 12 coins the first run did not have** (rule written before): 970 events, +0.19 (95 %: 0.07 to 0.31),
both years positive, 11 of 12 coins positive. **Confirmed.**

In plain numbers, all 24 coins: after a jump the next day is bigger than usual in 47 of 100 cases (any hour: 38), twice the
usual in 18 (any hour: 12). So in 53 of 100 cases nothing bigger follows.

## What this means
- The popular reading "everybody is long, so it will fall" does not hold here: side was not proven for any state.
- A jump of open interest is a reason to expect a wider day (stop distance, size), not a reason to buy or sell.

## Checks
- Study and live code give the same state on every tested moment (`test_study.py`); no state changes when the future does.
- Binance's archive and its live list are the same numbers: 340 shared readings each of BTC and DOGE, open interest equal.
- The same events moved to random days: called proven in 6 of 480 cases (1.3 %; 0.4 % was meant). The intervals are a little
  too narrow, which is why the second run was made.

## Limits
- The second run is new coins, not new time: the same two years. Coins are big ones that still exist.
- The live list holds 29 days of changes, the study used 30.
- Liquidations could not be tested: no free history exists. A005 shows them live, as before.
- `docs/rules/STATUS.md` says F02 and F05 lack data because history is 30 days. The archive has it for years (this study used
  it). Proposed as its own task.
