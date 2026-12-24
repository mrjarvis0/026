"""Where T01 gets its market view: A005's live snapshot first, its own REST collector second.

The snapshot reader below deliberately duplicates the small reader in A005
`core/snapshot.py`: T01 is a standalone service and must not import A005.
Staleness is judged here, at the consumer, against `MARKET_STALE_S`.
"""
import json
import logging
import math
import os
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Iterable, Optional

from backend import config
from backend.data import collector

log = logging.getLogger(__name__)
_CONTEXT_KEYS = ("spread_bps", "imbalance_10", "vol_1m", "ret_10s")
_FUTURE_SKEW_S = 5.0
_warned_watchlist = False


@dataclass(frozen=True)
class MarketView:
    price: float
    bid: Optional[float]
    ask: Optional[float]
    bids: list          # [[price, qty], ...] top 12
    asks: list
    source: str         # "a005" | "rest-fallback"
    context: dict = field(default_factory=dict)   # A005 microstructure; {} on fallback

    @property
    def buy(self) -> float:
        """What a market buy pays: the ask (the last price when there is no book)."""
        return _num(self.ask) or self.price

    @property
    def sell(self) -> float:
        """What a market sale gets: the bid (the last price when there is no book)."""
        return _num(self.bid) or self.price

    @property
    def spread(self) -> float:
        return max(0.0, self.buy / self.sell - 1)


def _num(x) -> Optional[float]:
    return float(x) if isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) else None


def snapshot_view(symbol: str, now: Optional[float] = None, path: Optional[Path] = None) -> Optional[MarketView]:
    """A005's view of `symbol`, or None when it cannot be trusted (missing/corrupt/locked file,
    stale or future-dated file, symbol absent or silent, no price/bid/ask)."""
    now = time.time() if now is None else now
    try:
        data = json.loads(Path(path or config.MARKET_SNAPSHOT_PATH).read_text(encoding="utf-8"))
        if not isinstance(data, dict) or data.get("schema") != 1:
            return None
        age = now - datetime.fromisoformat(data["as_of"]).timestamp()
        row = data["symbols"][symbol]
        price, bid, ask = _num(row["price"]), _num(row["bid"]), _num(row["ask"])
        stale_ms = _num(row["stale_ms"])
        bids = [[float(p), float(q)] for p, q in row["book"]["bids"]]
        asks = [[float(p), float(q)] for p, q in row["book"]["asks"]]
        context = {k: row.get(k) for k in _CONTEXT_KEYS}
    except (OSError, ValueError, TypeError, KeyError, AttributeError, OverflowError):
        return None
    if age > config.MARKET_STALE_S or age < -_FUTURE_SKEW_S:
        return None
    if stale_ms is None or stale_ms > config.MARKET_STALE_S * 1000:
        return None
    if max(age, 0.0) + stale_ms / 1000 > config.MARKET_STALE_S:     # file age and symbol silence add up
        return None
    if price is None or price <= 0 or bid is None or ask is None:
        return None
    return MarketView(price, bid, ask, bids, asks, "a005", context)


def get_market(symbol: str, *, now: Optional[float] = None, path: Optional[Path] = None,
               rest=collector) -> MarketView:
    """The snapshot view, else a REST ticker + order book labelled "rest-fallback".
    A REST ticker failure (or a ticker without a usable last price) propagates to the cycle's
    existing error handling; a failing order book does not (empty book, still "rest-fallback")."""
    view = snapshot_view(symbol, now=now, path=path)
    if view is not None:
        return view
    ticker = rest.fetch_ticker(symbol)
    last = _num(ticker.get("last"))
    if last is None or last <= 0:
        raise ValueError("REST ticker has no last price")
    try:
        book = rest.fetch_order_book(symbol, 12)
    except Exception as exc:   # the book is optional context; an empty one is what T01 always used on failure
        log.warning("REST order book failed for %s (%s); using an empty book", symbol, exc)
        book = {"bids": [], "asks": []}
    return MarketView(last, ticker.get("bid"), ticker.get("ask"),
                      book["bids"], book["asks"], "rest-fallback", {})


def write_watchlist(symbols: Iterable[str], path: Optional[Path] = None) -> None:
    """Atomically publish the symbols A005 must cover. Never raises into the trading loop."""
    global _warned_watchlist
    path = Path(path or config.MARKET_WATCHLIST_PATH)
    tmp = path.with_name(f"{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp.write_text(json.dumps({"symbols": sorted(set(symbols))}), encoding="utf-8")
        os.replace(tmp, path)
    except OSError as exc:
        if not _warned_watchlist:
            _warned_watchlist = True
            log.warning("watchlist write failed (%s); A005 keeps its last list", exc)
    finally:
        tmp.unlink(missing_ok=True)
