"""Open interest and long/short ratio from Binance's public archive (one small zip per coin and day), thinned to one row
per 2 hours. No key, nothing private sent. Resumable: a coin already on disk is skipped.

    python research/positioning/fetch.py [second]            writes data/research/positioning[_second]/<COIN>.npz
"""
import http.client
import io
import sys
import threading
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np

HOST = "data.binance.vision"
COINS = ("BTC", "ETH", "DOGE", "SUI", "UNI", "AAVE", "NEAR", "HBAR", "TRX", "BCH", "XLM", "APT")
SECOND = ("SOL", "XRP", "BNB", "ADA", "LINK", "AVAX", "LTC", "DOT", "FIL", "ETC", "ARB", "OP")  # the one confirmation run
FIRST, LAST = date(2024, 11, 22), date(2026, 12, 23)  # 31 days before the first judged day
DATA = Path(__file__).resolve().parents[2] / "data" / "research" / "positioning"
local = threading.local()


def get(path: str) -> bytes | None:
    """One file over a kept-open connection; None when the archive does not have it."""
    for attempt in range(5):
        try:
            if getattr(local, "c", None) is None:
                local.c = http.client.HTTPSConnection(HOST, timeout=30)
            local.c.request("GET", path)
            r = local.c.getresponse()
            body = r.read()
            if r.status == 200:
                return body
            if r.status == 404:
                return None
            raise OSError(f"http {r.status}")
        except (OSError, http.client.HTTPException):
            local.c = None
            time.sleep(1 + 2 * attempt)
    raise OSError(f"no answer for {path}")


def rows(raw: bytes) -> list[tuple[int, float, float]]:
    """(stamp ms, open interest in contracts, long/short ratio of all accounts) of every even hour."""
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        lines = z.read(z.namelist()[0]).decode().splitlines()
    head = lines[0].split(",")
    t, oi, ls = (head.index(n) for n in ("create_time", "sum_open_interest", "count_long_short_ratio"))
    out = []
    for line in lines[1:]:
        c = [x.strip('"') for x in line.split(",")]
        at = datetime.fromisoformat(c[t]).replace(tzinfo=timezone.utc)
        if at.hour % 2 == 0 and at.minute == 0:
            out.append((int(at.timestamp()) * 1000, float(c[oi] or "nan"), float(c[ls] or "nan")))
    return out


def main() -> None:
    second = sys.argv[1:] == ["second"]
    folder = DATA.with_name(DATA.name + "_second") if second else DATA
    folder.mkdir(parents=True, exist_ok=True)
    days = [FIRST + timedelta(i) for i in range((LAST - FIRST).days + 1)]
    with ThreadPoolExecutor(12) as pool:
        for coin in SECOND if second else COINS:
            path = folder / f"{coin}.npz"
            if path.exists():
                continue
            began, s = time.time(), f"{coin}USDT"
            got = list(pool.map(lambda d: get(f"/data/futures/um/daily/metrics/{s}/{s}-metrics-{d}.zip"), days))
            x = np.array(sorted({r for raw in got if raw for r in rows(raw)}), float)
            with open(path.with_suffix(".tmp"), "wb") as fh:
                np.savez_compressed(fh, x=x)
            path.with_suffix(".tmp").replace(path)
            print(coin, len(x), "rows,", sum(g is None for g in got), "days missing,", round(time.time() - began), "s", flush=True)


if __name__ == "__main__":
    sys.exit(main())
