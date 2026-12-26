"""Where the dates, forecasts and results come from. Public pages, no key; each reader raises when a page no longer says what it did.

This file: the United States and the weekly list. world.py: other countries. forecasts.py: what others expect.
Every result comes from its publisher. www.bls.gov refuses programs, so its dates come from three others that agree: a public copy of the
agencies' schedules (a year ahead), the New York Fed's own calendar (this month), and this week's list. Its numbers come from its own data
interface, which is open. A page is data: nothing in it is ever followed as an instruction."""
from __future__ import annotations

import csv
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta
from email.utils import parsedate_to_datetime
from html import unescape
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

from agents.A006_Macro_Econ_Intelligence.groups import BY_NAME, GROUPS, NY

UA = "026-A006/0.1 (read-only research)"
HOSTS = {"www.federalreserve.gov", "apps.bea.gov", "www.bea.gov", "nfs.faireconomy.media", "www.census.gov", "api.bls.gov", "www.newyorkfed.org", "huggingface.co",
         "home.treasury.gov", "markets.newyorkfed.org", "www.ecb.europa.eu", "data-api.ecb.europa.eu", "www.bankofengland.co.uk", "www.boj.or.jp", "www.rbi.org.in",
         "api.mospi.gov.in", "api.elections.kalshi.com", "www.clevelandfed.org"}
MAX_BYTES, TIMEOUT_S = 4 * 1024 * 1024, 30
FED_DATES = "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm"
FED_NEWS = "https://www.federalreserve.gov/feeds/press_monetary.xml"
BEA_DATES = "https://apps.bea.gov/API/signup/release_dates.json"
BEA_NEWS = "https://apps.bea.gov/rss/rss.xml"
CENSUS = "https://www.census.gov/economic-indicators/indicator.xml"
WEEK = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"
NYFED = "https://www.newyorkfed.org/research/calendars/i-{month}.html"
COPY = "https://huggingface.co/datasets/XOOMAR/us-economic-release-calendar/resolve/main/us-economic-release-calendar.csv"
BLS = "https://api.bls.gov/publicAPI/v1/timeseries/data/"
SCHEDULE = Path(__file__).parent / "config" / "schedule.yaml"
MONTHS = "January February March April May June July August September October November December".split()


def get(url: str, body: dict | None = None) -> str:
    """https to a listed host only, also after a redirect; no cookie, no key, nothing about the operator."""
    def checked(u: str) -> str:
        p = urllib.parse.urlsplit(u)
        if p.scheme != "https" or p.hostname not in HOSTS:
            raise ValueError(f"refused: {p.scheme}://{p.hostname}")
        return u

    class Same(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            return super().redirect_request(req, fp, code, msg, headers, checked(newurl))

    req = urllib.request.Request(checked(url), headers={"User-Agent": UA, **({"Content-Type": "application/json"} if body else {})},
                                 data=json.dumps(body).encode() if body else None)
    for last in (False, True):      # a line that breaks once is common here; a refusal (HTTPError) is an answer and is not asked again
        try:
            with urllib.request.build_opener(Same).open(req, timeout=TIMEOUT_S) as r:
                raw = r.read(MAX_BYTES + 1)
            break
        except urllib.error.HTTPError:
            raise
        except OSError:
            if last:
                raise
            time.sleep(1)
    if len(raw) > MAX_BYTES:
        raise ValueError("answer too large")
    return raw.decode("utf-8-sig", errors="replace")


def plain(html: str) -> str:
    html = re.sub(r"(?s)<(script|style).*?</\1>|<!--.*?-->", " ", html)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", unescape(unescape(html)))).strip()


# ---------------------------------------------------------------- dates

def schedule(path: Path = SCHEDULE) -> dict[str, dict]:
    """group -> {"days": [...], "source": ..., "url": ...} from the typed official lists."""
    return {r["group"]: {"days": [str(d) for d in r["days"]], "source": r["source"], "url": r["url"]} for r in yaml.safe_load(path.read_text(encoding="utf-8"))}


def fed_dates(page: str, this_year: int) -> dict[str, list[str]]:
    """Decision days (the second day of each meeting) and the minutes three weeks later. A meeting without a decision is left out:
    in November 2026 the Fed turned its October 2027 meeting into a strategy meeting."""
    parts = re.split(r"\b(20\d\d) FOMC Meetings", plain(page))
    days = []
    for year, text in zip(parts[1::2], parts[2::2]):
        if int(year) < this_year - 1:
            continue
        found = list(re.finditer(r"\b([A-Z][a-z]+)(?:/([A-Z][a-z]+))? (\d{1,2})-(\d{1,2})\*?(?!\d)", text))
        for i, m in enumerate(found):
            month = next((k for k, n in enumerate(MONTHS, 1) if n.startswith((m[2] or m[1])[:3])), None)
            behind = text[m.end():found[i + 1].start() if i + 1 < len(found) else m.end() + 200]
            if month and not re.match(r",? 20\d\d|\s*(Monetary Policy Strategy|\(?notation vote|\(?cancel)", behind, re.I):  # ", 2028": a note on the year after
                days.append(f"{year}-{month:02d}-{int(m[4]):02d}")
    days = sorted(set(days))
    if sum(d.startswith(str(this_year)) for d in days) < 6:
        raise ValueError(f"the Fed's page shows {len(days)} meetings, fewer than six in {this_year}: has it changed?")
    return {"fomc": days, "minutes": [datetime.fromordinal(datetime.fromisoformat(d).toordinal() + 21).date().isoformat() for d in days]}


def bea_dates(text: str) -> dict[str, list[str]]:
    d = json.loads(text)
    ny = lambda k: sorted({datetime.fromisoformat(t).astimezone(ZoneInfo(NY)).date().isoformat() for t in d[k]["release_dates"]})  # noqa: E731
    out = {"pce": ny("Personal Income and Outlays"), "gdp": ny("Gross Domestic Product")}
    if not all(out.values()):
        raise ValueError("no dates in BEA's file")
    return out


IN_COPY = {"cpi": "CPI (", "jobs": "Nonfarm Payrolls", "ppi": "PPI (", "retail": "Retail Sales (Advance)", "jolts": "JOLTS"}
IN_NYFED = {"cpi": "Consumer Price Index", "jobs": "Employment Situation", "ppi": "Producer Price Index", "retail": "Advance Retail Sales", "jolts": "JOLTS", "ism": "ISM (?:Non-)?Manufacturing"}


def copy_dates(text: str) -> dict[str, list[str]]:
    """A public copy of the agencies' own schedules, more than a year ahead (XOOMAR on Hugging Face, renewed several times a week)."""
    rows = list(csv.DictReader(text.splitlines()))
    ny = lambda r: datetime.fromisoformat(r["scheduled_at"]).astimezone(ZoneInfo(NY)).date().isoformat()  # noqa: E731
    out = {g: sorted({ny(r) for r in rows if r["event_name"].startswith(name)}) for g, name in IN_COPY.items()}
    if not all(len(v) >= 6 for v in out.values()):
        raise ValueError("the copy of the schedules lacks releases: has it changed?")
    return out


def nyfed_url(year: int, month: int) -> str:
    return NYFED.format(month=f"{MONTHS[month - 1][:3].lower()}{year % 100:02d}")


def nyfed_dates(page: str, year: int, month: int) -> dict[str, list[str]]:
    """The New York Fed's calendar of one month. A month it has not filled yet gives {}: that is no statement about the releases."""
    if not re.search(rf"{MONTHS[month - 1]} {year}", plain(page)):
        raise ValueError(f"this page is not {MONTHS[month - 1]} {year}")
    out: dict[str, list[str]] = {}
    for day, body in re.findall(r"(?s)<div>\s*(\d\d)\s*<br\s*/?>(.*?)</div>", page):
        for g, name in IN_NYFED.items():
            if re.search(rf">\s*{name}[^<]*</a>", body):
                out.setdefault(g, []).append(f"{year}-{month:02d}-{day}")
    return out


def week(text: str) -> dict:
    """This week's list: the figures we follow, and other countries' news it rates high. Speeches and holidays are left out.
    {"first", "last"}: the days it covers, Sunday to Saturday, so a release that is missing from it can be noticed."""
    rows, seen = [], []
    for r in json.loads(text):
        try:
            when, name, cur, impact = datetime.fromisoformat(r["date"]), str(r["title"]), str(r["country"]), str(r["impact"])
        except (KeyError, TypeError, ValueError):
            continue
        seen.append(when.date())
        group = BY_NAME.get((cur, name))
        if group or (impact == "High" and cur != "USD" and not re.search(r"Speaks|Testif|Holiday", name)):
            rows.append({"group": group, "currency": cur, "name": name, "at": when.timestamp(), "forecast": r.get("forecast") or None, "previous": r.get("previous") or None})
    if not seen:
        raise ValueError("not one entry of the weekly list could be read: has the format changed?")
    first = min(seen) - timedelta(days=(min(seen).weekday() + 1) % 7)
    return {"first": first.isoformat(), "last": (first + timedelta(days=6)).isoformat(), "rows": rows}


# ---------------------------------------------------------------- results

def number(text: str | None) -> tuple[float, str] | None:
    """'0.3%' -> (0.3, '%'); '228K' -> (228.0, 'K'); None for anything else."""
    m = re.fullmatch(r"\s*(-?\d+(?:\.\d+)?)\s*(%|K|M|B|T|)\s*", text or "")
    return (float(m[1]), m[2]) if m else None


SERIES = {"cpi": ("CUSR0000SA0", "CUSR0000SA0L1E", "CUUR0000SA0"), "jobs": ("CES0000000001", "LNS14000000", "CES0500000003"),
          "ppi": ("WPSFD4", "WPSFD49104"), "jolts": ("JTS000000000000000JOL",)}


def bls(text: str) -> dict[str, dict[str, float]]:
    d = json.loads(text)
    if d.get("status") != "REQUEST_SUCCEEDED":
        raise ValueError(f"BLS: {d.get('status')} {' '.join(map(str, d.get('message') or []))[:120]}")
    return {s["seriesID"]: {f"{x['year']}-{x['period'][1:]}": float(x["value"]) for x in s["data"] if re.fullmatch(r"-?[\d.]+", x["value"]) and x["period"] != "M13"}
            for s in d["Results"]["series"]}


def bls_body(groups: list[str], year: int) -> dict:
    return {"seriesid": [s for g in groups for s in SERIES[g]], "startyear": str(year - 2), "endyear": str(year)}


def bls_figures(group: str, data: dict[str, dict[str, float]], month: str) -> dict[str, str]:
    """The figures of one month as the weekly list writes them; {} while that month is not out."""
    def prev(m: str, back: int) -> str:
        n = int(m[:4]) * 12 + int(m[5:]) - 1 - back
        return f"{n // 12}-{n % 12 + 1:02d}"

    def change(series: str, back: int = 1) -> str | None:
        s = data.get(series, {})
        a, b = s.get(month), s.get(prev(month, back))
        return None if a is None or not b else f"{(a / b - 1) * 100 + 0.0:.1f}%".replace("-0.0%", "0.0%")
    one = lambda s: data.get(s, {}).get(month)  # noqa: E731
    if group == "cpi":
        out = {"Core CPI m/m": change("CUSR0000SA0L1E"), "CPI m/m": change("CUSR0000SA0"), "CPI y/y": change("CUUR0000SA0", 12)}
    elif group == "ppi":
        out = {"Core PPI m/m": change("WPSFD49104"), "PPI m/m": change("WPSFD4")}
    elif group == "jolts":
        out = {"JOLTS Job Openings": f"{one('JTS000000000000000JOL') / 1000:.2f}M" if one("JTS000000000000000JOL") else None}
    else:
        a, b, rate = one("CES0000000001"), data.get("CES0000000001", {}).get(prev(month, 1)), one("LNS14000000")
        out = {"Non-Farm Employment Change": f"{a - b:.0f}K" if a and b else None, "Unemployment Rate": f"{rate:.1f}%" if rate else None,
               "Average Hourly Earnings m/m": change("CES0500000003")}
    return {k: v for k, v in out.items() if v is not None}


def news(xml: str) -> list[dict]:
    """The items of a publisher's news list: title, link, New York day, text."""
    out = []
    for item in re.findall(r"(?s)<item[ >].*?</item>", xml):
        part = {k: (re.search(rf"(?s)<{k}[^>]*>\s*(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?\s*</{k}>", item) or [None, ""])[1] for k in ("title", "link", "pubDate", "description", "guid")}
        try:  # BEA writes EST and EDT, which the mail date reader knows
            day = parsedate_to_datetime(part["pubDate"]).astimezone(ZoneInfo(NY)).date().isoformat()
        except (ValueError, TypeError):
            continue
        out.append({"title": plain(part["title"]), "link": part["link"].strip(), "day": day, "text": plain(part["description"]), "guid": part["guid"].strip()})
    return out


def rate(text: str) -> float:
    """'4-1/4' -> 4.25"""
    whole, _, frac = text.partition("-") if "/" in text else (text, "", "")
    if "/" in whole:
        whole, frac = "0", whole
    top, _, bottom = frac.partition("/")
    return float(whole) + (int(top) / int(bottom) if bottom else 0)


def statement(page: str) -> dict[str, str]:
    """The upper end of the Fed's range, the way the weekly list quotes it."""
    n = r"(\d+(?:-\d/\d)?|\d/\d)"
    m = re.search(rf"target range for the federal funds rate (?:by [\w/ ]+? percentage points?,? )?(?:at|to) {n} to {n} percent", plain(page))
    if not m:
        raise ValueError("no target range in the Fed's statement: has the wording changed?")
    low, high = rate(m[1]), rate(m[2])
    if not 0 <= low < high <= 25:
        raise ValueError(f"the Fed's range reads {m[1]} to {m[2]}")
    return {"Federal Funds Rate": f"{high:.2f}%"}


def moved(text: str, words: str) -> str | None:
    """'... increased 0.2 percent' or 'decreased ...' or 'unchanged' right behind `words`."""
    m = re.search(rf"{words}[^.]{{0,80}}?\b(?:(increased|decreased)(?: at an annual rate of)? (\d+(?:\.\d+)?) percent|(unchanged))", text)
    return None if not m else "0.0%" if m[3] else f"{'-' if m[1] == 'decreased' else ''}{float(m[2]):.1f}%"


def gdp(items: list[dict], day: str) -> dict[str, str]:
    for i in items:
        kind = re.search(r"\((Advance|Second|Third) Estimate\)", i["title"])
        if i["day"] == day and i["title"].startswith("GDP") and kind and (v := moved(i["text"], r"Real gross domestic product \(GDP\)")):
            return {{"Advance": "Advance GDP q/q", "Second": "Prelim GDP q/q", "Third": "Final GDP q/q"}[kind[1]]: v}
    return {}


def pce_link(items: list[dict], day: str) -> str | None:
    return next((i["link"] for i in items if i["day"] == day and i["title"].startswith("Personal Income and Outlays")), None)


def pce(page: str) -> dict[str, str]:
    v = moved(plain(page), r"From the preceding month, .{0,200}?Excluding food and energy, the PCE price index")
    if not v:
        raise ValueError("no core PCE figure on BEA's page: has the wording changed?")
    return {"Core PCE Price Index m/m": v}


def retail(items: list[dict], day: str) -> dict[str, str]:
    for i in items:
        if i["guid"] == "retail_sales" and i["day"] == day and (m := re.search(r"\b\w+ \d{4}: ([+-]?\d+\.\d)\*? ?% Change", i["text"])):
            return {"Retail Sales m/m": f"{float(m[1]) + 0.0:.1f}%"}
    return {}


assert all(k in GROUPS for k in SERIES)
