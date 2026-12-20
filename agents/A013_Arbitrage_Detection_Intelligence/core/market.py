"""The only network module in A013: public ccxt calls, no keys, nothing that places or moves anything.

Every other module is tested against a fake with this interface. One bad exchange never takes a cycle down:
``prices`` and ``wallets`` report it instead of raising, and a failing exchange is left alone for a minute
so a dead one cannot stall every 3 s cycle on its 15 s timeout.
"""
from __future__ import annotations

import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, wait
from typing import Any

from agents.A013_Arbitrage_Detection_Intelligence.core.types import Quote
from agents.A013_Arbitrage_Detection_Intelligence.core.verify import normalize_wallets

_BACKOFF_S = 60.0
_BACKOFF_MAX_S = 600.0       # a dead exchange is retried every 1, 2, 4 ... up to 10 minutes


def _default_factory(ccxt_id: str) -> Any:
    import ccxt
    return getattr(ccxt, ccxt_id)({"enableRateLimit": True, "timeout": 15000, "options": {"defaultType": "spot"}})


class Market:
    def __init__(self, cfg: dict, factory: Callable[[str], Any] | None = None,
                 clock: Callable[[], float] = time.time) -> None:
        self._cfg, self._clock = cfg, clock
        factory = factory or _default_factory
        entries = {name: dict(e) for name, e in cfg["exchanges"].items()}
        entries.update({name: {"ccxt_id": name} for name in cfg.get("watch_only") or []})
        self._names = list(entries)
        self._bids_asks = {name: bool(e.get("bids_asks")) for name, e in entries.items()}
        self._ex: dict[str, Any] = {}
        for name, entry in entries.items():
            try:
                self._ex[name] = factory(entry["ccxt_id"])
            except Exception:                    # unknown ccxt id: this exchange simply never answers
                self._ex[name] = None
        self._retry_at: dict[str, float] = {}
        self._fails: dict[str, int] = {}
        self._loading: set[str] = set()          # exchanges whose load_markets is still running in the background

    def _back_off(self, name: str, now: float) -> None:
        n = self._fails.get(name, 0)
        self._retry_at[name] = now + min(_BACKOFF_MAX_S, _BACKOFF_S * 2 ** n)
        self._fails[name] = n + 1

    def _pool(self) -> ThreadPoolExecutor:
        return ThreadPoolExecutor(max_workers=max(1, len(self._names)))

    def load(self) -> list[str]:
        """Warm up markets for every exchange in a thread pool; ids that loaded within ``load_deadline_s``, in
        config order. A slow one (Gate took 250 s) keeps loading in the background and is left alone by
        ``prices`` until it is done, so it cannot hold the recorder's start."""
        def one(name: str) -> str | None:
            self._loading.add(name)
            try:
                self._ex[name].load_markets()
                return name
            except Exception:
                return None
            finally:
                self._loading.discard(name)
        pool = self._pool()
        futures = {name: pool.submit(one, name) for name in self._names}
        done, _ = wait(futures.values(), timeout=self._cfg.get("load_deadline_s", 30.0))
        pool.shutdown(wait=False, cancel_futures=True)
        return [name for name, future in futures.items() if future in done and future.result()]

    def _quotes(self, name: str, ex: Any, now: float) -> dict[str, Quote]:
        tickers = ex.fetch_tickers()
        books = ex.fetch_bids_asks() if self._bids_asks[name] else None
        out: dict[str, Quote] = {}
        for symbol, ticker in tickers.items():
            if not symbol.endswith("/USDT"):
                continue
            src = books.get(symbol) if books is not None else ticker
            if not src:
                continue
            bid, ask, volume = src.get("bid"), src.get("ask"), ticker.get("quoteVolume") or 0
            if not bid or not ask or bid > ask or volume < self._cfg["min_quote_volume"]:
                continue
            stamp = src.get("timestamp") or ticker.get("timestamp")
            if stamp and now * 1000 - stamp > self._cfg["max_quote_age_s"] * 1000:
                continue
            out[symbol] = Quote(float(bid), float(ask), float(volume))
        return out

    def prices(self) -> tuple[dict[str, dict[str, Quote]], list[str]]:
        """{exchange: {"CKB/USDT": Quote}} for exchanges that answered, and the ids that did not."""
        now = self._clock()

        def one(name: str) -> tuple[str, dict[str, Quote] | None]:
            ex = self._ex.get(name)
            if ex is None or self._retry_at.get(name, 0.0) > now or name in self._loading:
                return name, None                # down, backing off, or still warming up (not a failure)
            try:
                quotes = self._quotes(name, ex, now)
            except Exception:
                self._back_off(name, now)
                return name, None
            self._fails.pop(name, None)
            return name, quotes
        pool = self._pool()
        futures = {name: pool.submit(one, name) for name in self._names}
        done, _ = wait(futures.values(), timeout=self._cfg.get("price_deadline_s", 8.0))
        pool.shutdown(wait=False, cancel_futures=True)       # a hung exchange finishes in the background
        results = []
        for name, future in futures.items():
            if future in done:
                results.append(future.result())              # `one` catches everything, so this cannot raise
            else:                                            # still sitting on its timeout: treat as down for now
                self._back_off(name, now)
                results.append((name, None))
        return ({n: q for n, q in results if q is not None}, [n for n, q in results if q is None])

    def wallets(self) -> dict[str, dict]:
        """{exchange: normalised wallet data} for the verifiable exchanges that answered."""
        def one(name: str) -> tuple[str, dict | None]:
            try:
                return name, normalize_wallets(self._ex[name].fetch_currencies())
            except Exception:
                return name, None
        names = [n for n in self._cfg["exchanges"] if self._ex.get(n) is not None]
        with self._pool() as pool:
            return {n: w for n, w in pool.map(one, names) if w is not None}

    def book(self, exchange: str, symbol: str, depth: int = 20) -> dict:
        """Order book as {"bids": [[p, a], ...], "asks": [...], "at": now}. Lets exchange errors propagate."""
        raw = self._ex[exchange].fetch_order_book(symbol, depth)
        return {"bids": [[lvl[0], lvl[1]] for lvl in raw["bids"]],
                "asks": [[lvl[0], lvl[1]] for lvl in raw["asks"]], "at": self._clock()}

    def taker(self, exchange: str, symbol: str) -> float:
        try:
            fee = self._ex[exchange].market(symbol).get("taker")
        except Exception:
            fee = None
        return fee if fee is not None else self._cfg["taker_default"]

    def symbols(self, exchange: str) -> set[str]:
        ex = self._ex[exchange]
        if not ex.markets:                       # not warmed up (e.g. the history command): load, never return empty
            ex.load_markets()
        return set(ex.markets or {})

    def ohlcv(self, exchange: str, symbol: str, since_ms: int, limit: int = 1000) -> list[list[float]]:
        return self._ex[exchange].fetch_ohlcv(symbol, "1m", since_ms, limit)
