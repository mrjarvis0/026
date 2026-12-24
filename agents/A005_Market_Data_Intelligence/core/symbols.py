"""Which symbols and streams the feed subscribes to.

Two tiers: the Top-N USDT pairs by 24 h quote volume get a light 24 h ticker stream; the symbols the
operator selected (+ the ones T01 trades, + BTC as the benchmark) get full 1 s klines and order book."""
from __future__ import annotations

import json
import re
import urllib.request
from urllib.parse import quote
from pathlib import Path
from typing import Callable

TICKER_URL = "https://data-api.binance.vision/api/v3/ticker/24hr"
# written by T01 (its symbol + open positions); A005 only reads it
WATCHLIST_PATH = Path(__file__).resolve().parents[3] / "data" / "market" / "watchlist.json"
# written by the dashboard's /market page (what the operator is looking at); same JSON shape
SELECTED_NAME = "selected.json"
BENCHMARK = "BTC/USDT"
# Tried in order, rotating when one delivers nothing. 2026-11-29 from this network: :9443 handshake
# failed, data-stream.binance.vision took 5 s, stream.binance.com:443 took 13 s.
SPOT_ENDPOINTS = ("wss://data-stream.binance.vision/stream?streams=",
                  "wss://stream.binance.com:443/stream?streams=")

_SYMBOL_RE = re.compile(r"^[^\W_a-z]{2,15}/[A-Z0-9]{2,10}$")  # letters of any script: Binance lists 币安人生/USDT, and T01 trades it
_PEGGED_BASES = {"USDC", "FDUSD", "TUSD", "USDP", "DAI", "EUR", "AEUR", "USD1", "RLUSD", "USDE", "PYUSD", "USDS"}
_PEG_BAND = 0.005  # a 24 h high-low band under 0.5 % of price is a peg, not a market


def _fetch_tickers() -> list[dict]:
    with urllib.request.urlopen(TICKER_URL, timeout=30) as r:  # stdlib only; no ccxt
        return json.loads(r.read().decode("utf-8"))


def _is_pegged(row: dict) -> bool:
    """True when the 24 h band is tiny. Raises KeyError/TypeError/ValueError/ZeroDivisionError on
    missing, non-numeric or zero fields; the caller skips such rows rather than guessing."""
    return (float(row["highPrice"]) - float(row["lowPrice"])) / float(row["lastPrice"]) < _PEG_BAND


def top_by_volume(n: int = 50, quote: str = "USDT", fetch: Callable[[], list[dict]] | None = None) -> list[str]:
    """`"BTC/USDT"`-style symbols, highest 24 h quote volume first. Pegged assets (listed bases
    or a tiny 24 h band) are excluded; rows with unusable numbers are skipped."""
    rows = (fetch or _fetch_tickers)()
    ranked = []
    for row in rows:
        sym = row.get("symbol", "")
        if not sym.endswith(quote):
            continue
        base = sym[: -len(quote)]
        if not base or base in _PEGGED_BASES:
            continue
        try:
            vol = float(row["quoteVolume"])
            if vol <= 0 or _is_pegged(row):
                continue
            ranked.append((vol, f"{base}/{quote}"))
        except (KeyError, TypeError, ValueError, ZeroDivisionError):
            continue
    ranked.sort(key=lambda x: x[0], reverse=True)
    return [s for _, s in ranked[:n]]


def read_watchlist(path: Path = WATCHLIST_PATH) -> list[str]:
    """Operator-pinned symbols (`{"symbols": [...]}`, uppercase `BASE/QUOTE`); malformed entries are
    dropped, and `[]` is returned if the file is missing, corrupt or the wrong shape."""
    try:
        syms = json.loads(Path(path).read_text(encoding="utf-8"))["symbols"]
    except (OSError, ValueError, KeyError, TypeError):
        return []
    if not isinstance(syms, list):
        return []
    return [s for s in syms if isinstance(s, str) and _SYMBOL_RE.fullmatch(s)]


def merged(top: list[str], watch: list[str]) -> list[str]:
    return list(dict.fromkeys([*top, *watch]))


def pick_full(selected: list[str], watch: list[str], full_max: int) -> list[str]:
    """BTC (relative strength needs it) + at most `full_max` others, the operator's picks first."""
    others = [s for s in merged(selected, watch) if s != BENCHMARK]
    return [BENCHMARK, *others[:full_max]]


def pair(symbol: str) -> str:
    return symbol.replace("/", "").lower()


def spot_streams(full: list[str], light: list[str]) -> list[str]:
    out = [f"{pair(s)}@{kind}" for s in full for kind in ("kline_1s", "depth20@1000ms", "aggTrade")]
    return out + [f"{pair(s)}@miniTicker" for s in light]


def stream_url(streams: list[str], base: str = SPOT_ENDPOINTS[0]) -> str:
    return base + "/".join(quote(s, safe="@") for s in streams)
