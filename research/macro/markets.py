"""Second study: which news moves stocks, currencies, gold and India. Rules in PLAN.md, written first.
python research/macro/markets.py fetch | (nothing: run -> markets.json, forecasts.json)"""
from __future__ import annotations

import csv
import json
import re
import sys
import urllib.parse
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np

from study import DATA, GROUPS, HERE, NY, Prices, events, interval, number, ratios, stamp

ALPHA = 0.05 / 22
HOURLY = {"ES": "ES=F", "NQ": "NQ=F", "GOLD": "GC=F", "EUR": "EURUSD=X", "GBP": "GBPUSD=X", "JPY": "JPY=X", "INR": "INR=X"}
DAILY = {"SPX": "^GSPC", "NIFTY": "^NSEI", "BANK": "^NSEBANK", "INR": "INR=X"}
COPY = "https://huggingface.co/datasets/XOOMAR/us-economic-release-calendar/resolve/main/us-economic-release-calendar.csv"
NOWCAST = "https://www.clevelandfed.org/-/media/files/webcharts/inflationnowcasting/nowcast_month.json"
NYFED = "https://www.newyorkfed.org/research/calendars/i-{m}.html"
MONTHS = ("apr25", "may25", "jun25", "jul25", "aug25", "sep25")
NAMES = {"cpi": "Consumer Price Index", "jobs": "Employment Situation", "ppi": "Producer Price Index", "retail": "Advance Retail Sales", "jolts": "JOLTS",
         "ism": "ISM (?:Non-)?Manufacturing", "claims": "Initial Claims"}
IN_COPY = {"cpi": "CPI", "jobs": "Nonfarm Payrolls", "ppi": "PPI", "retail": "Retail Sales", "jolts": "JOLTS", "minutes": "FOMC Minutes"}
# The last day of each meeting. Typed; the days of 2021-22 and 2024-26 were checked against the RBI's own releases (2026-12-26).
RBI = """2020-02-06 2020-08-06 2020-10-09 2020-12-04 2021-02-05 2021-04-07 2021-06-04 2021-08-06 2021-10-08 2021-12-08 2022-02-10 2022-04-08 2022-05-04 2022-06-08
2022-08-05 2022-09-30 2022-12-07 2023-02-08 2023-04-06 2023-06-08 2023-08-10 2023-10-06 2023-12-08 2024-02-08 2024-04-05 2024-06-07 2024-08-08 2024-10-09 2024-12-06
2025-02-07 2025-04-09 2025-06-06 2025-08-06 2025-10-01 2025-12-05 2026-02-06 2026-04-08 2026-06-05 2026-08-05 2026-10-07 2026-12-04""".split()


def fetch() -> None:
    from fetch import get
    chart = "https://query1.finance.yahoo.com/v8/finance/chart/{s}?range={r}&interval={i}"
    for k, s in HOURLY.items():
        (DATA / f"h_{k}.json").write_bytes(get(chart.format(s=urllib.parse.quote(s), r="730d", i="1h")))
    for k, s in DAILY.items():
        (DATA / f"d_{k}.json").write_bytes(get(chart.format(s=urllib.parse.quote(s), r="15y", i="1d")))
    (DATA / "schedule_copy.csv").write_bytes(get(COPY))
    (DATA / "nowcast.json").write_bytes(get(NOWCAST))
    for m in MONTHS:
        (DATA / f"ny_{m}.htm").write_bytes(get(NYFED.format(m=m)))


def ny_days(page: str, year: int, month: int) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for d, body in re.findall(r"(?s)<div>\s*(\d\d)\s*<br/?>(.*?)</div>", page):
        for g, name in NAMES.items():
            if re.search(rf">\s*{name}[^<]*</a>", body):
                out.setdefault(g, []).append(f"{year}-{month:02d}-{d}")
    return out


def all_days() -> dict[str, list[str]]:
    old = events(json.loads((DATA / "days.json").read_text(encoding="utf-8")))
    out = {g: {d for d in v if d <= "2025-04-07"} for g, v in old.items()}
    for m in MONTHS:
        month = "jan feb mar apr may jun jul aug sep oct nov dec".split().index(m[:3]) + 1
        for g, days in ny_days((DATA / f"ny_{m}.htm").read_text(encoding="utf-8", errors="replace"), 2000 + int(m[3:]), month).items():
            out[g] |= {d for d in days if d > "2025-04-07"}
    copy = list(csv.DictReader((DATA / "schedule_copy.csv").read_text(encoding="utf-8").splitlines()))
    for g, name in IN_COPY.items():
        out[g] |= {r["scheduled_at"][:10] for r in copy if r["event_name"].startswith(name) and "2025-12-01" <= r["scheduled_at"] <= "2026-12-24"}
    fresh = json.loads((DATA / "fresh.json").read_text(encoding="utf-8"))
    for g in ("fomc", "pce", "gdp"):
        out[g] |= {d for d in fresh[g] if "2025-04-07" < d <= "2026-12-24"}
    return {g: sorted(v) for g, v in out.items()}


def india_cpi() -> list[str]:
    """The 12th, or the next weekday: what the ministry did in every month of 2026 that its calendar shows."""
    out = []
    for y in range(2020, 2027):
        for m in range(1, 13):
            d = date(y, m, 12)
            while d.weekday() > 4:
                d += timedelta(days=1)
            out.append(d.isoformat())
    return [d for d in out if d <= "2026-12-24"]


def chart(name: str):
    r = json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))["chart"]["result"][0]
    q = r["indicators"]["quote"][0]
    rows = [(t, o, h, l, c) for t, o, h, l, c in zip(r["timestamp"], q["open"], q["high"], q["low"], q["close"]) if None not in (o, h, l, c) and l > 0]
    return rows, ZoneInfo(r["meta"]["exchangeTimezoneName"])


def verdict(r: list[tuple[str, float]], alpha: float = ALPHA) -> dict:
    """r: (day, ratio), oldest first."""
    x = np.array([v for _, v in sorted(r)])
    if len(x) < 20:
        return {"n": len(x), "ratio": round(float(np.median(x)), 2) if len(x) else None, "verdict": "too few"}
    lo, hi = interval(x, alpha)
    halves = [float(np.median(h)) for h in np.array_split(x, 2)]
    return {"n": len(x), "ratio": round(float(np.median(x)), 2), "low": round(lo, 2), "high": round(hi, 2), "halves": [round(h, 2) for h in halves],
            "verdict": "shown" if (lo > 1 and min(halves) > 1) or (hi < 1 and max(halves) < 1) else "not shown"}


def against(days: list[str], value: dict[str, float], busy: set[str]) -> list[tuple[str, float]]:
    """Each day's value over the median of the same weekday 1 to 4 weeks before and after, days with news left out."""
    out = []
    for d in days:
        near = [(date.fromisoformat(d) + timedelta(days=k)).isoformat() for k in (-28, -21, -14, -7, 7, 14, 21, 28)]
        base = [value[x] for x in near if x in value and x not in busy]
        if d in value and len(base) >= 3 and np.median(base) > 0:
            out.append((d, value[d] / float(np.median(base))))
    return out


def hour(rows, clock: str) -> dict[str, float]:
    """New York day -> range of the clock hour that holds `clock`."""
    want = int(clock[:2])
    out = {}
    for t, _o, h, l, _c in rows:
        d = datetime.fromtimestamp(t, NY)
        if d.hour == want and d.minute == 0:
            out[d.date().isoformat()] = float(np.log(h / l))
    return out


def daily(name: str) -> tuple[dict[str, float], dict[str, float], list[str]]:
    """local day -> range; local day -> |opening gap|; the days."""
    rows, zone = chart(name)
    rng, gap, before = {}, {}, None
    for t, o, h, l, c in rows:
        d = datetime.fromtimestamp(t, zone).date().isoformat()
        if d >= "2019-12-01":
            rng[d] = float(np.log(h / l))
            if before:
                gap[d] = abs(float(np.log(o / before)))
        before = c
    return rng, gap, sorted(rng)


def shift(days: list[str], trading: list[str]) -> list[str]:
    """The first Indian trading day after each day."""
    from bisect import bisect_right
    return [trading[i] for d in days if (i := bisect_right(trading, d)) < len(trading)]


def run() -> dict:
    ev = all_days()
    big = [g for g in GROUPS if g != "claims"]
    out: dict = {"events": {g: len(v) for g, v in ev.items()}, "hour": {}, "day": {}, "india": {}}
    at = {c: {d for g in big if GROUPS[g][0] == c for d in ev[g]} for c in {GROUPS[g][0] for g in GROUPS}}
    for k in HOURLY:
        rows, _ = chart(f"h_{k}")
        out["hour"][k] = {}
        for g, (clock, _n) in GROUPS.items():
            # one group per minute of a day, as in the first study
            taken = {d for h in GROUPS if h != g and list(GROUPS).index(h) < list(GROUPS).index(g) and GROUPS[h][0] == clock for d in ev[h]}
            out["hour"][k][g] = verdict(against([d for d in ev[g] if d not in taken], hour(rows, clock), at[clock]))
    euro, near = Prices(np.load(DATA / "EURUSDT.npy")), sorted(stamp(d, GROUPS[g][0]) for g in big for d in ev[g])
    out["eur_5min"] = {}
    for g, (clock, _n) in GROUPS.items():
        taken = {d for h in list(GROUPS)[:list(GROUPS).index(g)] if GROUPS[h][0] == clock for d in ev[h]}
        out["eur_5min"][g] = verdict([(d, x) for d, x, _m, _b in ratios(euro, [d for d in ev[g] if d not in taken], clock, near, (0, 30))])
    busy = {d for g in ("fomc", "cpi", "jobs", "pce", "ppi") for d in ev[g]}
    rng, _gap, _t = daily("d_SPX")
    out["day"]["SPX"] = {g: verdict(against(ev[g], rng, busy | set(ev[g]))) for g in GROUPS}
    for k in ("NIFTY", "BANK"):
        rng, gap, trading = daily(f"d_{k}")
        after = set(shift(sorted(busy), trading)) | set(RBI) | set(shift(india_cpi(), trading))
        out["india"][k] = {g: verdict(against(shift(ev[g], trading), gap, after | set(shift(ev[g], trading)))) for g in GROUPS}
        out["india"][k]["rbi"] = verdict(against(RBI, rng, set(RBI) | set(shift(sorted(busy), trading))))
        out["india"][k]["in_cpi"] = verdict(against(shift(india_cpi(), trading), gap, after))
    return out


def forecasts() -> dict:
    """Average miss against the published month-on-month figure: the Cleveland Fed's last nowcast and Forex Factory's forecast, same months."""
    rows = json.loads((DATA / "days.json").read_text(encoding="utf-8"))
    ff = {(n, d[:7]): (number(a), number(f)) for d, n, _i, a, f, _p in rows if n in ("CPI m/m", "Core CPI m/m", "Core PCE Price Index m/m")}
    line = {"CPI m/m": "CPI Inflation", "Core CPI m/m": "Core CPI Inflation", "Core PCE Price Index m/m": "Core PCE Inflation"}
    out = {}
    for name, series in line.items():
        miss: dict[str, list[float]] = {"cleveland": [], "forex_factory": [], "last_month": []}
        prev = None
        for m in json.loads((DATA / "nowcast.json").read_text(encoding="utf-8-sig")):
            y, mo = map(int, m["chart"]["subcaption"].split("-"))
            values = [float(v["value"]) for s in m["dataset"] if s.get("seriesname") == series for v in s["data"] if v.get("value") not in ("", None)]
            released = f"{y + mo // 12}-{mo % 12 + 1:02d}"      # the month after
            a, f = ff.get((name, released), (None, None))
            if a is not None and f is not None and values and prev is not None and y >= 2020:
                miss["cleveland"].append(abs(round(values[-1], 1) - a))
                miss["forex_factory"].append(abs(f - a))
                miss["last_month"].append(abs(prev - a))
            prev = a if a is not None else prev
        out[name] = {"months": len(miss["cleveland"]), **{k: round(float(np.mean(v)), 3) for k, v in miss.items() if v}}
    return out


if __name__ == "__main__":
    if sys.argv[1:] == ["fetch"]:
        fetch()
        raise SystemExit
    res = run()
    (HERE / "markets.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(res["events"])
    show = lambda v: f"{v['ratio']}{'*' if v['verdict'] == 'shown' else ''}({v['n']})"  # noqa: E731
    for part in ("hour", "day", "india"):
        for k, v in res[part].items():
            print(f"{part:5} {k:6}", " ".join(f"{g}:{show(x)}" for g, x in v.items()))
    print("euro, 5 minutes", " ".join(f"{g}:{show(x)}" for g, x in res["eur_5min"].items()))
    f = forecasts()
    (HERE / "forecasts.json").write_text(json.dumps(f, indent=1), encoding="utf-8")
    print(f)
