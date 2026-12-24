"""In-memory market state: full symbols get ring buffers of 1 s bars, the latest book and spread
history; light symbols get their 24 h ticker and a minute of 1 s price samples.

Raw ticks live only here (bounded deques) and are never persisted.
"""
from __future__ import annotations

from collections import deque

from .features import Bar1s, mid_and_spread_bps
from .symbols import pair

# A silence longer than this on a stream is an outage: what happened in it was not observed.
GAP_MS = 5000
# miniTicker is pushed only when something changed: on a live connection quiet top-50 coins went 43 s
# without one (measured 2026-11-29), so silence up to this long means "unchanged", not "unknown"
LIGHT_GAP_MS = 60_000
FLOW_WINDOW_S = 900
LARGE_TRADE_USD = 100_000.0  # a single aggressive order of at least this much is listed


class SymbolState:
    def __init__(self, symbol: str, maxlen: int = 900):
        self.symbol = symbol
        self.maxlen = maxlen
        self.bars: deque[Bar1s] = deque(maxlen=maxlen)
        self.book: dict[str, list[tuple[float, float]]] = {"bids": [], "asks": []}
        self.last_msg_ms: int | None = None  # either stream
        self.last_kline_ms: int | None = None
        self.last_depth_ms: int | None = None
        self.spreads: deque[float] = deque(maxlen=900)  # one sample per second
        self._last_spread_sec: int | None = None
        self.large_trades: deque[dict] = deque(maxlen=10)  # newest last
        self.profile: dict | None = None  # large resting orders, from the polled REST book
        self.profile_ms: int | None = None
        self.meter: dict | None = None  # turbulence meter, from hourly candles
        self.reset_flow()

    def reset_flow(self) -> None:
        self.flow: deque[list] = deque(maxlen=FLOW_WINDOW_S)  # [second, buy usd - sell usd]
        self.flow_since_ms: int | None = None
        self._trade_id: int | None = None

    def on_trade(self, d: dict, now_ms: int) -> None:
        """Binance aggTrade payload. `m` true = the buyer was resting, so the aggressor sold.
        Ids are consecutive per symbol: a jump means trades were missed, and the flow restarts."""
        trade_id, price, qty = int(d["a"]), float(d["p"]), float(d["q"])
        side = "sell" if d["m"] else "buy"
        if self._trade_id is not None:
            if trade_id <= self._trade_id:
                return
            if trade_id != self._trade_id + 1:
                self.reset_flow()
        self._trade_id = trade_id
        if self.flow_since_ms is None:
            self.flow_since_ms = now_ms
        usd, sec = price * qty, now_ms // 1000
        signed = usd if side == "buy" else -usd
        if self.flow and self.flow[-1][0] == sec:
            self.flow[-1][1] += signed
        else:
            self.flow.append([sec, signed])
        if usd >= LARGE_TRADE_USD:
            self.large_trades.append({"ms": int(d["T"]), "side": side, "price": price, "qty": qty, "usd": round(usd, 2)})
        self.last_msg_ms = now_ms

    def on_kline(self, k: dict, now_ms: int) -> None:
        """Binance kline_1s `k` payload. Up to GAP_MS of skipped seconds are filled flat (last close,
        zero volume) so bars stay contiguous 1 s apart; a longer gap restarts the window, so every
        feature stays unknown until enough has been observed again. Older klines are ignored."""
        t = int(k["t"]) // 1000 * 1000
        bar = Bar1s(t, float(k["o"]), float(k["h"]), float(k["l"]), float(k["c"]), float(k["v"]), float(k["V"]))
        if self.bars:
            last = self.bars[-1]
            if t < last.ts:
                return
            if t == last.ts:  # in-progress update of the same second
                self.bars[-1] = bar
                self.last_msg_ms = self.last_kline_ms = now_ms
                return
            if t - last.ts > GAP_MS:
                self.bars.clear()
            else:
                for ts in range(last.ts + 1000, t, 1000):
                    self.bars.append(Bar1s(ts, last.close, last.close, last.close, last.close, 0.0, 0.0))
        self.bars.append(bar)
        self.last_msg_ms = self.last_kline_ms = now_ms

    def on_depth(self, bids: list, asks: list, now_ms: int) -> None:
        self.book = {
            "bids": [(float(p), float(q)) for p, q in bids],
            "asks": [(float(p), float(q)) for p, q in asks],
        }
        if self.last_depth_ms is not None and now_ms - self.last_depth_ms > GAP_MS:
            self.spreads.clear()
            self.reset_flow()  # depth arrives every second: this long without it was an outage
        self.last_msg_ms = self.last_depth_ms = now_ms
        sec = now_ms // 1000
        if sec != self._last_spread_sec:
            ms = mid_and_spread_bps(self.book["bids"], self.book["asks"])
            if ms is not None:
                self.spreads.append(ms[1])
                self._last_spread_sec = sec


class LightState:
    def __init__(self, symbol: str):
        self.symbol = symbol
        self.price: float | None = None
        self.open_24h = self.high_24h = self.low_24h = self.quote_volume_24h = None
        self.last_msg_ms: int | None = None
        self.samples: deque[tuple[int, float]] = deque(maxlen=90)  # one (ms, price) per second

    def on_ticker(self, d: dict, now_ms: int) -> None:
        """Binance miniTicker payload."""
        price = float(d["c"])
        o, h, low, q = (float(d[k]) for k in ("o", "h", "l", "q"))
        if self.last_msg_ms is not None and now_ms - self.last_msg_ms > LIGHT_GAP_MS:
            self.samples.clear()  # the unobserved stretch is not a flat minute
        self.price, self.open_24h, self.high_24h, self.low_24h, self.quote_volume_24h = price, o, h, low, q
        self.last_msg_ms = now_ms
        if not self.samples or now_ms // 1000 != self.samples[-1][0] // 1000:
            self.samples.append((now_ms, price))


class MarketState:
    def __init__(self):
        self.symbols: dict[str, SymbolState] = {}  # full tier
        self.light: dict[str, LightState] = {}
        self.pairs: dict[str, str] = {}  # "btcusdt" -> "BTC/USDT", for routing stream messages
        self.dropped: set[str] = set()  # once routed, no longer watched: their last messages are late, not wrong
        self.feed_state: str = "down"  # live | reconnecting | down
        self.feed_since: str | None = None
        self.bad_messages: int = 0  # malformed feed messages dropped
        self.symbol_errors: int = 0  # get_streams() failures survived

    def symbol(self, name: str) -> SymbolState:
        if name not in self.symbols:
            self.symbols[name] = SymbolState(name)
            self._index()
        return self.symbols[name]

    def _index(self) -> None:
        before, self.pairs = self.pairs, {pair(n): n for n in (*self.symbols, *self.light)}
        self.dropped = (self.dropped | set(before)) - set(self.pairs)

    def set_symbols(self, names: list[str]) -> None:
        """The full tier. A newly selected symbol appears at once, with every value unknown."""
        self.symbols = {n: self.symbols.get(n) or SymbolState(n) for n in names}
        self._index()

    def forget_light_history(self) -> None:
        """Called while the feed is not live: prices are not compared across an outage."""
        for s in self.light.values():
            s.samples.clear()

    def set_light(self, names: list[str]) -> None:
        self.light = {n: self.light.get(n) or LightState(n) for n in names}
        self._index()
