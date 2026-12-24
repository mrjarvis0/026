"""Public Binance candles for the rule exam: 1h spot candles with volume and taker buying, and funding rates, about 200
coins, 2 years. No key, nothing private sent. Resumable: a coin already on disk is skipped.

    python research/rules/fetch.py <coins.json of the green-run study>        writes data/research/rules/*.npz
"""
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "green_run")]
import runup  # noqa: E402  (its polite `get`: retries, back-off, weight limit)

DATA = HERE.parents[1] / "data" / "research" / "rules"
HOUR, SPAN = 3_600_000, 730 * 86_400_000
FAPI = "https://fapi.binance.com/fapi/v1/"


def candles(symbol, since, now):
    rows = []
    while True:
        batch = runup.get("klines", symbol=symbol, interval="1h", startTime=since, limit=1000)
        rows += batch
        if len(batch) < 1000:
            break
        since = batch[-1][0] + 1
    return np.array([[*r[:6], r[9]] for r in rows if r[6] < now], float).reshape(-1, 7)  # open ms, o, h, l, c, volume, taker buy volume


def funding(perp, since):
    rows = []
    while True:
        batch = runup.get("fundingRate", symbol=perp, startTime=since, limit=1000)
        rows += batch
        time.sleep(0.7)  # this list allows 500 requests in 5 minutes
        if len(batch) < 1000:
            break
        since = batch[-1]["fundingTime"] + 1
    return np.array([[r["fundingTime"], r["fundingRate"]] for r in rows], float).reshape(-1, 2)


def save(path, **arrays):
    with open(path.with_suffix(".tmp"), "wb") as fh:
        np.savez_compressed(fh, **arrays)
    path.with_suffix(".tmp").replace(path)


def main(listing):
    DATA.mkdir(parents=True, exist_ok=True)
    coins, now = json.loads(Path(listing).read_text(encoding="utf-8"))["coins"], int(time.time() * 1000)
    (DATA / "coins.json").write_text(json.dumps({"coins": coins, "taken_ms": now}), encoding="utf-8")

    def one(symbol):
        path = DATA / f"{symbol}.npz"
        if not path.exists():
            save(path, x=candles(symbol, now // HOUR * HOUR - SPAN, now))
    with ThreadPoolExecutor(8) as pool:
        for i, _ in enumerate(pool.map(one, coins), 1):
            if i % 50 == 0 or i == len(coins):
                print("candles", i, "of", len(coins), flush=True)

    runup.API = FAPI
    perps = {s["symbol"] for s in runup.get("exchangeInfo")["symbols"] if s["contractType"] == "PERPETUAL" and s["status"] == "TRADING"}
    found = 0
    for symbol in coins:
        perp = symbol if symbol in perps else "1000" + symbol if "1000" + symbol in perps else None
        path = DATA / f"{symbol}-funding.npz"
        if perp and not path.exists():
            save(path, x=funding(perp, now - SPAN))
        found += perp is not None
    print("funding", found, "coins", flush=True)


if __name__ == "__main__":
    main(sys.argv[1])
