"""Net taker dollars from hourly klines. Binance kline row: [open ms, o, h, l, c, base vol, close ms, QUOTE VOL, trades, taker buy base, TAKER BUY QUOTE, ignore]."""
from __future__ import annotations

from typing import NamedTuple

WINDOWS = {"1h": 1, "4h": 4, "24h": 24, "7d": 168}
HOUR_MS = 3_600_000


class Candle(NamedTuple):
    close_ms: int
    quote: float   # dollars traded
    buy: float     # dollars bought by takers (market buys)


def parse_klines(rows) -> list[Candle]:
    out = []
    for r in rows:
        try:
            out.append(Candle(int(r[6]), float(r[7]), float(r[10])))
        except (IndexError, TypeError, ValueError):
            raise ValueError("unexpected klines row") from None
    return out


def closed(candles: list[Candle], now_ms: int) -> list[Candle]:
    """Only candles that have finished: the newest one is still forming and would understate the last hour."""
    return [c for c in candles if c.close_ms <= now_ms]


def net(c: Candle) -> float:
    return 2 * c.buy - c.quote  # buy - sell, because sell = quote - buy


def window_flows(candles: list[Candle], now_ms: int) -> dict[str, dict | None]:
    """Per window: net taker dollars, dollars bought by takers, dollars traded; None when the coin has fewer closed candles than the window."""
    cs = closed(candles, now_ms)
    out: dict[str, dict | None] = {}
    for k, h in WINDOWS.items():
        w = cs[-h:]
        out[k] = {"net": sum(net(c) for c in w), "buy": sum(c.buy for c in w), "quote": sum(c.quote for c in w)} if len(cs) >= h else None
    return out


def spark(candles: list[Candle], now_ms: int, hours: int = 24) -> list[float] | None:
    """Running total of net taker dollars over the last `hours` closed candles (one point each)."""
    cs = closed(candles, now_ms)[-hours:]
    if len(cs) < hours:
        return None
    out, run = [], 0.0
    for c in cs:
        run += net(c)
        out.append(round(run))
    return out
