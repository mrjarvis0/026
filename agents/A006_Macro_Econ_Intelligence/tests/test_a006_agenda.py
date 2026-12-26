"""The calendar over time: forecasts are frozen, moved dates are noticed, a dead source is said so. No network."""
import json
import re
from datetime import datetime, timezone
from pathlib import Path

import pytest

from agents.A006_Macro_Econ_Intelligence import agenda as a, cli, forecasts as fc, sources as s, world as w

F = Path(__file__).parent / "fixtures"
page = lambda n: (F / n).read_text(encoding="utf-8")  # noqa: E731
t = lambda text: datetime.fromisoformat(text).replace(tzinfo=timezone.utc).timestamp()  # noqa: E731


def static(url):
    """The publishers' pages as they stood on 2026-12-26."""
    for part, name in (("/i-dec26.html", "nyfed_dec26.html"), ("/i-jan27.html", "nyfed_jan27.html"), ("prid=64116", "rbi_resolution.html")):
        if part in url:
            return page(name)
    if "/research/calendars/i-" in url:       # a month the New York Fed has not filled yet
        m = re.search(r"i-([a-z]{3})(\d\d)", url)
        return f"<h2>{next(n for n in s.MONTHS if n.lower().startswith(m[1]))} 20{m[2]}</h2>"
    if url.startswith("https://api.elections.kalshi.com/"):
        return json.dumps(json.loads(page("kalshi.json")).get(re.search(r"event_ticker=([^&]+)", url)[1], {"markets": []}))
    if url.startswith(w.MOSPI):
        return json.dumps({"data": []})
    raise KeyError(url)


class Web:
    """The publishers, as a table of pages; every question is counted."""

    def __init__(self, **pages):
        self.pages = {s.FED_DATES: page("fomc.html"), s.BEA_DATES: page("bea_dates.json"), s.WEEK: page("week.json"), s.BEA_NEWS: page("bea_rss.xml"),
                      s.FED_NEWS: page("fed_rss.xml"), s.CENSUS: page("census.xml"), s.BLS: page("bls.json"), s.COPY: page("copy.csv"),
                      w.ECB_DATES: page("ecb.html"), w.BOE_DATES: page("boe.html"), w.BOJ_DATES: page("boj.html"), w.RBI_POLICY: page("rbi_policy.html"),
                      fc.NOWCAST_URL: page("nowcast.html"),
                      "https://www.bea.gov/news/2026/personal-income-and-outlays-november-2026": page("pce.html"),
                      "https://www.federalreserve.gov/newsevents/pressreleases/monetary20261209a.htm": page("statement.html"), **pages}
        self.asked = []

    def __call__(self, url, body=None):
        self.asked.append(url)
        got = self.pages[url] if url in self.pages else static(url)
        if isinstance(got, Exception):
            raise got
        return got


def week(*rows, days=("2027-01-10", "2027-01-16")):
    return json.dumps([{"title": "Bank Holiday", "country": "USD", "date": d + "T08:00:00-05:00", "impact": "Holiday", "forecast": "", "previous": ""} for d in days]
                      + [{"title": n, "country": "USD", "date": at, "impact": "High", "forecast": fc, "previous": "0.1%"} for n, at, fc in rows])


CPI = ("Core CPI m/m", "2027-01-13T08:30:00-05:00", "0.3%")


def get(path, key):
    return next((e for e in a.load(path)["events"] if e["id"] == key), None)


@pytest.fixture
def path(tmp_path):
    return tmp_path / "calendar.json"


def test_first_look_reads_dates_forecasts_and_what_is_already_out(path):
    web = Web()
    r = a.poll(path, t("2026-12-24T10:00"), web)
    assert not r["failed"]
    pce = get(path, "pce:2026-12-23")["figures"]["Core PCE Price Index m/m"]
    assert (pce["actual"], pce["forecast"], pce["surprise"]) == ("0.2%", "0.2%", 0.0) and pce["result_from"].startswith("https://www.bea.gov/")
    cpi = get(path, "cpi:2027-01-13")
    assert cpi["at"] == "2027-01-13T13:30:00+00:00" and cpi["quiet"] == ["2027-01-13T13:00:00+00:00", "2027-01-13T14:30:00+00:00"]
    assert get(path, "gdp:2027-01-28")["quiet"] is None, "GDP was not shown to move Bitcoin"
    assert get(path, "boj:2027-01-22")["timed"] is False


def test_a_look_soon_after_asks_nobody(path):
    a.poll(path, t("2026-12-26T10:00"), Web())
    web = Web()
    a.poll(path, t("2026-12-26T10:10"), web)
    assert web.asked == []
    a.poll(path, t("2026-12-26T11:01"), web)
    assert web.asked == [s.WEEK]


def test_the_forecast_is_frozen_once_the_figure_is_out(path):
    a.poll(path, t("2027-01-13T10:00"), Web(**{s.WEEK: week(CPI)}))
    later = Web(**{s.WEEK: week((CPI[0], CPI[1], "0.5%")), s.BLS: json.dumps({"status": "REQUEST_SUCCEEDED", "Results": {"series": [
        {"seriesID": "CUSR0000SA0L1E", "data": [{"year": "2026", "period": "M12", "value": "100.4"}, {"year": "2026", "period": "M11", "value": "100.0"}]}]}})})
    r = a.poll(path, t("2027-01-13T13:32"), later)
    f = get(path, "cpi:2027-01-13")["figures"]["Core CPI m/m"]
    assert (f["forecast"], f["actual"], f["surprise"]) == ("0.3%", "0.4%", .1)
    assert [c["kind"] for c in r["changes"]] == ["result"]
    log = [json.loads(x) for x in (path.parent / "log.jsonl").read_text(encoding="utf-8").splitlines()]
    assert log[-1]["id"] == "cpi:2027-01-13" and log[-1]["logged_at"].startswith("2027-01-13T13:32")


def test_last_months_figure_is_never_taken_for_this_months(path):
    a.poll(path, t("2027-01-13T10:00"), Web(**{s.WEEK: week(CPI)}))
    r = a.poll(path, t("2027-01-13T13:32"), Web(**{s.WEEK: week(CPI)}))   # BLS still ends in November
    assert r == {"changes": [], "failed": [], "alive": True} and get(path, "cpi:2027-01-13")["figures"]["Core CPI m/m"]["actual"] is None


def test_a_missing_result_is_looked_for_less_and_less_and_within_the_daily_limit(path):
    a.poll(path, t("2027-01-13T10:00"), Web(**{s.WEEK: week(CPI)}))
    web, now = Web(**{s.WEEK: week(CPI)}), t("2027-01-13T13:00")
    for _ in range(6 * 24):
        a.poll(path, now, web)
        now += 600
    assert 12 <= web.asked.count(s.BLS) <= a.BLS_PER_DAY


def test_a_moved_release_goes_where_this_weeks_list_has_it(path):
    a.poll(path, t("2027-01-09T10:00"), Web(**{s.WEEK: week()}))
    assert "may have changed" in get(path, "cpi:2027-01-13")["note"]
    r = a.poll(path, t("2027-01-10T10:00"), Web(**{s.WEEK: week((CPI[0], "2027-01-15T08:30:00-05:00", "0.3%"))}))
    assert get(path, "cpi:2027-01-13") is None
    e = get(path, "cpi:2027-01-15")
    assert e["quiet"][0] == "2027-01-15T13:00:00+00:00" and "says 2027-01-13, this week's list 2027-01-15" in e["note"]
    assert {c["kind"] for c in r["changes"]} == {"date_dropped", "date_added"}


def test_the_fed_drops_a_meeting_and_the_calendar_says_so(path):
    a.poll(path, t("2026-12-26T10:00"), Web())
    was = page("fomc.html")
    i = was.index("2027 FOMC")
    now = was[:i] + re.sub(r"November(?=.{0,200}?16-17)", "Cancelled", was[i:], count=1, flags=re.S)
    r = a.poll(path, t("2026-12-27T10:00"), Web(**{s.FED_DATES: now}))
    assert ("date_dropped", "fomc:2027-11-17") in {(c["kind"], c["id"]) for c in r["changes"]}


def test_a_dead_source_is_named_and_the_known_dates_stay(path):
    a.poll(path, t("2026-12-26T10:00"), Web())
    before = {e["id"] for e in a.load(path)["events"]}
    dead = Web(**{s.FED_DATES: OSError("no line"), s.BEA_DATES: OSError("no line"), s.WEEK: ValueError("changed")})
    r = a.poll(path, t("2026-12-28T10:00"), dead)
    assert len(r["failed"]) == 3 and r["alive"] and before <= {e["id"] for e in a.load(path)["events"]} | {"other:CAD:GDP m/m:2026-12-23"}
    assert "no line" in a.load(path)["sources"]["fed"]["error"]
    n = len(dead.asked)
    a.poll(path, t("2026-12-28T10:05"), dead)
    assert len(dead.asked) == n, "a refused question is not repeated within a quarter of an hour"


def test_a_release_that_just_passed_is_kept_when_its_list_moves_on(path):
    a.poll(path, t("2027-01-16T10:00"), Web(**{s.WEEK: week(("Unemployment Claims", "2027-01-16T08:30:00-05:00", "200K"))}))
    a.poll(path, t("2027-01-16T14:31"), Web(**{s.WEEK: week(days=("2027-01-17", "2027-01-23"))}))   # an hour later the list is next week's
    assert get(path, "claims:2027-01-16")["figures"]["Unemployment Claims"]["forecast"] == "200K"


def test_a_torn_file_starts_again(path):
    path.write_text('{"schema": 1, "events"', encoding="utf-8")
    assert not a.poll(path, t("2026-12-26T10:00"), Web())["failed"] and get(path, "fomc:2027-01-27")


def test_the_command_line_shows_the_calendar(path, monkeypatch, capsys):
    a.poll(path, t("2026-12-26T10:00"), Web())
    real = a.load
    monkeypatch.setattr(a, "load", lambda p=path: real(p))
    monkeypatch.setattr(cli.context, "FILE", path.with_name("context.json"))
    monkeypatch.setattr(cli.time, "time", lambda: t("2026-12-26T10:05"))
    assert cli.main(["calendar", "--days", "30"]) == 0 and "* US consumer prices (CPI) [crypto, us_stocks, forex, gold]" in capsys.readouterr().out
    assert cli.main(["doctor"]) == 1 and "no rates and yields yet" in capsys.readouterr().out
    path.with_name("context.json").write_text('{"schema": 1, "parts": {"fed": {"error": null}}}', encoding="utf-8")
    assert cli.main(["doctor"]) == 0 and "none from the typed list" in capsys.readouterr().out
    monkeypatch.setattr(cli.time, "time", lambda: t("2027-12-01T10:00"))
    assert cli.main(["doctor"]) == 1 and "no newer dates found: " in capsys.readouterr().out


def test_nothing_answers_means_not_alive(path):
    def dead(url, body=None):
        raise OSError("no line")
    r = a.poll(path, t("2026-12-26T10:00"), dead)
    assert r["alive"] is False and len(r["failed"]) >= len(a.DATES)
    assert get(path, "cpi:2027-01-13")["source"] == "the typed list", "the last resort still knows the big days"


# ---------------------------------------------------------------- dates nobody has to type

def test_a_surer_list_replaces_the_month_and_the_difference_is_noted():
    got = a.combine([("typed", {"cpi": ["2027-01-13", "2027-02-11"]}, False), ("copy", {"cpi": ["2027-01-13", "2027-02-11", "2028-01-12"]}, True),
                     ("New York Fed", {"cpi": ["2027-02-19"]}, False)])["cpi"]
    assert got == {"2027-01-13": ("copy", None), "2028-01-12": ("copy", None),
                   "2027-02-19": ("New York Fed", "date changed: New York Fed says 2027-02-19, copy said 2027-02-11")}


def test_a_whole_list_that_leaves_a_month_out_means_it_is_off():
    layers = [("typed", {"ecb": ["2027-02-04", "2027-03-18", "2027-04-29", "2029-01-01"]}, False), ("ECB", {"ecb": ["2027-02-04", "2027-04-29"]}, True)]
    assert sorted(a.combine(layers)["ecb"]) == ["2027-02-04", "2027-04-29", "2029-01-01"], "March is off; 2029 is outside what the list speaks of"


def test_next_years_dates_come_by_themselves(path):
    """What had to be typed every October: a schedule file that ends in 2027, and a copy that has grown by a year."""
    more = page("copy.csv") + "".join(f"bls,CPI (Consumer Price Index),2028-{m:02d}-12T13:30:00Z,x\n" for m in range(1, 7))
    a.poll(path, t("2027-10-20T10:00"), Web(**{s.COPY: more, s.WEEK: week(days=("2027-10-18",))}))
    assert get(path, "cpi:2028-03-12") and a.load(path)["ends"]["cpi"] == "2028-06-12"


def test_every_date_has_its_publisher(path):
    a.poll(path, t("2026-12-26T10:00"), Web())
    src = {e["group"]: e["source"] for e in a.load(path)["events"] if e["day"] > "2026-12-26"}
    assert src["fomc"] == "Federal Reserve" and src["ecb"] == "ECB" and src["boe"] == "Bank of England" and src["boj"] == "Bank of Japan"
    assert src["rbi"] == "Reserve Bank of India" and src["pce"] == "BEA" and "copy" in src["cpi"]
    assert get(path, "jobs:2026-12-04")["source"] == "New York Fed" and "typed" not in " ".join(src.values())


# ---------------------------------------------------------------- the minutes after a release

class Clock:
    def __init__(self, now):
        self.now, self.naps = now, []

    def time(self):
        return self.now

    def sleep(self, seconds):
        self.naps.append(seconds)
        self.now += seconds


JOBS = json.dumps({"status": "REQUEST_SUCCEEDED", "Results": {"series": [
    {"seriesID": "CES0000000001", "data": [{"year": "2026", "period": "M12", "value": "159300"}, {"year": "2026", "period": "M11", "value": "159209"}]},
    {"seriesID": "LNS14000000", "data": [{"year": "2026", "period": "M12", "value": "4.1"}]}]}})


def test_rehearsal_of_8_january(path):
    """The run that starts nine minutes before the jobs report waits, and has the result within a minute of BLS putting it out (here 95 s late)."""
    at, c = t("2027-01-08T13:30"), Clock(t("2027-01-08T13:21"))
    web = Web(**{s.WEEK: week(("Non-Farm Employment Change", "2027-01-08T08:30:00-05:00", "70K"), days=("2027-01-03", "2027-01-09"))})

    def world(url, body=None):
        got = web(url, body)
        return JOBS if url == s.BLS and c.now >= at + 95 else got
    looks = list(a.follow(path, world, c.time, c.sleep))
    f = get(path, "jobs:2027-01-08")["figures"]["Non-Farm Employment Change"]
    assert (f["actual"], f["forecast"], f["forecast_from"], f["surprise"]) == ("91K", "70K", "Forex Factory", 21.0)
    assert 95 <= f["seconds_after"] <= 155 and looks[-1]["changes"][0]["kind"] == "result"
    assert c.naps[0] == 9 * 60 + 3, "it sleeps until 3 seconds after the release, without asking anybody"
    assert web.asked.count(s.WEEK) == 1, "in these minutes only results are asked for, no list"


def test_a_result_that_is_there_at_once_is_read_after_3_seconds(path):
    """The operator, 2026-12-26: the first look 3 seconds after the release, not 20."""
    c = Clock(t("2027-01-08T13:21"))
    web = Web(**{s.WEEK: week(days=("2027-01-03", "2027-01-09"))})
    list(a.follow(path, lambda url, body=None: JOBS if url == s.BLS and c.now >= t("2027-01-08T13:30") else web(url, body), c.time, c.sleep))
    assert get(path, "jobs:2027-01-08")["figures"]["Non-Farm Employment Change"]["seconds_after"] == 3


def test_a_result_that_never_comes_ends_the_wait_and_is_looked_for_later(path):
    c = Clock(t("2027-01-08T13:25"))
    web = Web(**{s.WEEK: week(days=("2027-01-03", "2027-01-09"))})
    list(a.follow(path, web, c.time, c.sleep))
    assert c.now == t("2027-01-08T13:30") + a.STAY and web.asked.count(s.BLS) == len(a.TRIES) + 1, "one more: the first look also missed JOLTS of the 5th"
    late = Web(**{s.WEEK: week(days=("2027-01-10", "2027-01-16")), s.BLS: JOBS})
    a.poll(path, t("2027-01-14T06:00"), late)       # the laptop was off for six days
    assert get(path, "jobs:2027-01-08")["figures"]["Non-Farm Employment Change"]["actual"] == "91K"


def test_a_quiet_hour_is_one_look(path):
    c = Clock(t("2026-12-26T10:00"))
    assert len(list(a.follow(path, Web(), c.time, c.sleep))) == 1 and c.naps == []


def test_the_looks_after_a_release_stay_inside_what_bls_allows():
    n, age = 0, 0.0
    while age < a.D:
        age, n = a.next_try(age), n + 1
    assert n <= a.BLS_PER_DAY and a.next_try(0) == 3 and a.next_try(1200) == 1800 and a.next_try(2 * a.H) == 3 * a.H


def test_two_processes_never_look_at_once(path):
    with a.alone(path) as first, a.alone(path) as second:
        assert (first, second) == (True, False)
    with a.alone(path) as again:
        assert again is True


# ---------------------------------------------------------------- more than one forecast

def test_a_traded_forecast_stands_in_until_the_weekly_list_has_one(path):
    a.poll(path, t("2026-12-26T10:00"), Web())
    f = get(path, "cpi:2027-01-13")["figures"]["Core CPI m/m"]
    assert (f["forecast"], f["forecast_from"], f["expected"]) == ("0.2%", "Kalshi", {"Kalshi": "0.2%", "Cleveland Fed": "0.2%"})
    a.poll(path, t("2027-01-10T10:00"), Web(**{s.WEEK: week(CPI)}))
    f = get(path, "cpi:2027-01-13")["figures"]["Core CPI m/m"]
    assert (f["forecast"], f["forecast_from"], f["expected"]["Kalshi"]) == ("0.3%", "Forex Factory", "0.2%")


def test_when_the_unofficial_list_dies_the_others_carry_on(path):
    a.poll(path, t("2027-01-10T10:00"), Web(**{s.WEEK: OSError("gone for good")}))
    cpi, pce = get(path, "cpi:2027-01-13")["figures"], get(path, "pce:2027-01-28")["figures"]
    assert cpi["Core CPI m/m"]["forecast_from"] == "Kalshi" and pce["Core PCE Price Index m/m"]["forecast_from"] == "Cleveland Fed"
    assert set(cpi) <= {"Core CPI m/m", "CPI m/m", "CPI y/y"} and set(pce) == {"Core PCE Price Index m/m"}, "a figure stands only under its own release"


def test_one_question_that_fails_does_not_take_the_other_forecasts_along(path):
    a.poll(path, t("2026-12-26T10:00"), Web(**{fc.KALSHI_URL.format(event="KXCPICORE-26DEC"): OSError("reset")}))
    assert get(path, "jobs:2027-01-08")["figures"]["Non-Farm Employment Change"]["forecast_from"] == "Kalshi"
    assert get(path, "cpi:2027-01-13")["figures"]["Core CPI m/m"]["forecast_from"] == "Cleveland Fed"


def test_indias_result_comes_from_the_ministry(path):
    a.poll(path, t("2026-12-14T06:00"), Web())
    cpi = Web(**{w.india_url("in_cpi", "2026-12-14"): json.dumps(json.loads(page("mospi.json"))["in_cpi"])})
    a.poll(path, t("2026-12-14T10:31"), cpi)
    assert get(path, "in_cpi:2026-12-14")["figures"]["India CPI y/y"]["actual"] == "6.2%"
