# News study: rules, written before any price was looked at (2026-12-26)

Operator: build A006 (macro calendar) completely, with proper research. Rules R11 and D08 wait for it: "no new trade in the
30 minutes before big news, let the first candle after it close".

## Questions
1. Which US releases really move crypto (and EUR), how much more than the same minutes of an ordinary day, and for how long?
2. Is the half hour **before** the news any different?
3. Does the surprise (actual less forecast) say which way, and is anything left after the first 30 minutes?
4. D08 says "the first move often turns round". Does it?

## Data
- Past calendar: `Ehsanrs2/Forex_Factory_Calendar` on Hugging Face (MIT by its uploader, scraped from Forex Factory), 2007 to 2025-04-07,
  with actual, forecast, previous. Research only, never read by the agent. Most rows carry no
  hour (midnight in Tehran) and some are an hour off, so only the **day as written** is taken; the hour is the official one (8:30, 10:00,
  14:00 New York). Checked against the Fed's own list and the weekday of the jobs reports (`fetch.py check`).
- Fresh years nobody has looked at (2025-04 to 2026-11): Fed decisions from the Fed's own page, GDP and PCE days from BEA's file.
- Prices: Binance 5-minute candles, BTC, ETH, SOL, and EURUSDT as a stand-in for the euro. From 2020-01.

## Groups (one event per group and day)
fomc (14:00), cpi, jobs, ppi, retail, pce, gdp (advance), claims (8:30), ism (manufacturing or services), jolts (10:00), minutes (14:00).
A day on which two groups fall on the same minute belongs to the first of this order: fomc, cpi, jobs, pce, gdp, ppi, retail, ism, jolts, minutes, claims.

## Measures
- Move = ln(highest / lowest) inside a window. Windows in minutes from the release: -60..-30, -30..0, 0..5, 5..30, 0..30, 30..60, 60..120, 120..240, 240..1440.
- Each event is divided by the median of its own ordinary days: the same New York clock time, 7, 14, 21 and 28 days before and
  after, without days that carry any group but claims within four hours. At least three such days, else the event is left out.
- Result = median of the ratios, interval by resampling events (10,000 times).

## What counts as shown
- **Main test:** BTC, window 0..30, eleven groups: the 99.5 % interval (0.05 / 11) leaves out 1 **and** both halves of the events
  by date point the same way. Under 20 events: "too few".
- Everything else (other windows, coins) is described with a 95 % interval and called so.
- **Direction** (cpi, jobs, pce, ppi, retail): hot = higher inflation, more jobs or sales than forecast (core figure first, the headline when the
  core met the forecast). Share of events with BTC down after hot and up after cool, in 0..30 and in 30..240. Shown only if the
  99 % interval (Wilson) leaves out 50 % in both halves together and both halves lean the same way.
- **First move turns:** share of events (fomc, cpi, jobs) whose 5..60 return has the other sign than 0..5. Same rule.
- Fresh years: fomc, pce and gdp again, same measure, reported next to it.

## What gets built whatever comes out
The calendar, the actual against the forecast, and "quiet time" around the groups that are shown to move prices. A quiet time can
only refuse a new paper entry. It never says buy or sell.

## Added before looking (2026-12-26): rule B15, the dollar
B15 says: watch the dollar index (DXY) only while its rolling link with Bitcoin is under -0.5. Test: daily closes, DXY (Yahoo, `DX-Y.NYB`) and BTC,
2020 to 2026. Link = correlation of the daily changes over the last 20 trading days, known at the close. On days with a link under -0.5:
share of days on which Bitcoin's change on the **next** DXY day is opposite to the dollar's change today. Same rule for "shown" as Direction.
Also given: the same share on all days, and how much of the time the link is under -0.5.
