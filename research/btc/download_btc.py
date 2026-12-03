"""BTC public data 2020-01-01 .. 2026-11-30, checksum-verified (reuses the ETH downloader).

    python download_btc.py
"""
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "eth"))
import download  # noqa: E402

download.RAW = Path(__file__).resolve().parent / "data" / "raw"

MONTHS = [f"{y}-{m:02d}" for y in range(2020, 2027) for m in range(1, 13) if (y, m) <= (2026, 10)]
NOV = [str(date(2026, 11, 1) + timedelta(d)) for d in range(30)]
FIRST_METRIC = date(2020, 9, 1)
METRIC_DAYS = [str(FIRST_METRIC + timedelta(d)) for d in range((date(2026, 11, 30) - FIRST_METRIC).days + 1)]


def wanted() -> list[str]:
    out = []
    for tf in ("1d", "4h", "1h", "15m", "5m", "1m"):
        out += [f"spot/monthly/klines/BTCUSDT/{tf}/BTCUSDT-{tf}-{m}.zip" for m in MONTHS]
        out += [f"spot/daily/klines/BTCUSDT/{tf}/BTCUSDT-{tf}-{d}.zip" for d in NOV]
    out += [f"futures/um/monthly/fundingRate/BTCUSDT/BTCUSDT-fundingRate-{m}.zip" for m in MONTHS]
    out += [f"futures/um/daily/metrics/BTCUSDT/BTCUSDT-metrics-{d}.zip" for d in METRIC_DAYS]
    return out


if __name__ == "__main__":
    files = wanted()
    print(f"{len(files)} files wanted", flush=True)
    bad, done = [], 0
    with ThreadPoolExecutor(max_workers=8) as pool:
        for rel, status in pool.map(download.fetch, files):
            done += 1
            if status != "ok":
                bad.append(f"{rel}: {status}")
            if done % 200 == 0:
                print(f"{done}/{len(files)} ({len(bad)} not ok)", flush=True)
    start = 1793491200000
    rows = json.loads(download._get(f"https://fapi.binance.com/fapi/v1/fundingRate?symbol=BTCUSDT&startTime={start}&limit=1000"))
    (download.RAW / "funding_2026-11.json").write_text(json.dumps(rows), encoding="utf-8")
    (download.RAW / "missing.txt").write_text("\n".join(bad), encoding="utf-8")
    total = sum(p.stat().st_size for p in download.RAW.rglob("*") if p.is_file())
    print(f"done: {len(files) - len(bad)} ok, {len(bad)} not ok, {total / 1e6:.1f} MB")
