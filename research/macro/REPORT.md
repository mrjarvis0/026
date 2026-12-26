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

## What was built from it
Quiet time, for the five releases that were shown: 30 minutes before (rule R11, the operator's book), after it until the last window in which
Bitcoin, Ether and Solana all still moved more: **Fed 2 hours, CPI 1 hour, jobs, PCE and PPI 30 minutes**. T01 opens no new paper trade then.
A test keeps `groups.py` equal to `results.json`.

## Limits
- That a quiet time makes T01 lose less was **not** measured. It avoids a jump whose side nobody knows; it is no way to earn.
- 5-minute candles: the first seconds, spreads and slippage are not in them.
- The past calendar was scraped by a third party and carried no usable hour; days were checked against the Fed (32 of 32) and the weekday of the jobs report.
- The windows after the release were read from the same data that showed the effect; only the first 30 minutes were the declared test.
- India: no price data of Indian stocks around RBI days was at hand, so the RBI has a date in the calendar and no quiet time.
