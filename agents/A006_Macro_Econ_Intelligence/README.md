# A006: Macro/Econ Intelligence

> **Status: `partial`** · trust 1 (read-only) · `execution_enabled: false` · Intelligence Team (A-series)
> Economic releases that move crypto, stocks, currencies and gold: dates, expectations, official results, quiet times; beside them interest rates, bond yields, currencies and India's figures.
> Run: `python -m agents.A006_Macro_Econ_Intelligence.cli doctor | poll | rates | calendar --days 30`; tests: `python -m pytest agents/A006_Macro_Econ_Intelligence`.
> Design: [spec](../../docs/superpowers/specs/2026-12-26-a006-macro-calendar-design.md). Evidence: [research/macro/REPORT.md](../../research/macro/REPORT.md).

## What it knows
| Release | Shown to move (times the ordinary range) | T01's quiet time | Result read from |
|---|---|---|---|
| **Fed decision** | US stocks 3.1, currencies 3.2, Bitcoin 2.9 | 30 min before to 2 h after | the Fed's own statement |
| **Jobs report** | US stocks 3.0, currencies 3.1, gold 2.8, Bitcoin 2.2 | 30 min before and after | BLS |
| **CPI** | US stocks 3.0, currencies 3.0, gold 1.9, Bitcoin 2.1 | 30 min before to 1 h after | BLS |
| **PPI** | US stocks 1.8, currencies 1.4, Bitcoin 1.5 | 30 min before and after | BLS |
| **PCE prices** | currencies 1.4, Bitcoin 1.7 | 30 min before and after | BEA |
| ISM surveys | US stocks 1.4, currencies 1.5, gold 1.4 | none | not read (private) |
| GDP, retail sales, JOLTS, Fed minutes | currencies 1.8, 1.5, 1.2, 1.7 | none | BEA, Census, BLS, none |
| RBI, India's CPI, industry, GDP | nothing was shown for the Nifty | none | RBI, statistics ministry |
| ECB, Bank of England, Bank of Japan | not measured | none | the new rate in `rates`, not as a result |

It never says "buy" or "sell": the surprise told Bitcoin's way only while it was happening; after half an hour nothing was left to follow.

## Nobody types a date
Each date comes from its publisher (Fed, BEA, ECB, Bank of England, Bank of Japan, RBI, New York Fed) or, for BLS and Census more than a month ahead, from a public copy of
the agencies' schedules. A surer list beats a less sure one, this week's list beats all, and a difference is written next to the release. India's statistics ministry has
fixed days. `config/schedule.yaml` is only the last resort for 2027.

## Three forecasts, not one
Forex Factory (unofficial, this week only, best measured), then **Kalshi** (people put money on the figure, weeks ahead), then the **Cleveland Fed** (official, prices only).
The best one that answers is the forecast; the others stand beside it. All are frozen when the release is out.

## The minutes after a release
A run that starts within 12 minutes of a release stays, keeps the laptop awake, and asks 3, 6, 10, 20 ... seconds after it until the figure is there (up to 20 minutes, then
less often for ten days). It has a lane of its own in the supervisor. When 026 is closed or the laptop sleeps: the Windows task of `live/install-macro-task.ps1` starts the same run and keeps its own times fresh (`bootstrap/wake.py`).

## Files
| File | Job |
|---|---|
| `groups.py` | the releases: hour, zone, names, what they move, quiet time |
| `sources.py` | the United States and the weekly list; one reader per page, raises when a page changed |
| `world.py` | other central banks and India |
| `forecasts.py` | Kalshi, Cleveland Fed, and which expectation counts |
| `agenda.py` | puts it together, freezes forecasts, looks for results, waits for a release |
| `context.py` | rates, yields, currencies, India's newest figures |
| `cli.py` | doctor, poll, rates, calendar |

Output (not in git): `data/macro/calendar.json` (read by T01, the app and the bus), `context.json`, and `log.jsonl`: every result with the seconds it took and every moved date.
Platform side: `bootstrap/relays/a006.py`, started by the supervisor every 10 minutes (most runs ask nobody).

## Known limits
- Built 2026-12-26: no release has been read live in the minutes after it came out yet. First chances: India's industry 28 December, JOLTS 5 January, **jobs 8 January, CPI 13 January 2027**.
- A result is taken when the office shows the month before the release (JOLTS: two before). After a government shutdown that can be another month; then there is no result rather than a wrong one.
- The dollar index is worked out once a day from the ECB's fixing (106.21 against 106.06 at the exchange on 24 December), not a live price. India's wholesale prices are left out: the ministry's interface ends in April 2026.
- The copy of the schedules belongs to a third party. If it dies, the New York Fed (this month), this week's list and the typed list of 2027 are left.
