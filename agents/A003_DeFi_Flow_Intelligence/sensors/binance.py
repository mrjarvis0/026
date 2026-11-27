"""Binance public klines (layer: sensors). Keyless, read-only, probed 2026-11-11. Used for intraday depeg HISTORY in
evaluation only; live Binance prices belong to A005 (fleet boundary)."""
from __future__ import annotations

import re

from agents.A003_DeFi_Flow_Intelligence.sensors.http import Fetcher, UnsafeRequest, get_json

_SYMBOL = re.compile(r"^[A-Z0-9]{5,12}$")
_INTERVALS = {"1m", "5m", "15m", "1h"}


def klines(symbol: str, interval: str, start_ms: int, limit: int = 1000, fetcher: Fetcher | None = None):
    if not _SYMBOL.match(symbol) or interval not in _INTERVALS or not 0 < int(limit) <= 1000 or int(start_ms) < 0:
        raise UnsafeRequest("bad klines argument")
    return get_json(f"https://api.binance.com/api/v3/klines?symbol={symbol}&interval={interval}&startTime={int(start_ms)}&limit={int(limit)}",
                    "D109", "binance", fetcher)
