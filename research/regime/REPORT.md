# Trend or chop: report, 2026-12-25

Rules were fixed before the run (`PLAN.md`). Numbers: `results.json`. 24 coins, two years, 105,000 moments.

**No label knows whether the next day will trend.** The next 24 h are equally straight after "trend" and after "chop".

| Label | Says "trend" | Next 24 h straighter by | 95 % | Both years up? |
|---|---|---|---|---|
| T01, ADX on 4h | 86 % of the time | -0.006 | -0.014 to +0.002 | no |
| T03, 15m and 1h together | 82 % | 0.000 | -0.005 to +0.005 | no |
| T03, daily price above its 50-day average | 36 % | +0.004 | -0.005 to +0.013 | yes, but not proven |

(0.21 is the average straightness; 1 is a straight line.) Following the trend earned no more in "trend" than in "chop" with any
of them. Looked at afterwards, over the next 4 h: the same picture.

## What is kept
- **Shared: T03's daily rule**, which is already on the bus and which the orchestrator already reads. It was the best of the
  three on both spans, though not proven here, and it passed the older test on BTC and ETH as a trading rule (`research/trend`).
- **T01's and T03's own labels stay where they are**, as notes in their diaries. A010 is dropped: a shared agent would only
  have spread a label that says nothing.
- Nobody's trading was changed.

## Worth knowing
T01 can raise its own ADX limit after losses "in chop" (`strategy/reflection.py`). That lesson rests on this label, so it
can only trade less, not better.
