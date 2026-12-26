# A006: Macro/Econ Intelligence

> **Status: `partial`** · trust 1 (read-only) · `execution_enabled: false` · Intelligence Team (A-series)
> A calendar of the economic releases that move markets: dates, forecasts, official results, quiet times. Live since 2026-12-26.
> Run: `python -m agents.A006_Macro_Econ_Intelligence.cli doctor | poll | calendar --days 30`; tests: `python -m pytest agents/A006_Macro_Econ_Intelligence`.
> Design: [spec](../../docs/superpowers/specs/2026-12-26-a006-macro-calendar-design.md). Evidence: [research/macro/REPORT.md](../../research/macro/REPORT.md).

## What it knows
| Release | Quiet time around it | Result read from |
|---|---|---|
| **Fed decision** | 30 min before to 2 h after | the Fed's own statement |
| **CPI** | 30 min before to 1 h after | BLS data interface |
| **Jobs report, PPI** | 30 min before to 30 min after | BLS data interface |
| **PCE prices** | 30 min before to 30 min after | BEA |
| GDP, retail sales, JOLTS | none: not shown to move Bitcoin | BEA, Census, BLS |
| Fed minutes, ISM, weekly jobless claims | none | not read |
| ECB, Bank of England, Bank of Japan, RBI | none: not measured | not read; dates only |

Forecasts come from Forex Factory's weekly file. It is unofficial, covers this week only, and is the one part that can disappear any day.

## What it says, and what it does not
- "CPI at 13:30 UTC, forecast 0.3 %, came out at 0.4 %, above forecast." Never "buy" or "sell".
- In the study the surprise told Bitcoin's way only while it was happening; after half an hour nothing was left to follow.
- A quiet time only refuses a **new paper** entry of T01 (rule R11). Open trades, stops and exits are not touched.

## Files
| File | Job |
|---|---|
| `groups.py` | the releases: hour, zone, names, quiet time |
| `config/schedule.yaml` | official dates typed once a year (CPI, jobs, PPI, retail, ECB, BoE, BoJ, RBI) |
| `sources.py` | one reader per page or file; raises when a page no longer says what it did |
| `agenda.py` | puts it together, freezes forecasts, looks for results |
| `cli.py` | doctor, poll, calendar |

Output (not in git): `data/macro/calendar.json`, read by T01, the app and the bus; `data/macro/log.jsonl`, every result and every moved date with the time it was read.
Platform side: `bootstrap/relays/a006.py`, started by the supervisor every 10 minutes (most runs ask nobody).

## Once a year
In **October** the White House publishes next year's schedule, and the central banks theirs. Add the days to `config/schedule.yaml`. `doctor` warns 60 days
before the typed dates run out. The RBI's list for April 2027 on comes in March 2027. Fed, PCE and GDP dates need no hand.

## Known limits
- A result is taken when the statistics office shows the month before the release (JOLTS: two before). After a government shutdown that can be another month;
  then there is no result rather than a wrong one.
- Built 2026-12-26: no release has been read live in the minutes after it came out yet. The first are the jobs report of 8 January and CPI of 13 January 2027.
- Not built: yields, the policy path, currencies, India's own figures.
