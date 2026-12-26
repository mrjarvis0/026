"""Other central banks and India: their dates, rates and results, each from the publisher's own page or data interface."""
from __future__ import annotations

import json
import re
from calendar import monthrange
from datetime import date, datetime, timedelta

from agents.A006_Macro_Econ_Intelligence.sources import MONTHS, plain

ECB_DATES = "https://www.ecb.europa.eu/press/calendars/mgcgc/html/index.en.html"
BOE_DATES = "https://www.bankofengland.co.uk/monetary-policy/upcoming-mpc-dates"
BOJ_DATES = "https://www.boj.or.jp/en/mopo/mpmsche_minu/index.htm"
BOJ_HOME = "https://www.boj.or.jp/en/index.htm"
RBI_POLICY = "https://www.rbi.org.in/Scripts/Annualpolicy.aspx"
RBI_HOME = "https://www.rbi.org.in/"
RBI_RELEASE = "https://www.rbi.org.in/Scripts/BS_PressReleaseDisplay.aspx?prid={prid}"
MOSPI = "https://api.mospi.gov.in/api/"


def _some(days: list[str], who: str, least: int = 3) -> list[str]:
    days = sorted(set(days))
    if len(days) < least:
        raise ValueError(f"only {len(days)} meeting days on the page of the {who}: has it changed?")
    return days


def ecb(page: str) -> list[str]:
    """The day of the press conference of each monetary policy meeting; meetings without a decision say "non-monetary"."""
    entries = re.findall(r"(\d\d)/(\d\d)/(20\d\d) ((?:(?!\d\d/\d\d/20\d\d).)*)", plain(page))
    return _some([f"{y}-{m}-{d}" for d, m, y, what in entries if "ECB: monetary policy meeting" in what and ("press conference" in what or "(Day 2)" in what)], "ECB")


def boe(page: str) -> list[str]:
    text, out = plain(page), []
    for year, part in zip(*[iter(re.split(r"\b(20\d\d) (?:confirmed|provisional) dates", text)[1:])] * 2):
        out += [f"{year}-{MONTHS.index(m) + 1:02d}-{int(d):02d}" for d, m in re.findall(r"\b(?:Mon|Tues|Wednes|Thurs|Fri)day (\d{1,2}) (%s)\b" % "|".join(MONTHS), part)]
    return _some(out, "Bank of England")


def boj(page: str) -> list[str]:
    """The second day of each meeting, the first column of the table of a year."""
    parts, out = re.split(r"\b(20\d\d) Table : 20\d\d", plain(page)), []
    for year, part in zip(parts[1::2], parts[2::2]):
        for m, d in re.findall(r"\b([A-Z][a-z]{2,8})\.? \d{1,2} \([A-Z][a-z]+\.\), (?:[A-Z][a-z]+\.? )?(\d{1,2}) \([A-Z][a-z]+\.\)", part):
            month = next((i for i, n in enumerate(MONTHS, 1) if n.startswith(m[:3])), None)
            if month:
                out.append(f"{year}-{month:02d}-{int(d):02d}")
    return _some(out, "Bank of Japan")


def boj_rate(page: str) -> float:
    m = re.search(r"overnight call rate to remain at around (-?[\d.]+) percent", plain(page))
    if not m:
        raise ValueError("no guideline rate on the Bank of Japan's page: has the wording changed?")
    return float(m[1])


def rbi_link(page: str) -> str:
    """The newest resolution of the Monetary Policy Committee on the RBI's policy page."""
    m = re.search(r"(?is)Resolution of the Monetary Policy Committee.{0,300}?prid=(\d+)", page)
    if not m:
        raise ValueError("no resolution on the RBI's policy page: has it changed?")
    return RBI_RELEASE.format(prid=m[1])


def rbi(resolution: str) -> dict:
    """{"day": of this decision, "rate": repo rate, "next": day of the next decision}. Every resolution names the next meeting."""
    text = plain(resolution)
    def last_day(pattern: str) -> str | None:
        m = re.search(pattern + r"\s*([A-Z][a-z]+) (\d{1,2})(?:,? \d{1,2})?(?:,? ?(?:to|and|-|–) ?(?:([A-Z][a-z]+) )?(\d{1,2}))?,? (20\d\d)", text)
        month = (m[3] or m[1]) if m else None
        return f"{m[5]}-{MONTHS.index(month) + 1:02d}-{int(m[4] or m[2]):02d}" if month in MONTHS else None
    rate = re.search(r"repo rate[^.]{0,120}?(?:\bto\b|\bat\b|unchanged at) (\d{1,2}\.\d\d) per cent", text)
    out = {"day": last_day(r"Resolution of the Monetary Policy Committee(?: \(MPC\))?,?"), "rate": float(rate[1]) if rate else None,
           "next": last_day(r"next meeting of the MPC is scheduled (?:for|from|during|on)")}
    if not (out["next"] and out["rate"]):
        raise ValueError("the RBI's resolution names no rate or no next meeting: has the wording changed?")
    return out


def rbi_market(page: str) -> dict:
    """The RBI's front page: repo rate, rupees for a dollar, the yield of the government bond nearest to ten years."""
    text = plain(page)
    repo, inr = re.search(r"Policy Repo Rate : ([\d.]+)%", text), re.search(r"INR / 1 USD : ([\d.]+)", text)
    bonds = [(int(y), float(v)) for y, v in re.findall(r"[\d.]+% GS (20\d\d) : ([\d.]+)%", text)]
    when = re.search(r"as on ([A-Z][a-z]+ \d{1,2}, 20\d\d)", text)
    if not (repo and inr and bonds):
        raise ValueError("no rates on the RBI's front page: has it changed?")
    this = int(when[1][-4:]) if when else date.today().year
    year, yield_ = min(bonds, key=lambda b: abs(b[0] - this - 10))
    return {"repo": float(repo[1]), "usd_inr": float(inr[1]), "bond": {"due": year, "yield": yield_}, "as_on": when[1] if when else None}


# ---------------------------------------------------------------- India's figures

def india_days(today: str, months: int = 14) -> dict[str, list[str]]:
    """The statistics ministry's fixed days: prices on the 12th, industry on the 28th, growth on the last weekday of February, May, August and
    November; a weekend moves a day to the next Monday. That is what its calendar shows for every month of 2026 but the change of base year in June."""
    def weekday(d: date) -> str:
        return (d + timedelta(days=max(0, 7 - d.weekday()) if d.weekday() > 4 else 0)).isoformat()
    y, m, out = int(today[:4]), int(today[5:7]), {"in_cpi": [], "in_iip": [], "in_gdp": []}
    for k in range(-1, months):
        yy, mm = y + (m - 1 + k) // 12, (m - 1 + k) % 12 + 1
        out["in_cpi"].append(weekday(date(yy, mm, 12)))
        out["in_iip"].append(weekday(date(yy, mm, 28)))
        if mm in (2, 5, 8, 11):
            last = date(yy, mm, monthrange(yy, mm)[1])
            out["in_gdp"].append((last - timedelta(days=max(0, last.weekday() - 4))).isoformat())
    return out


def _rows(text: str) -> list[dict]:
    d = json.loads(text)
    if d.get("error") or not isinstance(d.get("data"), list):
        raise ValueError(f"MoSPI: {str(d.get('error') or d.get('msg'))[:120]}")
    return d["data"]


def india_url(group: str, day: str) -> str:
    """The question for the figure that is due on `day`."""
    first = date.fromisoformat(day).replace(day=1) - timedelta(days=1)
    if group == "in_cpi":
        return f"{MOSPI}cpi/getCPIData?base_year=2024&year={first.year}&month_code={first.month}&limit=10"
    if group == "in_iip":
        return f"{MOSPI}iip/getIIPMonthly?base_year=2022-23&year={first.year}&month_code={first.month}&type=General&limit=10"
    return f"{MOSPI}nas/getNASData?base_year=2022-23&series=Current&frequency_code=Quarterly&indicator_code=22&limit=60"


def india_figure(group: str, day: str, text: str) -> dict[str, str]:
    """{} while the month or quarter that is due is not out."""
    first, rows = date.fromisoformat(day).replace(day=1) - timedelta(days=1), _rows(text)
    pct = lambda v: f"{float(v):.1f}%"  # noqa: E731
    if group == "in_gdp":
        year, quarter = {2: (first.year - 1, "Q3"), 5: (first.year - 1, "Q4"), 8: (first.year, "Q1"), 11: (first.year, "Q2")}[int(day[5:7])]
        want = f"{year}-{(year + 1) % 100:02d}"
        got = next((r["constant_price"] for r in rows if r.get("year") == want and r.get("quarter") == quarter and r.get("constant_price")), None)
        return {"India GDP y/y": pct(got)} if got else {}
    rows = [r for r in rows if str(r.get("year")) == str(first.year) and r.get("month") == MONTHS[first.month - 1]]
    if group == "in_cpi":
        got = next((r["inflation"] for r in rows if r.get("sector") == "Combined" and r.get("division") == "CPI (General)" and r.get("state") == "All India" and not r.get("group")), None)
        return {"India CPI y/y": pct(got)} if got else {}
    got = next((r["growth_rate"] for r in rows if r.get("type") == "General"), None)
    return {"India Industrial Production y/y": pct(got)} if got else {}
