"""Reading the two public hack lists, and naming the coin behind a hack without guessing."""
from __future__ import annotations

from pathlib import Path

from agents.A003_DeFi_Flow_Intelligence.normalization import incidents as inc

PAGE = (Path(__file__).parent / "fixtures" / "slowmist_page.html").read_text(encoding="utf-8")


def test_a_real_slowmist_page_is_read():
    rows = inc.slowmist(PAGE)
    assert [r["name"] for r in rows[:3]] == ["Butter Network", "Onyx L1", "o2 Exchange"]
    onyx = rows[1]
    assert (onyx["day"], onyx["usd"], onyx["method"]) == ("2026-12-24", 17_000_000.0, "Smart Contract Vulnerability")
    assert "6.8 billion XCN" in onyx["text"]


def test_the_alert_time_comes_from_the_number_of_the_x_post():
    # 2136067813064208615 >> 22, plus X's own epoch
    assert inc.alert_ms("https://x.com/blockaid_/status/2136067813064208615?s=46") == (2136067813064208615 >> 22) + 1288834974657
    assert inc.alert_ms("https://twitter.com/a/status/1501234567890123456") is not None
    for other in ("https://example.com/status/2136067813064208615", "https://x.com/blockaid_", "", None, "https://x.com/a/status/12"):
        assert inc.alert_ms(other) is None


def test_an_alert_time_far_from_the_stated_day_is_not_believed():
    """The link is sometimes a later summary, or a wrong one: then the time is unknown, not wrong."""
    html = PAGE.replace("2136067813064208615", "1501234567890123456")
    assert inc.slowmist(html)[0]["alert_ms"] is None


def test_unreadable_or_changed_pages_give_nothing_instead_of_nonsense():
    assert inc.slowmist("") == [] and inc.slowmist("<html><li><span class='time'>soon</span></li></html>") == []


def test_a_loss_that_is_not_in_dollars_is_unknown():
    assert inc.usd("$ 372,000") == 372000.0 and inc.usd("$1.5M") == 1_500_000.0 and inc.usd("$ 13.6 million") == 13_600_000.0
    assert inc.usd("120 ETH") is None and inc.usd("-") is None and inc.usd("") is None


def test_defillama_rows():
    got = inc.llama([{"date": 1766361600, "name": "Paribu", "amount": 13600000, "technique": None, "bridgeHack": False},
                     {"date": None, "name": "broken"}, "nonsense", {"date": 1766361600, "name": "X", "amount": None, "technique": "Key"}])
    assert got[0] == {"name": "Paribu", "day": "2025-12-22", "usd": 13600000.0, "method": None, "text": "", "url": None,
                      "alert_ms": None, "bridge": False}
    assert len(got) == 2 and got[1]["usd"] is None
    assert inc.llama({"error": 1}) == []


NAMES = {"UNI": "Uniswap", "XCN": "Onyxcoin", "AAVE": "Aave", "ONE": "Harmony", "USDT": "TetherUS", "SUN": "Sun", "SUN2": "SUN",
         "CRV": "Curve", "WBTC": "Wrapped Bitcoin", "COMP": "Compound"}


def test_the_coin_is_named_only_when_the_name_is_the_same():
    book = inc.names(NAMES)
    assert inc.coin("Curve Finance", book) == "CRV"
    assert inc.coin("Compound", book) == "COMP" and inc.coin("Harmony Bridge", book) == "ONE"
    assert inc.coin("Aave V3", book) == "AAVE"
    assert inc.coin("Onyx L1", book) is None       # Onyxcoin is another word: not guessed
    assert inc.coin("Sun", book) is None           # two coins with that name
    assert inc.coin("Fake Uniswap site", book) is None
    assert inc.coin("Tether", inc.names({"USDT": "Tether"})) is None  # stablecoins are not judged by their price
    assert inc.coin("Protocol", book) is None


def test_a_protocol_leads_to_its_token_only_if_binance_trades_it_and_nobody_disagrees():
    book = inc.coin_book({"XCN": "Onyx", "LUNA": "Terra", "OLD": "Oldcoin"}, [("SushiSwap", "SUSHI"), ("Terra", "UST"), ("Gone", "OFF")],
                         {"XCN", "LUNA", "SUSHI", "UST"})
    assert inc.coin("SushiSwap", book) == "SUSHI" and inc.coin("Onyx L1", book) == "XCN"
    assert inc.coin("Terra", book) is None and inc.coin("Gone", book) is None and inc.coin("Oldcoin", book) is None
