# Hack study: rules, written before any price was looked at (2026-12-25)

Operator: put the useful part of A016 (protocol events) into A003: a live hack feed, with proper research.

## Questions
1. Which free list shows a hack first, and how late?
2. When a coin's protocol is hacked, how much of the fall is still to come **after the public alert**?

## Data
- **SlowMist Hacked** (hacked.slowmist.io, public, no key, no robots.txt): date, target, text, loss, method, and usually a
  link to the X post that raised the alarm. The number of an X post holds the time it was posted to the millisecond, so the
  **alert time** is known without reading X.
- **DefiLlama /hacks**: date (no hour), amount, technique, protocol id. A copy saved here on 2026-11-08 shows what was missing then.
- Lateness of SlowMist: old copies of its page in the Wayback Machine, if reachable. *(2026-12-25: not reachable, this network
  puts its own certificate in front of web.archive.org; not worked around. The agent's `first_seen` will measure it from now on.)*
- Prices: Binance 1h spot candles.

## Which coin belongs to a hack
Only by name: the target's name, without filler words (protocol, finance, network, bridge, v2 ...), equals the name of one
Binance coin, or of one DefiLlama protocol whose ticker is a Binance coin. Two candidates = no coin. Stablecoins, wrapped
coins and exchanges' own hacks without a coin are left out. The same function is used live.

## The test
Events: loss of 1 million USD or more, alert time known, coin on Binance with candles from 24 h before to 7 days after,
2021 to 2026. One event per coin and week (the first).
- **Before:** price 24 h before the alert to the first full hour after the alert.
- **After (main):** from that hour, 24 h. Also declared: 1 h, 4 h, 72 h, 7 days.
- All less Bitcoin's move in the same hours.

**Proven** = the 99 % interval (0.05 / 5, resampling whole weeks) leaves out zero, and both halves of the events, split by
date, point the same way. Under 30 events: "too few", whatever the average says.

## What gets built whatever comes out
The feed itself: new incident, source, loss, coin, time first seen here. It is a fact, not a forecast. It never says sell.
