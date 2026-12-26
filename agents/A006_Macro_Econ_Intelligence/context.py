"""Rates, bond yields, currencies and India's newest figures: data/macro/context.json. Facts beside the calendar; no side, no score.

Yields: US Treasury. Policy rates: each central bank. Currencies: the ECB's daily reference rates; the dollar index is worked out from them with
the published weights of the ICE index, so it needs no paid source and is a day's fixing, not a live price. India: RBI and the statistics ministry."""
from __future__ import annotations

import csv
import json
import time
from datetime import datetime
from pathlib import Path

from agents.A006_Macro_Econ_Intelligence import sources as s, world as w
from agents.A006_Macro_Econ_Intelligence.agenda import FILE as CALENDAR, H, iso, save, ts

FILE = CALENDAR.with_name("context.json")
EVERY, RETRY = 6 * H, 30 * 60
TREASURY = "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/{y}/all?type=daily_treasury_yield_curve&field_tdr_date_value={y}&_format=csv"
FED_RATE = "https://markets.newyorkfed.org/api/rates/unsecured/effr/last/1.json"
ECB_DATA = "https://data-api.ecb.europa.eu/service/data/"
ECB_RATE = ECB_DATA + "FM/D.U2.EUR.4F.KR.DFR.LEV?lastNObservations=1&format=csvdata&detail=dataonly"
ECB_FX = ECB_DATA + "EXR/D.USD+JPY+GBP+INR+CAD+SEK+CHF.EUR.SP00.A?lastNObservations=25&format=csvdata&detail=dataonly"
BOE_RATE = ("https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp?csv.x=yes&Datefrom=01/{m}/{y}&Dateto=now"
            "&SeriesCodes=IUDBEDR&CSVF=TN&UsingCodes=Y&VPD=Y&VFD=N")
WEIGHTS = {"EUR": -0.576, "JPY": 0.136, "GBP": -0.119, "CAD": 0.091, "SEK": 0.042, "CHF": 0.036}    # ICE U.S. Dollar Index


def treasury(text: str) -> dict:
    """Newest first. Changes in percentage points against the day before and five trading days before."""
    rows = [(datetime.strptime(r["Date"], "%m/%d/%Y").date().isoformat(), float(r["2 Yr"]), float(r["10 Yr"])) for r in csv.DictReader(text.splitlines()) if r.get("2 Yr") and r.get("10 Yr")]
    rows.sort(reverse=True)
    if not rows:
        raise ValueError("no yields in the Treasury's file")
    diff = lambda i, k: round(rows[0][i] - rows[k][i], 2) if len(rows) > k else None  # noqa: E731
    day, two, ten = rows[0]
    return {"as_on": day, "us2": {"yield": two, "d1": diff(1, 1), "d5": diff(1, 5)}, "us10": {"yield": ten, "d1": diff(2, 1), "d5": diff(2, 5)}, "gap": round(ten - two, 2)}


def currencies(text: str) -> dict:
    """Pairs the way traders quote them, and the dollar index, with the change in percent over 1 and 20 fixings."""
    euro: dict[str, dict[str, float]] = {}
    for r in csv.DictReader(text.splitlines()):
        if r.get("OBS_VALUE"):
            euro.setdefault(r["TIME_PERIOD"], {})[r["CURRENCY"]] = float(r["OBS_VALUE"])
    days = sorted(d for d, v in euro.items() if {"USD", "JPY", "GBP", "INR"} <= set(v))
    if len(days) < 2:
        raise ValueError("fewer than two days in the ECB's rates")

    def at(day: str) -> dict[str, float]:
        v = euro[day]
        usd = {c: v["USD"] / v[c] if c == "GBP" else v[c] / v["USD"] for c in v if c != "USD"}     # GBP/USD, but USD/JPY
        usd["EUR"] = v["USD"]
        out = {"EUR/USD": usd["EUR"], "GBP/USD": usd["GBP"], "USD/JPY": usd["JPY"], "USD/INR": usd["INR"]}
        if set(WEIGHTS) <= set(usd):
            index = 50.14348112
            for c, x in WEIGHTS.items():
                index *= usd[c] ** x
            out["Dollar index"] = index
        return out
    new = at(days[-1])
    pct = lambda name, k: round((new[name] / at(days[-1 - k])[name] - 1) * 100, 2) if len(days) > k and name in at(days[-1 - k]) else None  # noqa: E731
    return {"as_on": days[-1], "pairs": {n: {"rate": round(v, 4 if v < 10 else 2), "d1": pct(n, 1), "d20": pct(n, 20)} for n, v in new.items()}}


def fed_rate(text: str) -> dict:
    r = json.loads(text)["refRates"][0]
    return {"bank": "Fed", "country": "US", "low": float(r["targetRateFrom"]), "rate": float(r["targetRateTo"]), "as_on": r["effectiveDate"]}


def ecb_rate(text: str) -> dict:
    r = list(csv.DictReader(text.splitlines()))[-1]
    return {"bank": "ECB", "country": "EU", "rate": float(r["OBS_VALUE"]), "as_on": r["TIME_PERIOD"]}


def boe_rate(text: str) -> dict:
    r = [x for x in csv.DictReader(text.splitlines()) if x.get("IUDBEDR")][-1]
    return {"bank": "Bank of England", "country": "UK", "rate": float(r["IUDBEDR"]), "as_on": datetime.strptime(r["DATE"].strip(), "%d %b %Y").date().isoformat()}


def india(now: float, get) -> dict:
    """The newest published value of each figure, with the month or quarter's release day."""
    today, out = iso(now)[:10], {}
    for group, days in w.india_days(iso(now - 100 * 86400)[:10], 5).items():
        for day in sorted((d for d in days if d <= today), reverse=True)[:2]:
            got = w.india_figure(group, day, get(w.india_url(group, day)))
            if got:
                (name, value), = got.items()
                out[name] = {"value": value, "released": day}
                break
    if not out:
        raise ValueError("no figure of India could be read")
    return out


def refresh(path: Path = FILE, now: float | None = None, get=s.get) -> list[str]:
    """Reads what is older than six hours; a part that cannot be read keeps its last value, its day and its error. Returns the failures."""
    now, failed = now or time.time(), []
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
        state = state if state["schema"] == 1 and isinstance(state["parts"], dict) else None
    except (OSError, ValueError, KeyError, TypeError):
        state = None
    state = state or {"schema": 1, "parts": {}}
    day = datetime.fromisoformat(iso(now))
    before = day.replace(day=1).strftime("%b") if day.day > 7 else datetime.fromisoformat(iso(now - 15 * 86400)).strftime("%b")
    year = day.year if day.day > 7 or day.month > 1 else day.year - 1      # the first days of January still need December
    asks = {"us_yields": lambda: treasury(get(TREASURY.format(y=year))), "currencies": lambda: currencies(get(ECB_FX)),
            "fed": lambda: fed_rate(get(FED_RATE)), "ecb": lambda: ecb_rate(get(ECB_RATE)), "boe": lambda: boe_rate(get(BOE_RATE.format(m=before, y=year))),
            "boj": lambda: {"bank": "Bank of Japan", "country": "Japan", "rate": w.boj_rate(get(w.BOJ_HOME)), "as_on": iso(now)[:10]},
            "rbi": lambda: w.rbi_market(get(w.RBI_HOME)), "india": lambda: india(now, get)}
    asked = False
    for name, ask in asks.items():
        me = state["parts"].setdefault(name, {"read_at": None, "tried_at": None, "error": None, "data": None})
        if me["read_at"] and now - ts(me["read_at"]) < EVERY or me["error"] and now - ts(me["tried_at"]) < RETRY:
            continue
        me["tried_at"], asked = iso(now), True
        try:
            me["data"], me["read_at"], me["error"] = ask(), iso(now), None
        except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError, StopIteration) as exc:
            me["error"] = f"{type(exc).__name__}: {exc}"[:200]
            failed.append(f"{name}: {me['error']}")
    if asked:
        state["as_of"] = iso(now)
        save(state, path)
    return failed
