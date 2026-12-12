"""Download 1-minute candles for the coins that gap most.

Candles carry no bid/ask, depth or wallet history, so this data can shortlist coins and replay stop levels
but can never prove a profit; nothing here is counted as one.
"""
from __future__ import annotations

import gzip
from collections import Counter
from pathlib import Path
from typing import Any

from agents.A013_Arbitrage_Detection_Intelligence.core import config
from agents.A013_Arbitrage_Detection_Intelligence.core.store import Store

_MIN_MS = 60_000
_DAY_MS = 86_400_000
_RETRY_BACK_MS = 9_000 * _MIN_MS          # gate serves at most 10,000 one-minute points back
_HEADER = "ts,open,high,low,close,volume"


def download(market: Any, exchange: str, symbol: str, days: int, dest_dir: Path, now_ms: int) -> int:
    """Page 1-minute candles forward from ``days`` ago and write ``{exchange}_{COIN}_USDT_1m.csv.gz``.
    Returns the rows written; 0 (and no file) if nothing could be fetched. Never raises."""
    rows: list[list[float]] = []
    cursor, last_ts, first_page = now_ms - days * _DAY_MS, -1, True
    while True:
        try:
            page = market.ohlcv(exchange, symbol, cursor, 1000)
        except Exception:
            if not first_page:
                break                                      # keep what was fetched
            try:                                           # the first page may be too far back for this exchange
                cursor = now_ms - _RETRY_BACK_MS
                page = market.ohlcv(exchange, symbol, cursor, 1000)
            except Exception:
                return 0
        first_page = False
        fresh = [row for row in page if row[0] > last_ts]
        if not fresh:
            break
        rows += fresh
        last_ts = fresh[-1][0]
        cursor = last_ts + _MIN_MS
        if last_ts >= now_ms - _MIN_MS:
            break
    if not rows:
        return 0
    dest_dir = Path(dest_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)
    name = f"{exchange}_{symbol.split('/')[0]}_USDT_1m.csv.gz"
    with gzip.open(dest_dir / name, "wt", encoding="utf-8", newline="\n") as fh:
        fh.write(_HEADER + "\n")
        fh.writelines(",".join(str(v) for v in row[:6]) + "\n" for row in rows)
    return len(rows)


def _volume_coins(market: Any, cfg: dict, n: int) -> list[str]:
    """Fallback when no gap has been seen yet: the highest-volume coins quoted on 2+ verifiable exchanges."""
    quotes, _ = market.prices()
    seen: Counter = Counter()
    volume: Counter = Counter()
    for exchange in cfg["exchanges"]:
        for symbol, quote in quotes.get(exchange, {}).items():
            seen[symbol] += 1
            volume[symbol] += quote.quote_volume
    ranked = sorted((s for s in volume if seen[s] >= 2), key=lambda s: (-volume[s], s))[:n]
    return [s[: -len("/USDT")] for s in ranked]


def run_history(market: Any, store: Store, cfg: dict, now_ms: int, coins: int | None = None,
                days: int | None = None) -> dict[str, int]:
    """Download candles for the coins with the most gap candidates from every verifiable exchange that lists
    them. Returns {file name: rows}."""
    n, days = coins or cfg["history_coins"], days or cfg["history_days"]
    chosen = store.top_coins(n) or _volume_coins(market, cfg, n)
    out: dict[str, int] = {}
    for coin in chosen:
        symbol = f"{coin}/USDT"
        for exchange in cfg["exchanges"]:
            try:
                listed = symbol in market.symbols(exchange)
            except Exception:
                listed = False
            if listed:
                out[f"{exchange}_{coin}_USDT_1m.csv.gz"] = download(market, exchange, symbol, days,
                                                                    config.HISTORY_DIR, now_ms)
    return out
