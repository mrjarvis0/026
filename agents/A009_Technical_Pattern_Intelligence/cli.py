"""Read-only public data only.

python -m agents.A009_Technical_Pattern_Intelligence.cli flow                       writes data/home/flow.json and toptraders.json
python -m agents.A009_Technical_Pattern_Intelligence.cli structure BTCUSDT 1h       prints the last 300 finished candles with
                                                                                     gaps, swings, trend, breakouts and fib (JSON)
"""
from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TFS = ("15m", "1h", "4h", "1d")
CANDLES = 300


def latest(symbol: str, tf: str, get=None, now_ms: int | None = None) -> dict:
    """The last 300 FINISHED candles and what structure.py marks on them; the forming candle is never used."""
    from .flow.collector import SPOT_HOSTS
    from .flow.http import get_json
    from .structure import analyse

    if not re.fullmatch(r"[A-Z0-9]{5,20}", symbol) or tf not in TFS:
        raise ValueError(f"bad coin or timeframe: {symbol} {tf}")
    get, now_ms = get or get_json, int(time.time() * 1000) if now_ms is None else now_ms
    error = None
    for host in SPOT_HOSTS:
        try:
            rows = get(f"{host}/api/v3/klines?symbol={symbol}&interval={tf}&limit={CANDLES + 1}")
            break
        except OSError as exc:
            error = exc
    else:
        raise error
    candles = [[r[0], *(float(x) for x in r[1:6])] for r in rows if r[6] < now_ms][-CANDLES:]
    if len(candles) < 20:
        raise ValueError(f"only {len(candles)} finished candles for {symbol} {tf}")
    return {"symbol": symbol, "tf": tf, "candles": candles, **analyse(candles)}


def main(argv: list[str]) -> int:
    try:
        if argv[1:2] == ["flow"]:
            from .flow.collector import collect
            print("[A009] flow:", json.dumps(collect(ROOT)))
        elif argv[1:2] == ["structure"] and len(argv) == 4:
            print(json.dumps(latest(argv[2], argv[3])))
        else:
            print(__doc__)
            return 2
    except (OSError, ValueError) as exc:  # the one fetch everything depends on failed; files written earlier stay as they were
        print(f"[A009] {argv[1]} failed: {exc}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
