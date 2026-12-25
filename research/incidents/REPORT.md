# Hack study: report, 2026-12-25

Rules were fixed before any price was read (`PLAN.md`). Every event: `results.json`.

## Which list is first?
| List | What was seen |
|---|---|
| **SlowMist** | On 2026-12-25 it had three hacks of 12-24 (Onyx L1, 17 million USD, among them); DefiLlama's newest was 12-22 |
| **DefiLlama** | A copy saved on 2026-11-08 had 1 of the 4 hacks of the three days before it, 17 of 21 of days 3 to 14, all of days 14 to 60 |
| Rekt News | Its feed carries essays, no incidents |
| Telegram alarm channels | Not reachable from this network |

Neither has everything, so A003 reads both. How late SlowMist itself is cannot be measured backwards (web.archive.org is
not reachable here); from now on `first_seen` against the alert time measures it.

## How much of the fall comes after the alert?
49 hacks of 1 million USD or more, 2021 to 2026, whose coin traded on Binance. The alert time is read from the number of the
X post SlowMist links to. All less Bitcoin's move.

| | Average | Median | 99 % interval | Fell | Verdict |
|---|---|---|---|---|---|
| 24 h **before** the alert | -4.6 % | -2.6 % | -8.5 to -1.2 | 71 % | proven |
| 1 h after | -0.4 % | -0.2 % | -1.4 to +0.4 | 53 % | not proven |
| 4 h after | -0.6 % | -0.1 % | -1.9 to +0.5 | 51 % | not proven |
| **24 h after** (main) | -0.7 % | -1.1 % | -2.6 to +1.9 | 61 % | **not proven** |
| 3 days after | -1.9 % | -2.7 % | -6.2 to +5.2 | 67 % | not proven |
| 7 days after | -3.6 % | -5.4 % | -8.4 to +2.1 | 63 % | not proven |

**The fall is mostly over when the alarm is raised.** Afterwards single coins fell hard (Resolv -33 % in a week) and others
rose hard (Initia +53 %). So the feed is information: "this coin's protocol was hacked, look at what you hold". It is no signal.
The New York Fed's staff report 1153 (2025) is said to find a larger fall of governance tokens (about 27 % in 24 h) and 36 % of
it before the hack is common knowledge. That comes from a search summary; the paper itself was not read.

## Limits
- 49 events. An effect of 2 % in a day could hide in that.
- The coin is matched by exact name only: Onyx L1 (XCN) or Gala Games are missed rather than guessed. Of 60 events, 11 had no
  Binance candles for the whole window (listed later or removed).
- Some entries are thefts from users of a protocol, not of the protocol itself.
- SlowMist's page is read as a page: if it changes, the poll fails loudly and claims nothing.

Sources: hacked.slowmist.io, api.llama.fi/hacks, data-api.binance.vision,
https://www.newyorkfed.org/medialibrary/media/research/staff_reports/sr1153.pdf (search summary only).
