# A006 macro calendar: design (2026-12-26)

**Asked:** build A006 completely, after proper research, starting from a small calendar (Fed, CPI, jobs). Three rules of the rule book and the
Events screen waited for it. The operator said yes to the calendar and to an own worktree; the choices below are the builder's.

**Why:** he trades by hand and T01 trades on paper. Both should know when the market will jump, and nobody should be told a side that is not there.

## Goals
1. Every release that was measured to move prices is known days ahead, in the right hour, also after a change of date.
2. Forecast as known before, official result minutes after, the difference.
3. T01 opens no new paper trade in the quiet time; Market warns the operator.
4. A source that cannot be read is said. An unread list is never a quiet week.

**Not goals:** a side, a score, a trade; yields, policy path, currencies (the 15 engines of the old plan); paid data.

## Approaches
| | For | Against |
|---|---|---|
| **Official dates, unofficial forecasts, official results (chosen)** | no key, no cost; the part that can disappear is only the forecast | six sources, some of them pages |
| One unofficial list for everything | one reader | this week only, no results, one owner can end it |
| A paid calendar | complete | money and a key for something mostly free |

## Sources (all probed 2026-12-26)
| What | From | Read |
|---|---|---|
| Fed decisions, minutes | federalreserve.gov calendar page | every 12 h. In November 2026 the Fed dropped its October 2027 decision, so its dates are never typed |
| PCE, GDP dates | BEA's own file | every 12 h |
| CPI, jobs, PPI, retail dates | White House schedule for 2027 | typed once a year in `config/schedule.yaml`: www.bls.gov refuses programs, and that is respected |
| ECB, Bank of England, Bank of Japan, RBI | their own pages | typed once a year |
| Forecast, last value, hour, late changes | Forex Factory's weekly file, unofficial | hourly |
| CPI, jobs, PPI, JOLTS results | BLS data interface, at most 20 of its 25 questions a day | from one minute after the release |
| Fed result | the statement's own words | same |
| GDP, PCE, retail results | BEA and Census news lists | same |

FRED and ALFRED do not answer from this network. ISM surveys have no open source for the result.

## Shape
`groups.py` (the releases, their hours, quiet times) - `sources.py` (one reader per page, raises when a page changed) - `agenda.py` (puts it together,
one file `data/macro/calendar.json`, plus `log.jsonl` of every result and moved date) - `cli.py`. One file instead of a database: 126 releases.
Platform side: `bootstrap/relays/a006.py` (supervisor, every 10 min), event `a006.macro.release`, brain namespace `macro`, bus question `next_release`.
T01 reads the file itself (rule R11). The app reads it in the events snapshot.

## Rules that must hold
- A forecast is frozen when its release is out.
- A result needs its own month; last month's figure is never shown as this month's.
- This week's list beats the yearly list on the date, and the note says so.
- Without a usable calendar T01 trades as before and logs it once. (Refusing everything would stop the paper bot whenever A006 is off.)

## Left for later
Yields and the dollar as context, India's own figures (CPI, GDP), an alert sound before big news.
