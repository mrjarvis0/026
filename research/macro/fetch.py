"""Data of the news study into data/ (never committed): the days of past releases and 5-minute candles of Binance's archive.
python research/macro/fetch.py days|fed|check|candles"""
from __future__ import annotations

import csv
import io
import json
import re
import sys
import urllib.error
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from html import unescape
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np

DATA = Path(__file__).parent / "data"
NY = ZoneInfo("America/New_York")
FF = "https://huggingface.co/datasets/Ehsanrs2/Forex_Factory_Calendar/resolve/main/forex_factory_cache.csv"
FED = "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm"
BEA = "https://apps.bea.gov/API/signup/release_dates.json"
ARCHIVE = "https://data.binance.vision/data/spot/monthly/klines/{s}/5m/{s}-5m-{m}.zip"
COINS = ("BTCUSDT", "ETHUSDT", "SOLUSDT", "EURUSDT")
MONTHS = [f"{y}-{m:02d}" for y in range(2020, 2027) for m in range(1, 13) if (y, m) <= (2026, 11)]


def get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def days(source: Path | None = None) -> None:
    text = source.read_text(encoding="utf-8") if source else get(FF).decode("utf-8")
    csv.field_size_limit(10**7)
    out = []
    for r in csv.DictReader(io.StringIO(text)):
        if r["Currency"] == "USD" and r["DateTime"] >= "2019-12-15":
            out.append([r["DateTime"][:10], r["Event"]  # the day as written: most rows carry no hour (midnight in Tehran), see check()
                       , r["Impact"], r["Actual"], r["Forecast"], r["Previous"]])
    (DATA / "days.json").write_text(json.dumps(out), encoding="utf-8")
    print(len(out), "rows", out[0][0], out[-1][0])


MONTH = "January February March April May June July August September October November December".split()


def _meetings(page: str, year: int) -> list[str]:
    part = page[page.index(f"{year} FOMC Meetings"):]
    part = part[:part.index("FOMC Meetings", 20)]
    out = []
    for m1, m2, d1, d2 in re.findall(r"\b([A-Z][a-z]+)(?:/([A-Z][a-z]+))? (\d{1,2})-(\d{1,2})\b", part):
        last = next((i for i, n in enumerate(MONTH) if n.startswith((m2 or m1)[:3])), None)
        if last is not None:
            out.append(f"{year}-{last + 1:02d}-{int(d2):02d}")
    return sorted(set(out))


def fed() -> None:
    """Fresh years: decision days from the Fed's page (second day of each two-day meeting), GDP and PCE days from BEA."""
    page = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", unescape(get(FED).decode("utf-8"))))
    fomc = [d for y in (2025, 2026) for d in _meetings(page, y)]
    bea = json.loads(get(BEA))
    ny = lambda k: [datetime.fromisoformat(t).astimezone(NY).strftime("%Y-%m-%d") for t in bea[k]["release_dates"]]  # noqa: E731
    out = {"fomc": sorted(fomc), "pce": ny("Personal Income and Outlays"), "gdp": ny("Gross Domestic Product")}
    (DATA / "fresh.json").write_text(json.dumps(out), encoding="utf-8")
    print({k: (len(v), v[:3], v[-2:]) for k, v in out.items()})


def check() -> None:
    """Is the written day the New York day? Against the Fed's own list 2021 to 2024, and jobs reports, which come on Fridays."""
    rows = json.loads((DATA / "days.json").read_text(encoding="utf-8"))
    page = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", unescape(get(FED).decode("utf-8"))))
    official = {d for y in range(2021, 2025) for d in _meetings(page, y)}
    ours = {r[0] for r in rows if r[1] == "FOMC Statement" and "2021" <= r[0] < "2025"}
    print("fed", len(official), "ours", len(ours), "missing", sorted(official - ours), "extra", sorted(ours - official))
    jobs = sorted({r[0] for r in rows if r[1] == "Non-Farm Employment Change"})
    print("jobs", len(jobs), "not on a Friday", [d for d in jobs if datetime.fromisoformat(d).weekday() != 4])


def _month(s: str, m: str):
    try:
        z = zipfile.ZipFile(io.BytesIO(get(ARCHIVE.format(s=s, m=m))))
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None  # not listed yet
        raise
    a = np.genfromtxt(io.BytesIO(z.read(z.namelist()[0])), delimiter=",", usecols=(0, 1, 2, 3, 4))
    a = a[~np.isnan(a[:, 0])]
    a[:, 0] = np.where(a[:, 0] > 1e14, a[:, 0] / 1e6, a[:, 0] / 1e3)  # microseconds since 2025
    return a


def candles() -> None:
    for s in COINS:
        if (DATA / f"{s}.npy").exists():
            continue
        with ThreadPoolExecutor(6) as ex:
            parts = [p for p in ex.map(lambda m: _month(s, m), MONTHS) if p is not None]
        a = np.concatenate(parts)
        a = a[np.argsort(a[:, 0])]
        np.save(DATA / f"{s}.npy", a)
        print(s, len(a), datetime.fromtimestamp(a[0, 0]), datetime.fromtimestamp(a[-1, 0]), "missing", int((a[-1, 0] - a[0, 0]) / 300 + 1 - len(a)), flush=True)


if __name__ == "__main__":
    DATA.mkdir(exist_ok=True)
    what = sys.argv[1]
    days(Path(sys.argv[2]) if len(sys.argv) > 2 else None) if what == "days" else {"fed": fed, "candles": candles, "check": check}[what]()
