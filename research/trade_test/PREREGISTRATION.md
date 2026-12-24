# Trade test: do the odds come true? (written 2026-12-23, before any run)

The "Time Machine" of github.com/Jakeschincariol/day-trader-skill (MIT) gives the odds that a plan
(entry, stop, target) hits the target first, the stop first, or neither. Before the app shows such odds they are measured.

- **Trials.** 48 coins of `data/research/green_run` with 2 years of 15m candles (alphabetical, evenly spaced). Per coin 20 random moments,
  a random side, stop = 0.2 to 1.5 times the coin's average daily range, target 1, 1.5, 2 or 3 times the stop. No signal: the entry is random.
- **Two lengths.** Intraday: 15m candles, 24 h ahead, odds from the 60 days before. Swing: 1h candles, 7 days ahead, odds from the 365 days before.
- **Methods.** A: the repo's (each candle drawn at random from the same time of day, +-2). B: every real past stretch, as it happened.
  C: B, each stretch stretched or shrunk by today's volatility over the volatility then (average candle range of the last day / last week).
  0: the same three numbers for every trade (their average over the choosing half), a method that knows nothing.
- **Score.** Brier over the three outcomes (lower is better). A candle that touches both counts as the stop, for the odds and for the truth.
- **Rule.** The method with the lowest Brier on the even coins is used. What it is worth is read on the odd coins only.
- Nothing here can show an edge: entries are random. It only tells whether the odds can be believed.

## Addition, before any run on stocks and currencies (2026-12-23)
The operator wants crypto, stocks and forex in one place. Crypto had already been run (C was chosen); it is run again only because
method A now draws by the clock of the candle, which stocks need.
- 50 stocks (35 US, 15 Indian) and 20 currency pairs of `desktop/markets.json`, 2 years of hourly Yahoo candles, `fetch_yahoo.py`.
- Swing only: 35 hourly candles ahead for a stock (5 sessions), 120 for a currency; odds from the year before; the same methods, score and rule,
  symbols split even / odd. 20 moments per stock, 48 per pair. Intraday cannot be checked: Yahoo keeps 15m candles for 60 days only.

## Second addition, before these runs (2026-12-23)
Seen so far: crypto intraday and swing (C chosen), currencies swing (C chosen), stocks swing (A chosen, by 0.014 on the choosing half; on the other half
A and C cannot be told apart: -0.018 to +0.023). **Decision that leaves the rule above:** the app uses C everywhere, because one method is simpler and
nothing measured says A is better on stocks. It must still beat method 0 in every kind; a kind where it does not is not offered.
- Three lengths for each market. Hourly candles for the intraday stock (7 candles, one session) and currency (24), since Yahoo keeps 15m for 60 days only.
- Position: daily candles, 30 ahead for a coin (odds from 500 days), 21 for a stock or currency (odds from 1,250 days); stop 0.5 to 4 times the daily range.
