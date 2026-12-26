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

## Second study, written before looking (2026-12-26): stocks, currencies, gold, India
The operator: news does not only move crypto; it moves crypto, stocks and forex. Right: the first study asked only crypto and the euro.

**Days.** The record above to 2025-04-07; the New York Fed's own calendar pages for 2025-04 to 2025-09 (BLS and Census releases); from 2025-12 the
dated copy of the agencies' schedules (`XOOMAR/us-economic-release-calendar`); Fed and BEA from their own lists. October and November 2025 are left
out for BLS and Census: the shutdown moved releases and no source at hand is sure. RBI: the days of its resolutions. India's CPI: the 12th, or the next weekday.

**Prices (Yahoo).** Hourly, about 2024-08 to 2026-12: S&P 500 and Nasdaq futures, gold futures, EURUSD, GBPUSD, USDJPY, USDINR. Daily since 2020: S&P 500, Nifty 50, Bank Nifty.

**Two tests per news and market**
1. *Hour:* range of the clock hour that holds the release, against the median of the same New York hour 7, 14, 21, 28 days before and after without news.
2. *Day:* S&P 500: range of the release day. Nifty: Indian trading is over when US news comes, so the **opening gap of the next Indian day** (|open / close before|);
   for the RBI the range of the day itself; for India's CPI (published after the close) the next opening gap. Against the days 7 to 28 days before and after.

**Shown** = the 99.77 % interval of the median ratio (0.05 / 22) leaves out 1 and both halves point the same way, in either test, 20 events or more.
A market counts for a news when its test is shown: US stocks = S&P (hour or day); forex = EURUSD (hour) or the first study's EURUSDT; gold; India = Nifty.
Nasdaq, the other pairs, USDINR and Bank Nifty are described, not tested. Direction is not asked again: the first study found nothing left after half an hour.

**Forecasts.** How good is a stand-in for Forex Factory? Average miss of the Cleveland Fed's last nowcast before the release and of Forex Factory's forecast against
the published figure, on the same months of 2020 to 2025: CPI, core CPI, core PCE, month on month.
