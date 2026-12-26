"""Other countries, second forecasts, rates and currencies, against pages saved on 2026-12-26 and against pages that changed."""
import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from agents.A006_Macro_Econ_Intelligence import context as c, forecasts as fc, sources as s, world as w

F = Path(__file__).parent / "fixtures"
page = lambda n: (F / n).read_text(encoding="utf-8")  # noqa: E731
RATES = json.loads(page("rates.json"))
MOSPI = json.loads(page("mospi.json"))


def test_the_central_banks_own_pages_agree_with_what_was_typed():
    typed = {k: v["days"] for k, v in s.schedule().items()}
    assert [d for d in w.ecb(page("ecb.html")) if d[:4] == "2027"][:7] == typed["ecb"][:7], "also the October meeting, which the ECB words another way"
    assert [d for d in w.boe(page("boe.html")) if d[:4] == "2027"] == typed["boe"]
    assert [d for d in w.boj(page("boj.html")) if d[:4] == "2027"] == typed["boj"]


def test_the_rbi_names_its_next_meeting_itself():
    assert w.rbi_link(page("rbi_policy.html")).endswith("prid=64116")
    assert w.rbi(page("rbi_resolution.html")) == {"day": "2026-12-04", "rate": 6.0, "next": "2027-02-05"}


@pytest.mark.parametrize("said, rate, following", [
    ("decided to keep the policy repo rate under the liquidity adjustment facility (LAF) unchanged at 5.25 per cent. The next meeting of the MPC is scheduled during April 6 to 8, 2027.", 5.25, "2027-04-08"),
    ("voted to reduce the policy repo rate by 25 basis points to 5.75 per cent. The next meeting of the MPC is scheduled from September 29 to October 1, 2027.", 5.75, "2027-10-01")])
def test_the_rbi_says_it_in_several_ways(said, rate, following):
    got = w.rbi(f"<p>Resolution of the Monetary Policy Committee (MPC) February 3 to 5, 2027 The MPC {said}</p>")
    assert (got["day"], got["rate"], got["next"]) == ("2027-02-05", rate, following)


@pytest.mark.parametrize("read, text", [(w.ecb, "<p>no meetings</p>"), (w.boe, "<p>2027 confirmed dates</p>"), (w.boj, "<p>x</p>"), (w.boj_rate, "<p>x</p>"), (w.rbi, "<p>The MPC met.</p>"),
                                        (w.rbi_link, "<p>x</p>"), (w.rbi_market, "<p>x</p>"), (fc.nowcast, "<p>x</p>"), (s.copy_dates, "event_name,scheduled_at\n"), (c.treasury, "Date,2 Yr,10 Yr\n")])
def test_a_page_that_changed_is_an_error_never_an_empty_answer(read, text):
    with pytest.raises(ValueError):
        read(text)


def test_indias_fixed_days_move_from_a_weekend_to_monday():
    d = w.india_days("2026-12-26", 6)
    assert d["in_cpi"][:4] == ["2026-11-12", "2026-12-14", "2027-01-12", "2027-02-12"] and "2027-03-01" in d["in_iip"], "28 February 2027 is a Sunday"
    assert d["in_gdp"] == ["2026-11-30", "2027-02-26", "2027-05-31"]
    assert w.india_days("2027-05-20", 2)["in_gdp"] == ["2027-05-31"]


def test_indias_figures_belong_to_the_month_that_is_due():
    text = {k: json.dumps(v) for k, v in MOSPI.items()}
    assert w.india_figure("in_cpi", "2026-12-14", text["in_cpi"]) == {"India CPI y/y": "6.2%"}, "town and country together"
    assert w.india_figure("in_cpi", "2027-01-12", text["in_cpi"]) == {}, "November's figure is not December's"
    assert w.india_figure("in_iip", "2026-11-30", text["in_iip"]) == {"India Industrial Production y/y": "13.2%"}
    assert w.india_figure("in_gdp", "2026-11-30", text["in_gdp"]) == {"India GDP y/y": "7.9%"} and w.india_figure("in_gdp", "2027-02-26", text["in_gdp"]) == {}
    assert "month_code=12" in w.india_url("in_cpi", "2027-01-12") and "year=2026" in w.india_url("in_cpi", "2027-01-12")
    with pytest.raises(ValueError, match="Minimum"):
        w.india_figure("in_cpi", "2026-12-14", '{"error": "Invalid limit parameter. Minimum allowed is 10."}')


def test_the_new_york_feds_month():
    assert s.nyfed_dates(page("nyfed_dec26.html"), 2026, 12)["ppi"] == ["2026-12-15"]
    assert s.nyfed_dates(page("nyfed_jan27.html"), 2027, 1) == {}, "a month that is not filled yet says nothing"
    with pytest.raises(ValueError):
        s.nyfed_dates(page("nyfed_dec26.html"), 2027, 1)
    assert s.nyfed_url(2027, 1).endswith("/i-jan27.html")


# ---------------------------------------------------------------- what others expect

def market(*rows):
    return json.dumps({"markets": [{"floor_strike": k, "strike_type": "greater", "yes_bid_dollars": b, "yes_ask_dollars": q, "last_price_dollars": x, "volume_fp": v} for k, b, q, x, v in rows]})


def test_the_middle_of_what_is_traded():
    k = {name: json.dumps(v) for name, v in json.loads(page("kalshi.json")).items()}
    assert fc.middle(k["KXCPICORE-26DEC"], "Core CPI m/m") == "0.2%" and fc.middle(k["KXFED-27JAN"], "Federal Funds Rate") == "4.50%"
    assert 60 <= s.number(fc.middle(k["KXPAYROLLS-26DEC"], "Non-Farm Employment Change"))[0] <= 90


def test_a_market_nobody_trades_is_no_forecast():
    assert fc.middle(market((0.1, "0.60", "0.62", "0.61", "0"), (0.2, "0.20", "0.22", "0.21", "0")), "CPI m/m") is None
    assert fc.middle(market((0.1, "0.30", "0.32", "0.31", "9"), (0.2, "0.20", "0.22", "0.21", "9")), "CPI m/m") is None, "the questions do not reach round the middle"
    assert fc.middle(market((0.1, "0.10", "0.95", "0.80", "9"), (0.2, "0.20", "0.22", "0.21", "9")), "CPI m/m") == "0.2%", "a wide spread: the last price counts"
    assert fc.middle('{"markets": []}', "CPI m/m") is None


def test_the_questions_are_named_after_the_right_month():
    assert "KXCPICORE-26DEC" in fc.tickers("cpi", "2027-01-13") and "KXPAYROLLS-26DEC" in fc.tickers("jobs", "2027-01-08")
    assert fc.tickers("fomc", "2027-01-27") == {"KXFED-27JAN": "Federal Funds Rate"} and fc.tickers("gdp", "2027-01-28") == {"KXGDP-27JAN28": "Advance GDP q/q"}
    assert fc.tickers("gdp", "2027-02-25") == {} and fc.tickers("in_cpi", "2027-01-12") == {}


def test_the_cleveland_feds_table():
    assert fc.nowcast(page("nowcast.html")) == {"2026-12": {"CPI m/m": "0.0%", "Core CPI m/m": "0.2%", "Core PCE Price Index m/m": "0.3%", "CPI y/y": "3.4%"}}


# ---------------------------------------------------------------- rates and currencies

def test_yields_and_their_change():
    y = c.treasury(RATES["treasury"])
    assert (y["as_on"], y["us2"]["yield"], y["us10"]["yield"], y["gap"], y["us10"]["d1"]) == ("2026-12-24", 4.85, 5.04, .19, .01)


def test_the_dollar_index_from_the_ecbs_rates_is_the_known_one():
    x = c.currencies(RATES["fx"])
    assert x["as_on"] == "2026-12-24" and abs(x["pairs"]["Dollar index"]["rate"] - 106.06) < .4, "the exchange's own index closed at 106.06 that day"
    assert abs(x["pairs"]["EUR/USD"]["rate"] - 1.0695) < .001 and x["pairs"]["USD/JPY"]["rate"] > 100 and x["pairs"]["USD/INR"]["d20"] is not None


def answers(url, body=None):
    for part, text in {"home.treasury.gov": RATES["treasury"], "/EXR/": RATES["fx"], "markets.newyorkfed.org": RATES["fed"], "/FM/": RATES["ecb"], "bankofengland": RATES["boe"],
                       "boj.or.jp": page("boj_home.html"), "rbi.org.in": page("rbi_home.html"), "getCPIData": json.dumps(MOSPI["in_cpi"]),
                       "getIIPMonthly": json.dumps(MOSPI["in_iip"]), "getNASData": json.dumps(MOSPI["in_gdp"])}.items():
        if part in url:
            return text
    raise KeyError(url)


NOW = datetime(2026, 12, 26, 6, tzinfo=timezone.utc).timestamp()


def test_everything_beside_the_calendar_in_one_file(tmp_path):
    path = tmp_path / "context.json"
    assert c.refresh(path, NOW, answers) == []
    p = {k: v["data"] for k, v in json.loads(path.read_text(encoding="utf-8"))["parts"].items()}
    assert (p["fed"]["rate"], p["ecb"]["rate"], p["boe"]["rate"], p["boj"]["rate"], p["rbi"]["repo"]) == (4.25, 2.75, 4.0, 1.5, 6.0)
    assert p["rbi"]["bond"] == {"due": 2036, "yield": 7.2472} and {k: v["value"] for k, v in p["india"].items()} == {
        "India CPI y/y": "6.2%", "India Industrial Production y/y": "13.2%", "India GDP y/y": "7.9%"}
    asked = []
    assert c.refresh(path, NOW + 600, lambda u, b=None: asked.append(u)) == [] and asked == [], "not again within six hours"


def test_a_part_that_fails_keeps_its_last_value_and_says_so(tmp_path):
    path = tmp_path / "context.json"
    c.refresh(path, NOW, answers)

    def broken(url, body=None):
        if "treasury" in url:
            raise OSError("no line")
        return answers(url)
    assert c.refresh(path, NOW + 7 * 3600, broken) == ["us_yields: OSError: no line"]
    part = json.loads(path.read_text(encoding="utf-8"))["parts"]["us_yields"]
    assert part["data"]["us10"]["yield"] == 5.04 and part["error"] and part["read_at"].startswith("2026-12-26T06:00")
