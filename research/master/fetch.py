"""Five years (2021-12-01 .. 2026-11-30) for the top coins, checksum-verified, in two chunks.

    python fetch.py klines     chunk 1: spot candles, all timeframes
    python fetch.py futures    chunk 2: open interest / positioning (daily) and funding (monthly)

BTC already lives in ../btc/data/raw and is not fetched again.
"""
from __future__ import annotations

import json
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "eth"))
import download as base  # noqa: E402

base.RAW = Path(__file__).resolve().parent / "data" / "raw"
# top 5 by market cap on 2026-12-01 (CoinGecko), without stablecoins and tokenised loans
COINS = ("BTC", "ETH", "BNB", "XRP", "SOL")
FETCH = ("ETH", "BNB", "XRP", "SOL")
MONTHS = [f"{y}-{m:02d}" for y in range(2021, 2027) for m in range(1, 13) if (2021, 12) <= (y, m) <= (2026, 10)]
NOV = [str(date(2026, 11, 1) + timedelta(d)) for d in range(30)]
DAYS = [str(date(2021, 12, 1) + timedelta(d)) for d in range((date(2026, 11, 30) - date(2021, 12, 1)).days + 1)]


def klines() -> list[str]:
    out = []
    for coin in FETCH:
        s = f"{coin}USDT"
        for tf in ("1d", "4h", "1h", "15m", "5m", "1m"):
            out += [f"spot/monthly/klines/{s}/{tf}/{s}-{tf}-{m}.zip" for m in MONTHS]
            out += [f"spot/daily/klines/{s}/{tf}/{s}-{tf}-{d}.zip" for d in NOV]
    return out


def futures() -> list[str]:
    out = []
    for coin in FETCH:
        s = f"{coin}USDT"
        out += [f"futures/um/monthly/fundingRate/{s}/{s}-fundingRate-{m}.zip" for m in MONTHS]
        out += [f"futures/um/daily/metrics/{s}/{s}-metrics-{d}.zip" for d in DAYS]
    return out


def run(files: list[str], name: str) -> None:
    print(f"{len(files)} files wanted", flush=True)
    bad, done = [], 0
    with ThreadPoolExecutor(max_workers=8) as pool:
        for rel, status in pool.map(base.fetch, files):
            done += 1
            if status != "ok":
                bad.append(f"{rel}: {status}")
            if done % 200 == 0:
                print(f"{done}/{len(files)} ({len(bad)} not ok)", flush=True)
    base.RAW.mkdir(parents=True, exist_ok=True)
    (base.RAW / f"missing_{name}.txt").write_text("\n".join(bad), encoding="utf-8")
    if name == "futures":
        for coin in FETCH:
            rows = json.loads(base._get(f"https://fapi.binance.com/fapi/v1/fundingRate?symbol={coin}USDT&startTime=1793491200000&limit=1000"))
            (base.RAW / f"funding_{coin}_2026-11.json").write_text(json.dumps(rows), encoding="utf-8")
    total = sum(p.stat().st_size for p in base.RAW.rglob("*.zip"))
    print(f"done: {len(files) - len(bad)} ok, {len(bad)} not ok, {total / 1e6:.1f} MB in the folder", flush=True)
    for line in bad[:10]:
        print("  ", line)


if __name__ == "__main__":
    part = sys.argv[1]
    run({"klines": klines, "futures": futures}[part](), part)
