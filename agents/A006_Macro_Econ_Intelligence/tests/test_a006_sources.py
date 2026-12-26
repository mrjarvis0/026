"""The readers against pages saved on 2026-12-26, and against pages that say something else."""
import json
from pathlib import Path

import pytest

from agents.A006_Macro_Econ_Intelligence import groups as g, sources as s

F = Path(__file__).parent / "fixtures"
page = lambda n: (F / n).read_text(encoding="utf-8")  # noqa: E731


def test_fed_days_leave_out_the_strategy_meeting_and_the_note_on_2028():
    d = s.fed_dates(page("fomc.html"), 2026)
    assert [x for x in d["fomc"] if x > "2026-12"] == ["2026-12-09", "2027-01-27", "2027-03-17", "2027-04-28", "2027-06-09", "2027-07-28", "2027-09-15", "2027-11-17"]
    assert len([x for x in d["fomc"] if x[:4] == "2026"]) == 8 and "2026-11-18" in d["minutes"]   # the Fed's own list has the minutes on that day


def test_a_page_without_meetings_is_an_error_not_an_empty_calendar():
    with pytest.raises(ValueError):
        s.fed_dates("<p>2027 FOMC Meetings to be announced</p>", 2027)
    with pytest.raises(ValueError):
        s.week("[]")
    with pytest.raises(ValueError):
        s.statement("<p>The Committee decided to wait.</p>")
    with pytest.raises(ValueError):
        s.bls('{"status": "REQUEST_NOT_PROCESSED", "message": ["daily threshold"]}')


def test_a_meeting_over_two_months_ends_in_the_second():
    text = "2028 FOMC Meetings " + " ".join(f"{m} 1-2" for m in ("January", "March", "May", "June", "July")) + " October/November 31-1* "
    assert s.fed_dates(text, 2028)["fomc"][-1] == "2028-11-01"


def test_the_weekly_list_keeps_what_we_follow_and_knows_its_week():
    w = s.week(page("week.json"))
    assert (w["first"], w["last"]) == ("2026-12-20", "2026-12-26")
    assert {r["group"] for r in w["rows"]} == {"pce", "gdp", "claims", None}
    assert not any("Speaks" in r["name"] for r in w["rows"])
    pce = next(r for r in w["rows"] if r["group"] == "pce")
    assert (pce["forecast"], pce["previous"]) == ("0.2%", "0.3%")


def test_figures_from_the_bls_series():
    b = s.bls(page("bls.json"))
    assert s.bls_figures("cpi", b, "2026-11") == {"Core CPI m/m": "0.2%", "CPI m/m": "-0.1%", "CPI y/y": "3.7%"}
    assert s.bls_figures("jobs", b, "2026-11") == {"Non-Farm Employment Change": "-6K", "Unemployment Rate": "4.0%", "Average Hourly Earnings m/m": "0.2%"}
    assert s.bls_figures("jolts", b, "2026-10") == {"JOLTS Job Openings": "7.74M"}
    assert s.bls_figures("cpi", b, "2026-12") == {}, "a month that is not out has no figure, never last month's"
    assert s.bls_figures("cpi", {"CUSR0000SA0": {"2026-10": 100.0, "2026-11": 99.99}}, "2026-11") == {"CPI m/m": "0.0%"}


def test_results_from_the_publishers_own_words():
    bea = s.news(page("bea_rss.xml"))
    assert s.gdp(bea, "2026-12-23") == {"Final GDP q/q": "4.3%"} and s.gdp(bea, "2026-12-02") == {}, "county figures are not the nation's"
    assert s.pce_link(bea, "2026-12-23").startswith("https://www.bea.gov/news/2026/")
    assert s.pce(page("pce.html")) == {"Core PCE Price Index m/m": "0.2%"}
    assert s.retail(s.news(page("census.xml")), "2026-12-16") == {"Retail Sales m/m": "0.0%"}
    assert s.statement(page("statement.html")) == {"Federal Funds Rate": "4.25%"}


@pytest.mark.parametrize("said, rate", [
    ("decided to maintain the target range for the federal funds rate at 5-1/4 to 5-1/2 percent.", "5.50%"),
    ("decided to lower the target range for the federal funds rate by 1/4 percentage point, to 3-1/2 to 3-3/4 percent.", "3.75%"),
    ("decided to lower the target range for the federal funds rate to 0 to 1/4 percent.", "0.25%")])
def test_the_fed_says_it_in_several_ways(said, rate):
    assert s.statement(f"<p>The Committee {said}</p>") == {"Federal Funds Rate": rate}


def test_only_listed_hosts_over_https():
    for url in ("http://www.federalreserve.gov/x", "https://evil.example/x", "https://www.federalreserve.gov.evil.example/", "file:///c:/x"):
        with pytest.raises(ValueError, match="refused"):
            s.get(url)


def test_a_line_that_breaks_once_is_asked_again_a_refusal_is_not(monkeypatch):
    import io
    import urllib.error
    calls = []

    class Opener:
        def open(self, req, timeout):
            calls.append(req.full_url)
            if "refused" in req.full_url:
                raise urllib.error.HTTPError(req.full_url, 403, "no", {}, None)
            if len(calls) == 1:
                raise ConnectionResetError("reset")
            return io.BytesIO(b"fine")
    monkeypatch.setattr(s.urllib.request, "build_opener", lambda *a: Opener())
    monkeypatch.setattr(s.time, "sleep", lambda x: None)
    assert s.get("https://www.bea.gov/x") == "fine" and len(calls) == 2
    calls.clear()
    with pytest.raises(urllib.error.HTTPError):
        s.get("https://www.bea.gov/refused")
    assert len(calls) == 1


def test_numbers():
    assert s.number("228K") == (228.0, "K") and s.number("-0.1%") == (-.1, "%") and s.number("7.74M") == (7.74, "M")
    assert s.number("") is None and s.number(None) is None and s.number("5.25-5.50%") is None


def test_the_typed_schedule_is_plausible():
    from datetime import date
    lists = s.schedule()
    for k, o in lists.items():
        assert o["url"].startswith("https://") and o["days"] == sorted(set(o["days"])) and k in g.GROUPS
        assert all(date.fromisoformat(d).weekday() < 5 for d in o["days"]), k
    assert all(date.fromisoformat(d).weekday() == 4 for d in lists["jobs"]["days"]), "US jobs reports come on Fridays"
    assert all(len(lists[k]["days"]) == 12 for k in ("cpi", "jobs", "ppi", "retail"))


def test_the_clock_follows_each_countrys_summer_time():
    at = lambda k, d: g.at(k, d).strftime("%H:%M")  # noqa: E731
    assert (at("cpi", "2027-01-13"), at("cpi", "2027-07-14")) == ("13:30", "12:30")
    assert (at("fomc", "2027-03-17"), at("rbi", "2027-02-05"), at("ecb", "2027-03-18")) == ("18:00", "04:30", "13:15")
    assert g.month_of("cpi", "2027-01-13") == "2026-12" and g.month_of("jolts", "2027-01-05") == "2026-11"
