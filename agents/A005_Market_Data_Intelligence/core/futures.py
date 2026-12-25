"""USDT perpetual futures, public data only: mark / index / funding for the Top-N, plus order book,
liquidations, open interest and long/short ratio for the selected coins.

Binance routes futures streams by kind: mark price and liquidations on /market, books on /public.
Anything not observed is None. Rows are keyed by the spot symbol; `contract` says what was read.
"""
from __future__ import annotations

import asyncio
import json
import logging
import time
import urllib.parse
import urllib.request
from collections import deque
from typing import Callable, Iterable

from . import features as f
from .crowding import READING_STALE_MS
from .feed import CONNECT, _pause, run_feed

log = logging.getLogger("a005.futures")

MARKET_ENDPOINTS = ("wss://fstream.binance.com/market/stream?streams=",)
PUBLIC_ENDPOINTS = ("wss://fstream.binance.com/public/stream?streams=",)
REST = "https://fapi.binance.com"

MARK_STALE_MS = 10_000   # light mark price is pushed every 3 s
BOOK_STALE_MS = 5_000
STATS_STALE_MS = 180_000  # open interest and ratio are polled every STATS_EVERY_S
STATS_EVERY_S = 60.0
LIQ_WINDOW_MS = 300_000
BOOK_LEVELS = 12


def contracts(symbols: Iterable[str], perps: set[str]) -> dict[str, tuple[str, int]]:
    """{"PEPE/USDT": ("1000PEPEUSDT", 1000)}; symbols without a USDT perpetual are left out."""
    out = {}
    for sym in symbols:
        base, _, quote = sym.partition("/")
        if quote != "USDT":
            continue
        for contract, multiplier in ((f"{base}USDT", 1), (f"1000{base}USDT", 1000)):
            if contract in perps:
                out[sym] = (contract, multiplier)
                break
    return out


def _get(path: str, timeout: float = 30):
    with urllib.request.urlopen(REST + path, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def fetch_perps() -> set[str]:
    return {row["symbol"] for row in _get("/fapi/v1/premiumIndex")}


def fetch_stats(contract: str) -> dict:
    """Open interest (contract units) and the global account long/short ratio; each None if unavailable."""
    out, contract = {"open_interest": None, "long_short_ratio": None}, urllib.parse.quote(contract)
    for key, path, read in (
        ("open_interest", f"/fapi/v1/openInterest?symbol={contract}", lambda d: d["openInterest"]),
        ("long_short_ratio", f"/futures/data/globalLongShortAccountRatio?symbol={contract}&period=5m&limit=1",
         lambda d: d[-1]["longShortRatio"]),
    ):
        try:
            out[key] = float(read(_get(path, timeout=15)))
        except Exception as e:
            log.warning("%s for %s unavailable: %r", key, contract, e)
    return out


class _Status:
    def __init__(self):
        self.feed_state, self.feed_since = "down", None
        self.bad_messages = self.symbol_errors = 0


class PerpState:
    def __init__(self, contract: str, multiplier: int):
        self.contract, self.multiplier = contract, multiplier
        self.mark = self.index = self.funding_rate = self.next_funding_ms = self.mark_ms = None
        self.clear_full()
        self.full = False
        self.crowding: dict | None = None  # against the coin's own past, hourly (crowding.py)

    def clear_full(self) -> None:
        self.bids: list = []
        self.asks: list = []
        self.depth_ms = None
        self.liqs: deque[tuple[int, str, float]] = deque(maxlen=1000)  # (ms, side, usd)
        self.liq_since_ms = None
        self.oi = self.long_short = self.stats_ms = None


class FuturesState:
    def __init__(self):
        self.market, self.public = _Status(), _Status()
        self.perps: set[str] = set()
        self.rows: dict[str, PerpState] = {}
        self._full: list[str] = []
        self._light: list[str] = []
        self._by_name: dict[str, str] = {}  # "btcusdt" -> "BTC/USDT"

    def set_symbols(self, full: list[str], light: list[str]) -> None:
        self._full, self._light = list(full), list(light)
        self._rebuild()

    def set_perps(self, perps: set[str]) -> None:
        self.perps = set(perps)
        self._rebuild()

    def _rebuild(self) -> None:
        rows = {}
        for sym, (contract, mult) in contracts(dict.fromkeys([*self._full, *self._light]), self.perps).items():
            row = self.rows.get(sym)
            if row is None or row.contract != contract:
                row = PerpState(contract, mult)
            full = sym in self._full
            if row.full and not full:
                row.clear_full()  # a later re-selection must not show what was seen before
            row.full = full
            rows[sym] = row
        self.rows = rows
        self._by_name = {r.contract.lower(): s for s, r in rows.items()}

    def market_streams(self) -> list[str]:
        out = []
        for r in self.rows.values():
            name = r.contract.lower()
            out += [f"{name}@markPrice@1s", f"{name}@forceOrder"] if r.full else [f"{name}@markPrice"]
        return out

    def public_streams(self) -> list[str]:
        return [f"{r.contract.lower()}@depth20@500ms" for r in self.rows.values() if r.full]

    def apply(self, stream: str, data: dict, now_ms: int) -> None:
        """Route one stream message. Raises on anything malformed or unknown."""
        name, _, kind = stream.partition("@")
        row = self.rows.get(self._by_name.get(name, ""))
        if row is None:
            return  # straggler for a symbol just dropped
        if kind.startswith("markPrice"):
            row.mark, row.index = float(data["p"]), float(data["i"])
            row.funding_rate = float(data["r"]) if data["r"] != "" else None
            row.next_funding_ms, row.mark_ms = int(data["T"]), now_ms
        elif kind.startswith("depth20"):
            if row.full:
                row.bids = [(float(p), float(q)) for p, q in data["b"]]
                row.asks = [(float(p), float(q)) for p, q in data["a"]]
                row.depth_ms = now_ms
        elif kind == "forceOrder":
            if row.full:
                o = data["o"]
                # a forced SELL closes a long, a forced BUY closes a short
                row.liqs.append((now_ms, o["S"], float(o["ap"]) * float(o["z"])))
        else:
            raise ValueError(f"unknown stream {stream!r}")

    def set_stats(self, symbol: str, stats: dict, now_ms: int) -> None:
        row = self.rows.get(symbol)
        if row is not None and row.full:
            row.oi, row.long_short, row.stats_ms = stats["open_interest"], stats["long_short_ratio"], now_ms

    def tick(self, now_ms: int) -> None:
        """Track since when liquidations have been watched without a break."""
        live = self.market.feed_state == "live"
        for r in self.rows.values():
            if not (r.full and live):
                r.liq_since_ms = None
                r.liqs.clear()
            elif r.liq_since_ms is None:
                r.liq_since_ms = now_ms

    def _row(self, r: PerpState, now_ms: int) -> dict:
        mark_live = (self.market.feed_state == "live" and r.mark_ms is not None
                     and now_ms - r.mark_ms <= MARK_STALE_MS)
        mark = r.mark if mark_live else None
        index = r.index if mark_live else None
        per_coin = lambda v: None if v is None else round(v / r.multiplier, 12)
        out = {
            "contract": r.contract,
            "multiplier": r.multiplier,
            "full": r.full,
            "mark_price": per_coin(mark),
            "index_price": per_coin(index),
            "basis_bps": (mark - index) / index * 1e4 if mark and index else None,
            "funding_rate": r.funding_rate if mark_live else None,
            "next_funding_ms": r.next_funding_ms if mark_live else None,
            "crowding": r.crowding if r.crowding and now_ms - r.crowding["as_of_ms"] <= READING_STALE_MS else None,
        }
        if not r.full:
            return out
        book_live = r.depth_ms is not None and now_ms - r.depth_ms <= BOOK_STALE_MS
        bids, asks = (r.bids, r.asks) if book_live else ([], [])
        # same unit as mark_price: price per coin, size in coins (a 1000x contract holds 1000)
        bids, asks = ([(per_coin(p), q * r.multiplier) for p, q in side] for side in (bids, asks))
        spread = f.mid_and_spread_bps(bids, asks)
        liq = None
        if r.liq_since_ms is not None:
            recent = [(side, usd) for ms, side, usd in r.liqs if now_ms - ms <= LIQ_WINDOW_MS]
            liq = {
                "long_usd": round(sum(u for s, u in recent if s == "SELL"), 2),
                "short_usd": round(sum(u for s, u in recent if s == "BUY"), 2),
                "count": len(recent),
                "observed_s": min(now_ms - r.liq_since_ms, LIQ_WINDOW_MS) // 1000,
                "lower_bound": True,  # Binance pushes at most one liquidation per symbol per second
            }
        stats_live = r.stats_ms is not None and now_ms - r.stats_ms <= STATS_STALE_MS
        oi = r.oi if stats_live else None
        out.update({
            "bid": bids[0][0] if bids else None,
            "ask": asks[0][0] if asks else None,
            "spread_bps": spread[1] if spread else None,
            "imbalance_10": f.book_imbalance(bids, asks, 10),
            "book": {"bids": [[p, q] for p, q in bids[:BOOK_LEVELS]], "asks": [[p, q] for p, q in asks[:BOOK_LEVELS]]},
            "liquidations_5m": liq,
            "open_interest": None if oi is None else oi * r.multiplier,  # coins
            "open_interest_usd": round(oi * mark, 2) if oi is not None and mark else None,
            "long_short_ratio": r.long_short if stats_live else None,
        })
        return out

    def snapshot(self, now_ms: int) -> dict:
        return {"feed": {"market": self.market.feed_state, "public": self.public.feed_state},
                "symbols": {s: self._row(r, now_ms) for s, r in self.rows.items()}}


async def run_futures(state: FuturesState, stop: asyncio.Event, *, connect=CONNECT, clock=time.time,
                      perps: Callable[[], set[str]] = fetch_perps,
                      stats: Callable[[str], dict] = fetch_stats, refresh_s: float = 3600.0) -> None:
    """Both futures connections plus the slow REST polls (perpetual list, open interest, ratio)."""
    feeds = [
        asyncio.create_task(run_feed(status, streams, stop, apply=state.apply, connect=connect,
                                     clock=clock, endpoints=endpoints))
        for status, streams, endpoints in ((state.market, state.market_streams, MARKET_ENDPOINTS),
                                           (state.public, state.public_streams, PUBLIC_ENDPOINTS))
    ]
    next_perps = 0.0
    polled: dict[str, float] = {}
    try:
        while not stop.is_set():
            if clock() >= next_perps:
                try:
                    got = await asyncio.to_thread(perps)
                    if not got:
                        raise ValueError("perpetual list came back empty")
                    state.set_perps(got)
                    next_perps = clock() + refresh_s
                except Exception as e:
                    log.warning("perpetual list unavailable, keeping previous: %r", e)
                    next_perps = clock() + 30
            for sym, row in list(state.rows.items()):
                if stop.is_set():
                    break
                if row.full and clock() - polled.get(sym, 0.0) >= STATS_EVERY_S:
                    polled[sym] = clock()
                    try:
                        got_stats = await asyncio.to_thread(stats, row.contract)
                        state.set_stats(sym, got_stats, int(clock() * 1000))
                    except Exception as e:
                        log.warning("stats for %s failed: %r", row.contract, e)
            polled = {s: t for s, t in polled.items() if s in state.rows and state.rows[s].full}
            await _pause(stop, 1.0, asyncio.sleep)
    finally:
        for t in feeds:
            t.cancel()
        await asyncio.gather(*feeds, return_exceptions=True)
