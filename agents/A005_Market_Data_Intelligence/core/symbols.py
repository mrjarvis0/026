"""Which symbols the feed subscribes to: Top-N USDT pairs by 24 h quote volume + the operator watchlist."""
from __future__ import annotations

import json
import urllib.request
from pathlib import Path
from typing import Callable

TICKER_URL = "https://api.binance.com/api/v3/ticker/24hr"
WATCHLIST_PATH = Path(__file__).resolve().parents[3] / "data" / "market" / "watchlist.json"
WS_BASE = "wss://stream.binance.com:9443/stream?streams="

_LEVERAGED_SUFFIXES = ("UP", "DOWN", "BULL", "BEAR")
_STABLE_OR_FIAT = {"USDC", "FDUSD", "TUSD", "USDP", "DAI", "EUR"}


def _fetch_tickers() -> list[dict]:
    with urllib.request.urlopen(TICKER_URL, timeout=15) as r:  # stdlib only; no ccxt
        return json.loads(r.read().decode("utf-8"))


def top_by_volume(n: int = 20, quote: str = "USDT", fetch: Callable[[], list[dict]] | None = None) -> list[str]:
    """`"BTC/USDT"`-style symbols, highest 24 h quote volume first. Leveraged tokens and
    stable/fiat bases are excluded."""
    rows = (fetch or _fetch_tickers)()
    ranked = []
    for row in rows:
        sym = row.get("symbol", "")
        if not sym.endswith(quote):
            continue
        base = sym[: -len(quote)]
        if not base or base.endswith(_LEVERAGED_SUFFIXES) or base in _STABLE_OR_FIAT:
            continue
        try:
            ranked.append((float(row["quoteVolume"]), f"{base}/{quote}"))
        except (KeyError, TypeError, ValueError):
            continue
    ranked.sort(key=lambda x: x[0], reverse=True)
    return [s for _, s in ranked[:n]]


def read_watchlist(path: Path = WATCHLIST_PATH) -> list[str]:
    """Operator-pinned symbols (`{"symbols": [...]}`); `[]` if the file is missing or corrupt."""
    try:
        syms = json.loads(Path(path).read_text(encoding="utf-8"))["symbols"]
        return [s for s in syms if isinstance(s, str)]
    except (OSError, ValueError, KeyError, TypeError):
        return []


def merged(top: list[str], watch: list[str]) -> list[str]:
    return list(dict.fromkeys([*top, *watch]))


def stream_url(symbols: list[str]) -> str:
    parts = []
    for s in symbols:
        pair = s.replace("/", "").lower()
        parts += [f"{pair}@kline_1s", f"{pair}@depth20@1000ms"]
    return WS_BASE + "/".join(parts)
