"""The releases A006 follows: where the clock stands, what the weekly list calls them, and how long they were measured to move prices."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

NY, INDIA = "America/New_York", "Asia/Kolkata"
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
    # market -> how many times its ordinary range, only where a test showed it: crypto = Bitcoin and forex = euro in the first 30 minutes,
    # us_stocks = S&P 500 and gold in the hour of the release. India's Nifty was tested and nothing was shown.
    moves: dict[str, float] = field(default_factory=dict)
    lag: int = 1                          # the figures are for this many months before the month of the release
    marks: tuple[str, ...] = field(default=())  # names in the weekly list that show the release is due but carry no figure


GROUPS: dict[str, Group] = {
    "fomc": Group("US", "Fed interest rate decision", NY, "14:00", ("Federal Funds Rate",), quiet_after=120, moves={"crypto": 2.9, "us_stocks": 3.1, "forex": 3.2}, marks=("FOMC Statement",)),
    "cpi": Group("US", "US consumer prices (CPI)", NY, "08:30", ("Core CPI m/m", "CPI m/m", "CPI y/y"), quiet_after=60, moves={"crypto": 2.1, "us_stocks": 3.0, "forex": 3.0, "gold": 1.9}),
    "jobs": Group("US", "US jobs report", NY, "08:30", ("Non-Farm Employment Change", "Unemployment Rate", "Average Hourly Earnings m/m"), quiet_after=30, moves={"crypto": 2.2, "us_stocks": 3.0, "forex": 3.1, "gold": 2.8}),
    "pce": Group("US", "US PCE prices, the Fed's own measure", NY, "08:30", ("Core PCE Price Index m/m",), quiet_after=30, moves={"crypto": 1.7, "forex": 1.4}),
    "ppi": Group("US", "US producer prices (PPI)", NY, "08:30", ("Core PPI m/m", "PPI m/m"), quiet_after=30, moves={"crypto": 1.5, "us_stocks": 1.8, "forex": 1.4}),
    "gdp": Group("US", "US economic growth (GDP)", NY, "08:30", ("Advance GDP q/q", "Prelim GDP q/q", "Final GDP q/q"), moves={"forex": 1.8}),
    "retail": Group("US", "US retail sales", NY, "08:30", ("Retail Sales m/m", "Core Retail Sales m/m"), moves={"forex": 1.5}),
    "jolts": Group("US", "US job openings (JOLTS)", NY, "10:00", ("JOLTS Job Openings",), lag=2, moves={"forex": 1.2}),
    "ism": Group("US", "US business surveys (ISM)", NY, "10:00", ("ISM Manufacturing PMI", "ISM Services PMI"), moves={"us_stocks": 1.4, "forex": 1.5, "gold": 1.4}),
    "claims": Group("US", "US weekly jobless claims", NY, "08:30", ("Unemployment Claims",)),
    "minutes": Group("US", "Fed meeting minutes", NY, "14:00", moves={"forex": 1.7}, marks=("FOMC Meeting Minutes",)),
    "ecb": Group("EU", "ECB interest rate decision", "Europe/Berlin", "14:15", ("Main Refinancing Rate",), "EUR", marks=("Monetary Policy Statement",)),
    "boe": Group("UK", "Bank of England rate decision", "Europe/London", "12:00", ("Official Bank Rate",), "GBP", marks=("Monetary Policy Summary",)),
    "boj": Group("Japan", "Bank of Japan rate decision", "Asia/Tokyo", None, ("BOJ Policy Rate",), "JPY", marks=("Monetary Policy Statement",)),
    "rbi": Group("India", "RBI interest rate decision", INDIA, "10:00", ("RBI Repo Rate",), "INR"),
    "in_cpi": Group("India", "India consumer prices (CPI)", INDIA, "16:00", ("India CPI y/y",), "INR"),
    "in_iip": Group("India", "India industrial production (IIP)", INDIA, "16:00", ("India Industrial Production y/y",), "INR"),
    "in_gdp": Group("India", "India economic growth (GDP)", INDIA, "16:00", ("India GDP y/y",), "INR"),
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
