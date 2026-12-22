"""Download the full public history of new USDT-M perpetuals and turn it into the study's candle files.

    python -I research/fvg/fetch_new.py <out folder> HOMEUSDT 龙虾USDT

Public, keyless GETs from data.binance.vision; a zip is kept only if its SHA-256 matches the .CHECKSUM beside it.
Zips are read in memory, nothing is unpacked or run. Monthly files up to last month, daily files for this month.
"""
import csv
import gzip
import hashlib
import io
import sys
import urllib.error
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "eth"))
from download import BASE, _get  # noqa: E402 - the retrying GET the ETH study uses

TFS = ("1m", "15m", "1h")
FIRST = date(2025, 6, 1)  # before the older of the two listings


def wanted(symbol, today):
    months, d = [], FIRST
    while d < today.replace(day=1):
        months.append(f"{d:%Y-%m}")
        d = (d + timedelta(32)).replace(day=1)
    days = [str(today.replace(day=1) + timedelta(n)) for n in range(today.day - 1)]
    root = "futures/um"
    files = [f"{root}/{kind}/klines/{symbol}/{tf}/{symbol}-{tf}-{x}.zip" for tf in TFS for kind, xs in (("monthly", months), ("daily", days)) for x in xs]
    return files + [f"{root}/monthly/fundingRate/{symbol}/{symbol}-fundingRate-{m}.zip" for m in months]


def fetch(rel, raw):
    dest = raw / rel
    if dest.exists():
        return rel, "ok"
    try:
        expected = _get(f"{BASE}/{quote(rel)}.CHECKSUM").split()[0].decode()
        blob = _get(f"{BASE}/{quote(rel)}")
    except urllib.error.HTTPError as e:
        return rel, f"HTTP {e.code}"  # 404: before the listing
    except OSError as e:
        return rel, str(e)
    if hashlib.sha256(blob).hexdigest() != expected:
        return rel, "checksum mismatch"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(blob)
    return rel, "ok"


def candles(raw, symbol, tf):
    """{open time in ms: [open, high, low, close, volume]} from every zip of one timeframe."""
    rows = {}
    for z in sorted(raw.glob(f"futures/um/*/klines/{symbol}/{tf}/*.zip")):
        with zipfile.ZipFile(z) as f, f.open(f.namelist()[0]) as h:
            for r in csv.reader(io.TextIOWrapper(h, "utf-8")):
                if r and r[0].isdigit():  # newer files carry a header line
                    t = int(r[0])
                    rows[t // 1000 if t > 10**14 else t] = [float(x) for x in r[1:6]]
    return rows


if __name__ == "__main__":
    out, symbols = Path(sys.argv[1]), sys.argv[2:]
    today = datetime.now(timezone.utc).date()
    for symbol in symbols:
        with ThreadPoolExecutor(max_workers=6) as pool:
            done = list(pool.map(lambda rel: fetch(rel, out / "raw"), wanted(symbol, today)))
        bad = [f"{rel.rsplit('/', 1)[-1]}: {why}" for rel, why in done if why not in ("ok", "HTTP 404")]
        print(f"{symbol}: {sum(w == 'ok' for _, w in done)} files, {sum(w == 'HTTP 404' for _, w in done)} before listing, problems: {bad}".encode("ascii", "replace").decode(), flush=True)
        for tf in TFS:
            rows = candles(out / "raw", symbol, tf)
            times = sorted(rows)
            step = {"1m": 60_000, "15m": 900_000, "1h": 3_600_000}[tf]
            missing = (times[-1] - times[0]) // step + 1 - len(times)
            with gzip.open(out / f"{symbol.removesuffix('USDT')}-USDT_{tf}.csv.gz", "wt", encoding="utf-8", newline="") as h:
                w = csv.writer(h)
                w.writerow(["ts", "Open", "High", "Low", "Close", "Volume"])
                w.writerows([datetime.fromtimestamp(t / 1000, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), *rows[t]] for t in times)
            first, last = (datetime.fromtimestamp(t / 1000, timezone.utc) for t in (times[0], times[-1]))
            print(f"  {tf}: {len(times)} candles {first:%Y-%m-%d %H:%M} to {last:%Y-%m-%d %H:%M}, {missing} missing", flush=True)
    size = sum(p.stat().st_size for p in out.rglob("*") if p.is_file())
    print(f"total on disk: {size / 1e6:.1f} MB")
