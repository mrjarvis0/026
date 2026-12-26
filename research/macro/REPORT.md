# News study: report, 2026-12-26

Rules were fixed before any price was read (`PLAN.md`). All numbers: `results.json`, `dollar.json`. Run: `fetch.py days|fed|check|candles`, then `study.py`.

## Which news moves Bitcoin, and for how long
Range (highest to lowest price) after the release, against the same minutes of ordinary days one to four weeks before and after. BTC, 2020-01 to 2025-04.

| News | Releases | First 30 min | 99.5 % interval | Usual move, news against ordinary | 30 to 60 min | 1 to 2 h | 2 to 4 h | Verdict |
|---|---|---|---|---|---|---|---|---|
| **Fed decision** | 43 | **2.9 times** | 2.1 to 3.8 | 1.46 % against 0.56 % | 2.9 | 1.8 | 1.6 | shown |
| **Jobs report** | 61 | **2.2** | 1.9 to 3.2 | 1.27 % against 0.58 % | 1.1 | 1.0 | 0.9 | shown |
| **CPI** | 63 | **2.1** | 1.6 to 3.4 | 1.43 % against 0.61 % | 1.5 | 1.2 | 1.0 | shown |
| **PCE prices** | 61 | **1.7** | 1.2 to 2.0 | 0.85 % against 0.58 % | 1.0 | 1.1 | 1.1 | shown |
| **PPI** | 62 | **1.5** | 1.1 to 1.9 | 0.88 % against 0.55 % | 1.1 | 1.1 | 1.0 | shown |
| Fed minutes | 42 | 1.3 | 1.0 to 1.7 | | 0.9 | 0.9 | 0.9 | not shown |
| Retail sales | 54 | 1.2 | 0.95 to 1.5 | | 1.1 | 1.0 | 1.0 | not shown |
| JOLTS | 46 | 1.2 | 0.7 to 1.5 | | 1.0 | 1.0 | 0.9 | not shown |
| Jobless claims | 187 | 1.0 | 0.9 to 1.1 | | 1.0 | 1.1 | 1.0 | not shown |
| ISM surveys | 123 | 1.0 | 0.9 to 1.2 | | 1.0 | 1.0 | 1.0 | not shown |
| GDP, first estimate | 21 | 0.9 | 0.6 to 2.0 | | 1.1 | 1.0 | 0.8 | not shown |

- Ether and Solana look the same. The euro (EURUSDT) reacts harder: 3.2 times on Fed days, 3.0 on CPI.
- On Fed, CPI and jobs days Bitcoin's range passed 1 % within half an hour in about 7 of 10 cases; on ordinary days in about 1 of 10.
- It grew: CPI moved Bitcoin 1.2 times as much as usual in the earlier half of the releases (2020 to 2022) and 3.4 times in the later half.
- Fresh releases nobody had looked at (2025-04 to 2026-10): Fed 1.9 times (13), PCE 1.6 (18). Same direction, too few to prove anything alone.
- A paper of 2026 (Yang and Wang, Finance Research Letters 101) found about the same for the Fed: twice the usual hourly move and 2.5 times the volume in the first hour. Read as an abstract only.

## The half hour before
No different from an ordinary day (Fed 1.1, CPI 1.0, jobs 1.0). The reason to stay out before the news is not that it moves early; it is
that a trade opened then meets the jump with a stop measured on calm candles.

## Does the surprise say which way?
Share of releases on which Bitcoin fell after a hot figure and rose after a cool one:

| | First 30 minutes | From 30 minutes to 4 hours |
|---|---|---|
| CPI (54) | **69 %** (shown, 99 % interval over 50) | 46 % |
| Jobs (64) | 61 % (not shown) | 41 % |
| PCE (28), PPI (61) | 64 %, 66 % (not shown) | 39 %, 51 % |
| Retail sales (53) | 42 % | 51 % |

**It says the way only while it happens.** After half an hour nothing is left to follow. So A006 shows the surprise and names no side.

## Does the first move turn round (rule D08)?
Not shown: after the first five minutes the next 55 went the other way in 51 % (Fed), 44 % (CPI) and 52 % (jobs) of the cases.

## The dollar (rule B15)
The dollar index and Bitcoin were linked under -0.5 on 12 % of 1,738 days. On those days today's dollar said tomorrow's Bitcoin in 47 % of
211 cases: a coin toss. Not shown, so the rule gets no code.

## Second study: stocks, currencies, gold, India
The operator's objection to the first study: news moves crypto, stocks and forex, so ask all three. He was right. Rules in `PLAN.md` before any price was
looked at; numbers in `markets.json`, the days in `days.csv`; `markets.py fetch`, then `markets.py`. Range against the same time of ordinary days;
**bold** = shown (99.77 % interval over 1 and both halves over 1), in brackets the number of releases.

| News | S&P 500 future, hour | Euro, 30 min | Gold, hour | Bitcoin, 30 min (first study) | Nifty, next opening gap |
|---|---|---|---|---|---|
| Fed decision | **3.1** (19; shown by the whole day, 1.5 times, 57) | **3.2** (56) | 4.0 (19: too few) | **2.9** | 1.25 (57) |
| Jobs | **3.0** (24) | **3.1** (78) | **2.8** (24) | **2.2** | 1.1 (76) |
| CPI | **3.0** (27) | **3.0** (81) | **1.9** (27) | **2.1** | 1.4 (80) |
| PPI | **1.8** (27) | **1.35** (80) | 1.4 (27) | **1.5** | 1.0 (81) |
| PCE | 1.3 (26) | **1.4** (79) | 1.3 (26) | **1.7** | 1.0 (77) |
| ISM surveys | **1.35** (26) | **1.5** (133) | **1.4** (26) | 1.0 | 1.25 (137) |
| GDP | 1.1 (8) | **1.8** (27) | 1.9 (8) | 0.9 | 0.75 (38) |
| Retail sales | 1.1 (23) | **1.5** (68) | 1.1 (23) | 1.2 | 1.1 (71) |
| Fed minutes | 1.0 (12) | **1.7** (49) | 1.5 (12) | 1.3 | 0.8 (48) |
| JOLTS | 1.1 (22) | **1.2** (61) | 1.0 (22) | 1.2 | 1.1 (65) |
| Jobless claims | 1.1 (23) | 1.0 (186) | 1.1 (23) | 1.0 | 0.6 (23) |

- Currencies hear nearly everything; US stocks hear the Fed, jobs, CPI, PPI and ISM; Bitcoin the Fed, jobs, CPI, PCE and PPI.
- Described, not tested: pound and yen like the euro (Fed 5.0 and 4.6 times in the hour, 23 releases); the rupee moves on CPI (1.7) and jobs (2.5); Bank Nifty's gap after the Fed 1.4.
- **India:** neither US news (next opening gap), nor India's own CPI (1.2, 81), nor an RBI day (range of the day 1.0, 41) was shown to be wider than usual.
  That is about the size of the move of the index over a day or at the opening; the minutes after 10:00 on an RBI day are not in it.

## Which forecast can stand in for Forex Factory?
Average miss of the published figure in percentage points, on the same months of 2020 to 2025:

| | Forex Factory | Cleveland Fed's last nowcast | simply last month's figure |
|---|---|---|---|
| CPI (62) | **0.11** | 0.15 | 0.25 |
| Core CPI (62) | **0.12** | 0.15 | 0.15 |
| Core PCE (59) | **0.05** | 0.09 | 0.15 |

The nowcast is worse than Forex Factory and, for core CPI, no better than last month's figure. Kalshi's traded forecasts have not been measured: A006 writes all three
beside every result from now on.

## What was built from it
Quiet time, for the five releases that were shown: 30 minutes before (rule R11, the operator's book), after it until the last window in which
Bitcoin, Ether and Solana all still moved more: **Fed 2 hours, CPI 1 hour, jobs, PCE and PPI 30 minutes**. T01 opens no new paper trade then.
Which markets a release moves is shown in the app with its number. Two tests keep `groups.py` equal to `results.json` and `markets.json`.

## Limits
- That a quiet time makes T01 lose less was **not** measured. It avoids a jump whose side nobody knows; it is no way to earn.
- 5-minute candles: the first seconds, spreads and slippage are not in them.
- The past calendar was scraped by a third party and carried no usable hour; days were checked against the Fed (32 of 32) and the weekday of the jobs report.
- The windows after the release were read from the same data that showed the effect; only the first 30 minutes were the declared test.
- Hourly prices reach back to August 2024 only, so the Fed has 19 decisions there. October and November 2025 are left out for BLS and Census: the shutdown moved releases.
- Yahoo's prices are unofficial. India's CPI days before 2026 are the rule (the 12th or the next weekday), not a list.
