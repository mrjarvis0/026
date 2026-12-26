"""The releases A006 follows: where the clock stands, what the weekly list calls them, and how long they were measured to move prices."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

NY = "America/New_York"
QUIET_BEFORE = 30  # minutes; rule R11 (docs/rules/10-risk-and-exit.md)


@dataclass(frozen=True)
class Group:
    country: str
    title: str
    zone: str
    clock: str | None                     # None: the publisher names no fixed time
    feed: tuple[str, ...] = ()            # figures as the weekly list names them, the leading one first
    currency: str = "USD"
    quiet_after: int | None = None        # minutes; only for releases shown to move Bitcoin (research/macro/REPORT.md)
    move: float | None = None             # Bitcoin's range in the first 30 minutes against the same minutes of ordinary days
    lag: int = 1                          # the figures are for this many months before the month of the release
    marks: tuple[str, ...] = field(default=())  # names in the weekly list that show the release is due but carry no figure


GROUPS: dict[str, Group] = {
    "fomc": Group("US", "Fed interest rate decision", NY, "14:00", ("Federal Funds Rate",), quiet_after=120, move=2.9, marks=("FOMC Statement",)),
    "cpi": Group("US", "US consumer prices (CPI)", NY, "08:30", ("Core CPI m/m", "CPI m/m", "CPI y/y"), quiet_after=60, move=2.1),
    "jobs": Group("US", "US jobs report", NY, "08:30", ("Non-Farm Employment Change", "Unemployment Rate", "Average Hourly Earnings m/m"), quiet_after=30, move=2.2),
    "pce": Group("US", "US PCE prices, the Fed's own measure", NY, "08:30", ("Core PCE Price Index m/m",), quiet_after=30, move=1.7),
    "ppi": Group("US", "US producer prices (PPI)", NY, "08:30", ("Core PPI m/m", "PPI m/m"), quiet_after=30, move=1.5),
    "gdp": Group("US", "US economic growth (GDP)", NY, "08:30", ("Advance GDP q/q", "Prelim GDP q/q", "Final GDP q/q")),
    "retail": Group("US", "US retail sales", NY, "08:30", ("Retail Sales m/m", "Core Retail Sales m/m")),
    "jolts": Group("US", "US job openings (JOLTS)", NY, "10:00", ("JOLTS Job Openings",), lag=2),
    "ism": Group("US", "US business surveys (ISM)", NY, "10:00", ("ISM Manufacturing PMI", "ISM Services PMI")),
    "claims": Group("US", "US weekly jobless claims", NY, "08:30", ("Unemployment Claims",)),
    "minutes": Group("US", "Fed meeting minutes", NY, "14:00", marks=("FOMC Meeting Minutes",)),
    "ecb": Group("EU", "ECB interest rate decision", "Europe/Berlin", "14:15", ("Main Refinancing Rate",), "EUR", marks=("Monetary Policy Statement",)),
    "boe": Group("UK", "Bank of England rate decision", "Europe/London", "12:00", ("Official Bank Rate",), "GBP", marks=("Monetary Policy Summary",)),
    "boj": Group("Japan", "Bank of Japan rate decision", "Asia/Tokyo", None, ("BOJ Policy Rate",), "JPY", marks=("Monetary Policy Statement",)),
    "rbi": Group("India", "RBI interest rate decision", "Asia/Kolkata", "10:00", currency="INR"),
}
BY_NAME = {(g.currency, n): k for k, g in GROUPS.items() for n in g.feed + g.marks}


def at(group: str, day: str) -> datetime:
    """The release on that day of the publisher, in UTC; the zone knows summer time. Without a fixed time: noon there."""
    g = GROUPS[group]
    return datetime.fromisoformat(f"{day}T{g.clock or '12:00'}").replace(tzinfo=ZoneInfo(g.zone)).astimezone(timezone.utc)


def day_of(group: str, moment: datetime) -> str:
    return moment.astimezone(ZoneInfo(GROUPS[group].zone)).date().isoformat()


def quiet(group: str, moment: datetime) -> list[str] | None:
    after = GROUPS[group].quiet_after if group in GROUPS else None
    return [(moment - timedelta(minutes=QUIET_BEFORE)).isoformat(), (moment + timedelta(minutes=after)).isoformat()] if after else None


def month_of(group: str, day: str) -> str:
    """The month the figures of a release on `day` are for, YYYY-MM."""
    y, m = int(day[:4]), int(day[5:7]) - GROUPS[group].lag
    return f"{y - 1}-{m + 12:02d}" if m < 1 else f"{y}-{m:02d}"
