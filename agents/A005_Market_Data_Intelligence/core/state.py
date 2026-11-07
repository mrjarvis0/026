"""In-memory market state: per-symbol ring buffers of 1 s bars, the latest book, spread history.

Raw ticks live only here (bounded deques) and are never persisted.
"""
from __future__ import annotations

from collections import deque

from .features import Bar1s, mid_and_spread_bps


class SymbolState:
    def __init__(self, symbol: str, maxlen: int = 900):
        self.symbol = symbol
        self.maxlen = maxlen
        self.bars: deque[Bar1s] = deque(maxlen=maxlen)
        self.book: dict[str, list[tuple[float, float]]] = {"bids": [], "asks": []}
        self.last_msg_ms: int | None = None
        self.spreads: deque[float] = deque(maxlen=900)  # one sample per second
        self._last_spread_sec: int | None = None

    def on_kline(self, k: dict, now_ms: int) -> None:
        """Binance kline_1s `k` payload. Skipped seconds are filled flat (last close, zero volume)
        so bars stay contiguous 1 s apart; a kline older than the last bar is ignored."""
        t = int(k["t"]) // 1000 * 1000
        bar = Bar1s(t, float(k["o"]), float(k["h"]), float(k["l"]), float(k["c"]), float(k["v"]), float(k["V"]))
        if self.bars:
            last = self.bars[-1]
            if t < last.ts:
                return
            if t == last.ts:  # in-progress update of the same second
                self.bars[-1] = bar
                self.last_msg_ms = now_ms
                return
            # only the newest `maxlen` seconds can survive the deque anyway
            for ts in range(max(last.ts + 1000, t - self.maxlen * 1000), t, 1000):
                self.bars.append(Bar1s(ts, last.close, last.close, last.close, last.close, 0.0, 0.0))
        self.bars.append(bar)
        self.last_msg_ms = now_ms

    def on_depth(self, bids: list, asks: list, now_ms: int) -> None:
        self.book = {
            "bids": [(float(p), float(q)) for p, q in bids],
            "asks": [(float(p), float(q)) for p, q in asks],
        }
        self.last_msg_ms = now_ms
        sec = now_ms // 1000
        if sec != self._last_spread_sec:
            ms = mid_and_spread_bps(self.book["bids"], self.book["asks"])
            if ms is not None:
                self.spreads.append(ms[1])
                self._last_spread_sec = sec


class MarketState:
    def __init__(self):
        self.symbols: dict[str, SymbolState] = {}
        self.feed_state: str = "down"  # live | reconnecting | down
        self.feed_since: str | None = None
        self.bad_messages: int = 0  # malformed feed messages dropped
        self.symbol_errors: int = 0  # get_symbols() failures survived

    def symbol(self, name: str) -> SymbolState:
        if name not in self.symbols:
            self.symbols[name] = SymbolState(name)
        return self.symbols[name]

    def set_symbols(self, names: list[str]) -> None:
        keep = set(names)
        self.symbols = {n: s for n, s in self.symbols.items() if n in keep}
