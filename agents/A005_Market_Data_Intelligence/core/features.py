"""Pure feature functions over 1 s bars and order-book levels.

Every function returns None rather than guess when the data is insufficient.
Bars are contiguous 1 s klines, oldest first; `ts` is the open time in ms.
"""
from __future__ import annotations

import math
import statistics
from dataclasses import dataclass
from typing import Sequence

BookLevel = tuple[float, float]  # (price, qty)


@dataclass(frozen=True)
class Bar1s:
    ts: int  # open time, ms
    open: float
    high: float
    low: float
    close: float
    volume: float
    taker_buy: float


def mid_and_spread_bps(bids: list[BookLevel], asks: list[BookLevel]) -> tuple[float, float] | None:
    """(mid, spread in bps of mid) from the best bid/ask; None if a side is empty or crossed."""
    if not bids or not asks:
        return None
    bid, ask = bids[0][0], asks[0][0]
    if bid <= 0 or ask < bid:
        return None
    mid = (bid + ask) / 2
    return mid, (ask - bid) / mid * 1e4


def book_imbalance(bids: list[BookLevel], asks: list[BookLevel], depth: int = 10) -> float | None:
    """(sum bid qty - sum ask qty) / (sum both) over the top `depth` levels."""
    b = sum(q for _, q in bids[:depth])
    a = sum(q for _, q in asks[:depth])
    return (b - a) / (b + a) if b + a > 0 else None


def taker_buy_ratio(bars: Sequence[Bar1s], seconds: int = 10) -> float | None:
    """Taker-buy volume / total volume over the last `seconds` bars."""
    if seconds < 1 or len(bars) < seconds:
        return None
    w = bars[-seconds:]
    vol = sum(b.volume for b in w)
    return sum(b.taker_buy for b in w) / vol if vol > 0 else None


def log_return(bars: Sequence[Bar1s], seconds: int) -> float | None:
    """ln(close_last / close_{last-seconds}); None if that bar is missing (short history or gap)."""
    if seconds < 1 or len(bars) <= seconds:
        return None
    last, past = bars[-1], bars[-1 - seconds]
    if last.ts - past.ts != seconds * 1000 or past.close <= 0 or last.close <= 0:
        return None
    return math.log(last.close / past.close)


def realized_vol(bars: Sequence[Bar1s], seconds: int = 60) -> float | None:
    """Stdev of 1 s log returns over the last `seconds` seconds; None unless the whole window
    was observed (and it holds at least 10 returns)."""
    if len(bars) <= seconds:
        return None
    w = bars[-(seconds + 1):]
    if any(b.close <= 0 for b in w):
        return None
    rets = [math.log(w[i].close / w[i - 1].close) for i in range(1, len(w))]
    return statistics.pstdev(rets) if len(rets) >= 10 else None


def volume_stats(bars: Sequence[Bar1s], window: int = 300,
                 recent: int = 5) -> tuple[float, float, float, float] | None:
    """(z, mean volume of the last `recent` bars, mean and stdev of the history before them in
    `window`); z = (recent mean - history mean) / history stdev."""
    if recent < 1 or len(bars) < window or window - recent < 2:
        return None
    hist = [b.volume for b in bars[-window:-recent]]
    mean, sd = statistics.fmean(hist), statistics.pstdev(hist)
    if sd < 1e-9 * max(mean, 1e-12):  # constant history: the std is float noise, a z would be meaningless
        return None
    now = statistics.fmean(b.volume for b in bars[-recent:])
    return (now - mean) / sd, now, mean, sd


def volume_burst_z(bars: Sequence[Bar1s], window: int = 300, recent: int = 5) -> float | None:
    stats = volume_stats(bars, window, recent)
    return stats[0] if stats else None


def relative_strength(symbol_ret: float | None, btc_ret: float | None) -> float | None:
    """Symbol return minus BTC return; None if either is unknown."""
    if symbol_ret is None or btc_ret is None:
        return None
    return symbol_ret - btc_ret
