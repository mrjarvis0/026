"""The price at a moment: the open of the 5-minute candle covering it, from the exchange itself.

``None`` means the exchange answered and has no candle there (delisted, halted, never traded). Network
trouble raises, so the caller can try again.
"""
from __future__ import annotations

from datetime import datetime
from functools import lru_cache

from .http import get_json

_CANDLE_MS = 5 * 60 * 1000
_TOLERANCE_MS = 3 * _CANDLE_MS


@lru_cache(maxsize=None)
def _exchange(name: str):
    import ccxt  # lazy: only for a live read
    return getattr(ccxt, name)({"enableRateLimit": True, "timeout": 30000})


def _binance_rows(symbol: str, since: int) -> list:
    """Binance serves candles for pairs it has stopped trading; CCXT refuses their symbols."""
    import urllib.error
    pair = symbol.replace("/", "")
    try:
        return get_json(f"https://api.binance.com/api/v3/klines?symbol={pair}&interval=5m&startTime={since}&limit=1")
    except urllib.error.HTTPError as exc:
        if exc.code == 400:     # unknown symbol
            return []
        raise


@lru_cache(maxsize=4096)
def price_at(exchange: str, symbol: str, when: datetime) -> float | None:
    since = int(when.timestamp() * 1000) // _CANDLE_MS * _CANDLE_MS
    if exchange == "binance":
        rows = _binance_rows(symbol, since)
    else:
        import ccxt
        try:
            rows = _exchange(exchange).fetch_ohlcv(symbol, "5m", since=since, limit=1)
        except (ccxt.BadSymbol, ccxt.NotSupported):     # no such market, or no candle history here at all
            return None
    if not rows or int(rows[0][0]) - since > _TOLERANCE_MS:
        return None
    return float(rows[0][1]) or None


def volume_before(exchange: str, symbol: str, when: datetime) -> float | None:
    """Quote-currency volume of the 24 whole hours that ended at or before ``when`` (Binance only; None
    elsewhere or if the pair did not trade for all of them). The hour the event falls in is never included:
    it holds the reaction itself."""
    if exchange != "binance":
        return None
    import urllib.error
    hour_ms = 3600 * 1000
    end = int(when.timestamp() * 1000) // hour_ms * hour_ms
    try:
        rows = get_json(f"https://api.binance.com/api/v3/klines?symbol={symbol.replace('/', '')}&interval=1h"
                        f"&startTime={end - 24 * hour_ms}&limit=24")
    except urllib.error.HTTPError as exc:
        if exc.code == 400:
            return None
        raise
    rows = [r for r in rows if int(r[0]) + hour_ms <= end]
    return round(sum(float(r[7]) for r in rows), 2) if len(rows) == 24 else None
