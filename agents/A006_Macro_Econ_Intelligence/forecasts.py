"""What others expect, so that the calendar does not hang on one unofficial list.

1. Forex Factory's weekly list (sources.week): the banks' average, this week only. Best measured (research/macro: misses core CPI by 0.12 on average).
2. Kalshi, a regulated US exchange where people put money on the figure: weeks ahead, open data. Its misses are recorded here from now on.
3. The Cleveland Fed's nowcast: official, daily, prices only. Misses core CPI by 0.15.
A higher one is used while it answers; the others are kept beside it."""
from __future__ import annotations

import json
import re

from agents.A006_Macro_Econ_Intelligence.groups import GROUPS, month_of
from agents.A006_Macro_Econ_Intelligence.sources import MONTHS, plain

FF, KALSHI, NOWCAST = "Forex Factory", "Kalshi", "Cleveland Fed"
ORDER = (FF, KALSHI, NOWCAST)
KALSHI_URL = "https://api.elections.kalshi.com/trade-api/v2/markets?event_ticker={event}&limit=100"
NOWCAST_URL = "https://www.clevelandfed.org/indicators-and-data/inflation-nowcasting"
SERIES = {"cpi": {"KXCPICORE": "Core CPI m/m", "KXCPI": "CPI m/m", "KXCPIYOY": "CPI y/y"}, "jobs": {"KXPAYROLLS": "Non-Farm Employment Change", "KXU3": "Unemployment Rate"},
          "pce": {"KXPCECORE": "Core PCE Price Index m/m"}, "fomc": {"KXFED": "Federal Funds Rate"}}
MAX_SPREAD = 0.15    # wider than that, nobody really trades the question


def tickers(group: str, day: str) -> dict[str, str]:
    """event ticker -> figure. Prices and jobs are named after the month they are for, the Fed after the month of the meeting."""
    if group == "gdp":      # traded for the first estimate of a quarter, named after its day
        return {f"KXGDP-{day[2:4]}{MONTHS[int(day[5:7]) - 1][:3].upper()}{day[8:]}": "Advance GDP q/q"} if int(day[5:7]) % 3 == 1 else {}
    when = day[:7] if group == "fomc" else month_of(group, day)
    return {f"{s}-{when[2:4]}{MONTHS[int(when[5:7]) - 1][:3].upper()}": name for s, name in SERIES.get(group, {}).items()}


def _chance(m: dict) -> float | None:
    try:
        bid, ask, last = (float(m.get(k) or 0) for k in ("yes_bid_dollars", "yes_ask_dollars", "last_price_dollars"))
        if float(m.get("volume_fp") or 0) <= 0:
            return None
    except (TypeError, ValueError):
        return None
    return (bid + ask) / 2 if 0 < ask <= 1 and ask - bid <= MAX_SPREAD else last or None


def middle(text: str, figure: str) -> str | None:
    """The figure in the middle of what is traded: as likely to be passed as not. None when the questions do not reach round it."""
    rows = sorted((float(m["floor_strike"]), p) for m in json.loads(text)["markets"] if m.get("strike_type") == "greater" and m.get("floor_strike") is not None and (p := _chance(m)) is not None)
    for (low, p), (high, q) in zip(rows, rows[1:]):
        if p >= 0.5 > q:
            line = low + (p - 0.5) / (p - q) * (high - low)
            if figure == "Non-Farm Employment Change":      # questions far apart: a straight line between the two
                return f"{line / 1000:.0f}K"
            if figure == "Advance GDP q/q":
                return f"{line:.1f}%"
            return f"{high:.2f}%" if figure == "Federal Funds Rate" else f"{high:.1f}%"   # "above 0.1" likely and "above 0.2" not: 0.2
    return None


def nowcast(page: str) -> dict[str, dict[str, str]]:
    """month -> figure -> value, from the two tables of the Cleveland Fed's page."""
    text, out = plain(page), {}
    for head, names in (("month-over-month", ("CPI m/m", "Core CPI m/m", None, "Core PCE Price Index m/m")), ("year-over-year", ("CPI y/y", None, None, None))):
        m = re.search(rf"Inflation, {head} percent change Month CPI Core CPI PCE Core PCE Updated (.*?)Note:", text)
        if not m:
            raise ValueError("no nowcast table on the Cleveland Fed's page: has it changed?")
        for month, year, values in re.findall(r"(%s) (20\d\d) ((?:-?\d+\.\d+ ?){4})" % "|".join(MONTHS), m[1]):   # a row with a blank is already published
            key = f"{year}-{MONTHS.index(month) + 1:02d}"
            for name, v in zip(names, values.split()):
                if name:
                    out.setdefault(key, {})[name] = f"{float(v) + 0.0:.1f}%"
    return out


def attach(events: list[dict], kalshi: dict[str, dict[str, str]], now_cast: dict[str, dict[str, str]], now_iso: str) -> None:
    """Every expectation beside its figure, for releases that are not out yet; `forecast` is the best source that answers."""
    for e in events:
        if e["at"] <= now_iso:
            continue
        names = GROUPS[e["group"]].feed if e["group"] in GROUPS else ()
        cast = now_cast.get(month_of(e["group"], e["day"]), {}) if e["group"] in ("cpi", "pce") else {}
        others = {KALSHI: kalshi.get(e["id"], {}), NOWCAST: {n: v for n, v in cast.items() if n in names}}
        for name in {n for o in others.values() for n in o} | set(e["figures"]):
            f = e["figures"].setdefault(name, {"forecast": None, "previous": None, "actual": None})
            known = {FF: f["forecast"] if f.get("forecast_from", FF) == FF else None, **{who: o.get(name) for who, o in others.items()}}
            known = {who: v for who, v in known.items() if v}
            f["expected"] = known
            best = next((who for who in ORDER if who in known), None)
            f.update(forecast=known.get(best), forecast_from=best, forecast_read_at=f.get("forecast_read_at") if best == FF else now_iso if best else None)
