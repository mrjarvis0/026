"""Download one year (2025-12-01 .. 2026-11-30) of public Binance data, checksum-verified.

    python download.py

Public, keyless GETs over HTTPS only. Every zip is kept only if its SHA-256 matches the .CHECKSUM
published beside it. Nothing downloaded is ever executed or unpacked to disk.
"""
from __future__ import annotations

import hashlib
import json
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

RAW = Path(__file__).resolve().parent / "data" / "raw"
BASE = "https://data.binance.vision/data"
MONTHS = ["2025-12"] + [f"2026-{m:02d}" for m in range(1, 11)]        # published as monthly files
DAYS = [str(date(2026, 11, 1) + timedelta(d)) for d in range(30)]     # November: daily files
ALL_DAYS = [str(date(2025, 12, 1) + timedelta(d)) for d in range(365)]
ETH_TFS = ("1m", "5m", "15m", "1h", "4h", "1d")


def wanted() -> list[str]:
    out = []
    for symbol, tfs in (("ETHUSDT", ETH_TFS), ("BTCUSDT", ("5m",))):  # BTC: was a move market-wide?
        for tf in tfs:
            out += [f"spot/monthly/klines/{symbol}/{tf}/{symbol}-{tf}-{m}.zip" for m in MONTHS]
            out += [f"spot/daily/klines/{symbol}/{tf}/{symbol}-{tf}-{d}.zip" for d in DAYS]
    # futures: open interest, long/short and taker ratios every 5 min; funding paid
    out += [f"futures/um/daily/metrics/ETHUSDT/ETHUSDT-metrics-{d}.zip" for d in ALL_DAYS]
    out += [f"futures/um/monthly/fundingRate/ETHUSDT/ETHUSDT-fundingRate-{m}.zip" for m in MONTHS]
    return out


def _get(url: str) -> bytes:
    for attempt in range(4):
        try:
            with urllib.request.urlopen(url, timeout=90) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                raise
        except Exception:
            pass
        time.sleep(2 * (attempt + 1))
    raise OSError(f"gave up on {url}")


def fetch(rel: str) -> tuple[str, str]:
    dest = RAW / rel
    try:
        if not dest.exists():
            expected = _get(f"{BASE}/{rel}.CHECKSUM").split()[0].decode()
            blob = _get(f"{BASE}/{rel}")
            if hashlib.sha256(blob).hexdigest() != expected:
                return rel, "checksum mismatch"
            dest.parent.mkdir(parents=True, exist_ok=True)
            tmp = dest.with_suffix(".part")
            tmp.write_bytes(blob)
            tmp.replace(dest)
        return rel, "ok"
    except urllib.error.HTTPError as e:
        return rel, f"HTTP {e.code}"
    except Exception as e:
        return rel, f"{type(e).__name__}"


def funding_november() -> int:
    """No monthly file for the running month: the public REST history instead."""
    start = 1793491200000  # 2026-11-01T00:00Z
    rows = json.loads(_get(f"https://fapi.binance.com/fapi/v1/fundingRate?symbol=ETHUSDT&startTime={start}&limit=1000"))
    (RAW / "funding_2026-11.json").write_text(json.dumps(rows), encoding="utf-8")
    return len(rows)


if __name__ == "__main__":
    files = wanted()
    print(f"{len(files)} files wanted", flush=True)
    bad, done = [], 0
    with ThreadPoolExecutor(max_workers=8) as pool:
        for rel, status in pool.map(fetch, files):
            done += 1
            if status != "ok":
                bad.append(f"{rel}: {status}")
            if done % 100 == 0:
                print(f"{done}/{len(files)} ({len(bad)} not ok)", flush=True)
    RAW.mkdir(parents=True, exist_ok=True)
    print(f"funding november rows: {funding_november()}")
    total = sum(p.stat().st_size for p in RAW.rglob("*") if p.is_file())
    (RAW / "missing.txt").write_text("\n".join(bad), encoding="utf-8")
    print(f"done: {len(files) - len(bad)} ok, {len(bad)} not ok, {total / 1e6:.1f} MB")
    for line in bad[:20]:
        print("  ", line)
