"""Read-only public data only.

python -m agents.A009_Technical_Pattern_Intelligence.cli flow                       writes data/home/flow.json and toptraders.json
python -m agents.A009_Technical_Pattern_Intelligence.cli structure BTCUSDT 1h       prints the last 300 finished candles with
                                                                                     gaps, swings, trend, breakouts and fib (JSON)
python -m agents.A009_Technical_Pattern_Intelligence.cli structure BTCUSDT 1h perp  the same for the USDT perpetual
python -m agents.A009_Technical_Pattern_Intelligence.cli rules BTCUSDT 1h [perp]    what every coded rule of docs/rules says now, with
                                                                                     the verdict of its exam (JSON)
"""
from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[2]
TFS = ("15m", "1h", "4h", "1d")
CANDLES = 300
DAYS = 60  # daily candles for yesterday's and last week's levels: 300 candles of 4h are 50 days


def _get(get):
    from .flow.http import get_json
    return get or get_json


def _klines(symbol: str, tf: str, market: str, limit: int, get) -> tuple[str, list]:
    """(the API that answered, Binance's rows). Only a plain coin name and a known timeframe ever reach the address."""
    from .flow.collector import SPOT_HOSTS

    if not re.fullmatch(r"[^\W_a-z]{5,20}", symbol) or tf not in TFS:
        raise ValueError(f"bad coin or timeframe: {symbol} {tf}")
    bases = {"spot": [f"{h}/api/v3" for h in SPOT_HOSTS], "perp": ["https://fapi.binance.com/fapi/v1"]}.get(market)
    if bases is None:
        raise ValueError(f"bad market: {market}")
    error = None
    for base in bases:
        try:
            return base, get(f"{base}/klines?symbol={quote(symbol)}&interval={tf}&limit={limit}")
        except OSError as exc:
            error = exc
    raise error


def rules(symbol: str, tf: str, market: str = "spot", get=None, now_ms: int | None = None) -> dict:
    """Every rule of docs/rules that has code, asked about this coin's last 999 finished candles. Reads public prices only."""
    import numpy as np

    from .rulebook import engine

    get, now_ms = _get(get), int(time.time() * 1000) if now_ms is None else now_ms
    base, rows = _klines(symbol, tf, market, 1000, get)
    candles = [[r[0], *(float(x) for x in r[1:6]), float(r[9])] for r in rows if r[6] < now_ms]
    ts, missing, btc, funding = np.array([r[0] for r in candles]), [], None, None
    if symbol != "BTCUSDT":
        try:
            other = {r[0]: float(r[4]) for r in get(f"{base}/klines?symbol=BTCUSDT&interval={tf}&limit=1000")}
            btc = np.array([other.get(int(t), np.nan) for t in ts])
        except OSError:
            missing.append("BTC prices")
    if market == "perp":
        try:
            paid = get(f"{base}/fundingRate?symbol={quote(symbol)}&limit=1000")
            at = np.searchsorted([p["fundingTime"] for p in paid], ts + (ts[1] - ts[0]), "right") - 1
            funding = np.where(at >= 0, np.array([float(p["fundingRate"]) for p in paid] or [np.nan])[np.maximum(at, 0)], np.nan)
        except (OSError, IndexError):
            missing.append("funding")
    return {"symbol": symbol, "market": market, "tf": tf, "as_of": int(candles[-1][0] + (ts[1] - ts[0])), "missing": missing, **engine.reading(candles, tf, btc=btc, funding=funding)}


def latest(symbol: str, tf: str, get=None, now_ms: int | None = None, market: str = "spot") -> dict:
    """The last 300 FINISHED candles and what structure.py marks on them; the forming candle is never used."""
    from .liquidity import chart_levels
    from .structure import analyse

    get, now_ms = _get(get), int(time.time() * 1000) if now_ms is None else now_ms
    base, rows = _klines(symbol, tf, market, CANDLES + 1, get)
    finished = lambda rows: [[r[0], *(float(x) for x in r[1:6])] for r in rows if r[6] < now_ms]  # noqa: E731
    candles = finished(rows)[-CANDLES:]
    if len(candles) < 20:
        raise ValueError(f"only {len(candles)} finished candles for {symbol} {tf}")
    days, note = candles, None
    if tf != "1d":  # last week is longer ago than 300 candles of 15m or 1h reach
        try:
            days = finished(get(f"{base}/klines?symbol={quote(symbol)}&interval=1d&limit={DAYS + 1}"))
        except OSError as exc:  # the other marks do not need it
            days, note = None, f"Yesterday's and last week's levels are missing or incomplete: {exc}"
    return {"symbol": symbol, "market": market, "tf": tf, "candles": candles, **analyse(candles), "liquidity": chart_levels(candles, days), "liquidity_note": note}


def main(argv: list[str]) -> int:
    try:
        if argv[1:2] == ["flow"]:
            from .flow.collector import collect
            print("[A009] flow:", json.dumps(collect(ROOT)))
        elif argv[1:2] == ["structure"] and len(argv) in (4, 5):
            print(json.dumps(latest(argv[2], argv[3], market=argv[4] if argv[4:] else "spot")))
        elif argv[1:2] == ["rules"] and len(argv) in (4, 5):
            print(json.dumps(rules(argv[2], argv[3], market=argv[4] if argv[4:] else "spot"), ensure_ascii=True))
        else:
            print(__doc__)
            return 2
    except (OSError, ValueError) as exc:  # the one fetch everything depends on failed; files written earlier stay as they were
        print(f"[A009] {argv[1]} failed: {exc}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
