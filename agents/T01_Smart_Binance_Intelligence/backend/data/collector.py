"""Universal market-data collector — works on ANY Binance pair via ccxt.

Falls back to a public Kraken client for market data when Binance is geo-blocked
(HTTP 451), so paper trading still works from restricted regions. The fallback is
public-data only: with real API keys or testnet configured we stay on Binance,
since only Binance can place the operator's real Binance orders.
"""
import time
from typing import Optional

import ccxt

from backend import config

# Single shared exchange client (public data needs no API key)
_exchange: Optional[ccxt.Exchange] = None


def _is_geo_blocked(exc: Exception) -> bool:
    """True for the HTTP-451 'service unavailable from a restricted location' error."""
    return "451" in str(exc) or isinstance(exc, ccxt.ExchangeNotAvailable)


def _build_binance() -> ccxt.binance:
    params = {
        "enableRateLimit": True,
        "timeout": 30000,   # 30s — avoids transient klines timeouts
        "options": {"defaultType": "spot", "adjustForTimeDifference": True},
    }
    if config.BINANCE_API_KEY and config.BINANCE_API_SECRET:
        params["apiKey"] = config.BINANCE_API_KEY
        params["secret"] = config.BINANCE_API_SECRET
    ex = ccxt.binance(params)
    if config.BINANCE_TESTNET and config.BINANCE_API_KEY:
        ex.set_sandbox_mode(True)
    return ex


def get_exchange() -> ccxt.Exchange:
    global _exchange
    if _exchange is not None:
        return _exchange

    ex = _build_binance()
    # With credentials (real/testnet) we must use Binance — never silently route a
    # keyed operator's orders to another venue. Only public/paper data may fall back.
    if config.BINANCE_API_KEY:
        _exchange = ex
        return _exchange

    try:
        ex.fetch_time()   # one cheap probe: is Binance reachable from here?
        _exchange = ex
    except Exception as exc:
        if _is_geo_blocked(exc):
            _exchange = ccxt.kraken({"enableRateLimit": True, "timeout": 30000})
        else:
            _exchange = ex   # transient error — keep Binance; _retry handles retries
    return _exchange


def _retry(fn, attempts: int = 3, delay: float = 0.6):
    """Retry a ccxt call on transient network/exchange errors."""
    last = None
    for i in range(attempts):
        try:
            return fn()
        except (ccxt.NetworkError, ccxt.ExchangeNotAvailable, ccxt.RequestTimeout) as exc:
            last = exc
            time.sleep(delay * (i + 1))
    raise last


def list_symbols(quote: str = "USDT", limit: int = 400) -> list[str]:
    """Return available spot trading pairs (any coin), filtered by quote currency."""
    ex = get_exchange()
    markets = ex.load_markets()
    symbols = [
        s for s, m in markets.items()
        if m.get("spot") and m.get("active") and s.endswith(f"/{quote}")
    ]
    symbols.sort()
    return symbols[:limit]


def min_order(symbol: str) -> float | None:
    """The smallest spot order (USDT) the exchange takes for this pair; None when it cannot be read."""
    try:
        ex = get_exchange()
        ex.load_markets()
        return float(ex.markets[symbol]["limits"]["cost"]["min"])
    except Exception:
        return None


def small_order_symbols(max_cost: float) -> list[str]:
    """Active Binance USDT spot coins that accept an order of ``max_cost`` USDT; [] on the Kraken fallback, whose
    limits are not Binance's. ponytail: ccxt keeps its market list until a restart, so a new coin shows up then."""
    ex = get_exchange()
    if ex.id != "binance":
        return []
    return sorted(s for s, m in ex.load_markets().items()
                  if m.get("spot") and m.get("active") and m.get("quote") == "USDT"
                  and 0 < (m["limits"]["cost"]["min"] or 0) <= max_cost)


def scan_symbols() -> list[str]:
    """What the spot bot scans: every small-order coin, and the busy ones with a larger smallest order. Pegged coins (a day's
    range under 0.5 %) and tokenized shares are left out of the second group. Without tickers only the first group is scanned."""
    small = small_order_symbols(config.SCAN_MIN_ORDER_USDT)
    larger = {s for s in small_order_symbols(config.SCAN_BIG_MIN_ORDER_USDT) if s.split("/")[0] not in config.SCAN_NOT_COINS} - set(small)
    try:
        tickers = _retry(lambda: get_exchange().fetch_tickers()) if larger else {}
    except Exception:
        return small

    def busy(t: dict) -> bool:
        last, high, low = t.get("last") or 0, t.get("high") or 0, t.get("low") or 0
        return last > 0 and (t.get("quoteVolume") or 0) >= config.SCAN_BIG_MIN_VOLUME and (high - low) / last >= 0.005
    return small + sorted(s for s in larger if busy(tickers.get(s) or {}))


def fetch_ohlcv(symbol: str, timeframe: str = "5m", limit: int = 200) -> list[list]:
    """Fetch OHLCV candles for any symbol. Returns [[ts, o, h, l, c, v], ...]."""
    ex = get_exchange()
    return _retry(lambda: ex.fetch_ohlcv(symbol, timeframe=timeframe, limit=limit))


def fetch_ticker(symbol: str) -> dict:
    """Latest price + 24h stats for any symbol."""
    ex = get_exchange()
    t = _retry(lambda: ex.fetch_ticker(symbol))
    return {
        "symbol": symbol,
        "last": t.get("last"),
        "bid": t.get("bid"),
        "ask": t.get("ask"),
        "high": t.get("high"),
        "low": t.get("low"),
        "volume": t.get("baseVolume"),
        "change_pct": t.get("percentage"),
        "timestamp": t.get("timestamp"),
    }


def fetch_order_book(symbol: str, limit: int = 20) -> dict:
    ex = get_exchange()
    ob = _retry(lambda: ex.fetch_order_book(symbol, limit=limit))
    return {"bids": ob["bids"][:limit], "asks": ob["asks"][:limit]}
