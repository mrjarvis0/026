# Chart setups of the day-trader skill on crypto (written 2026-12-23, before any run)

The scanner of github.com/Jakeschincariol/day-trader-skill (MIT) lists US stocks that match a rule. Before the app lists coins by the same rules:
what came after a match?

- Coins: every one in `data/research/green_run` with at least 400 days of 15m candles (tokenized stocks are younger and fall out). UTC days.
- Rules on daily closes, as in the repo, and each one mirrored for a fall: 20-day breakout / breakdown; bull / bear flag (more than 10 % over the 10 days
  before the last 5, then 5 closes inside 5 %); average-20 reclaimed / lost; RSI 14 under 30 / over 70; the first turn after it.
- Opening range: crypto has no opening bell, so the first hour of the UTC day; a match is the first 15m close beyond it. Held to the end of that UTC day.
- After: 1 day and 7 days from the close of the match (opening range: to the end of the day), in the rule's direction,
  minus the average of all coins over the same days (so a rising market does not count as skill). Fee: 0.20 % a round trip.
- Interval: whole weeks drawn 4,000 times; 22 tests, so 99.77 % intervals (0.05 / 22).
- **Rule.** A setup may be shown as "did better than an average coin" only if its interval, after the fee, is above 0. All others: "no better than any coin".

## Addition, before any run on stocks and currencies (2026-12-23)
Crypto had been run (nothing passed). The same rules on 50 stocks and 20 currency pairs of `desktop/markets.json`: 10 years of Yahoo days; ahead 1 and 5 sessions.
- Stocks: minus the average stock of the same country over the same days. Opening range: the first hour, on 2 years of hourly candles, held to the last candle of the session.
- Currencies: minus the pair's own average move over all days (an average over pairs means nothing). No opening range: there is no opening.
- Costs a round trip are assumptions: stocks 0.05 %, currencies 0.02 %.
- Today's big companies are listed because they did well. The comparison with the average listed stock removes part of that, not all.
