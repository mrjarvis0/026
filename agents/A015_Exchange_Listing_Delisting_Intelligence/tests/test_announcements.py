"""Announcement parsing against real titles seen on 2026-12-04. No network."""
import io
import sys

import pytest

from agents.A015_Exchange_Listing_Delisting_Intelligence import cli
from agents.A015_Exchange_Listing_Delisting_Intelligence.tools.text_feeds import announcements as ann


@pytest.mark.parametrize("title, tokens", [
    ("Binance Will Delist EPIC, QUICK on 2026-10-28", ["EPIC", "QUICK"]),
    ("Binance Will Delist USDP on 2026-09-24", ["USDP"]),
    ("OKX to delist ZKJ, NAVX, SD and RVN spot trading pairs ", ["ZKJ", "NAVX", "SD", "RVN"]),
    ("OKX to delist ICE spot trading pairs", ["ICE"]),
    ("KuCoin Will Delist Monero (XMR) on 2026-11-30", ["XMR"]),
    ("Binance Will List Monad (MON) with Seed Tag Applied", ["MON"]),
    ("OKX to list xANT for spot trading and convert ANTHROPIC Pre-IPO futures", ["XANT"]),
])
def test_spot_tokens_from_real_titles(title, tokens):
    assert ann.parse(title)["tokens"] == tokens


@pytest.mark.parametrize("title", [
    "OKX to list JCTUSD X-Perp",
    "OKX to list TradFi perpetual futures for SOXX,  XLF and SSPC ",
    "OKX to delist perpetual futures for RVNUSDT",
    "Binance Futures Will Delist PTBUSDT and MITOUSDT USDⓈ-M Perpetual Contracts (2026-10-23)",
    "Binance Alpha Will Remove PTB, AA (2026-10-23)",
    "Notice of Removal of Margin Trading Pairs - 2026-10-30",
    "Binance Will Add Monad (MON) on Earn, Buy Crypto, Convert, VIP Loan & Margin",
    "Binance Exchange Adds New bStocks Trading Pairs on Binance Spot/Convert - 2026-11-18",
    "KuCoin Futures Will Delist the ETHBTCUSDT Perpetual Contract and Related Services (2026-11-18)",
    "OKX to postpone the delisting of ONEUSDT perpetual futures",
    "[Important] Bitget to disable margin and loan functions for CRO in unified trading account",
    "OKX to support TON crypto migration",
])
def test_non_spot_titles_yield_nothing(title):
    parsed = ann.parse(title)
    assert parsed["tokens"] == [] and parsed["pairs"] == [] and parsed["spot"] is False


def test_pair_removals_are_pairs_not_token_delistings():
    p = ann.parse("Bitget Will Delist CRO/USDT Spot Trading Pair on December 4, 2026")
    assert p["pairs"] == ["CRO/USDT"] and p["tokens"] == []
    body = "Binance will remove ... At 2026-11-20 03:00 (UTC): GAS/TRY, HBAR/BNB and ZAMA/TRY\nPlease Note:"
    p = ann.parse("Notice of Removal of Spot Trading Pairs - 2026-11-20", body)
    assert p["pairs"] == ["GAS/TRY", "HBAR/BNB", "ZAMA/TRY"] and p["tokens"] == []
    assert p["effective_at"] == "2026-11-20T03:00:00+00:00"


@pytest.mark.parametrize("title, body, expected", [
    ("Binance Will Delist EPIC on 2026-10-28", "delist at 2026-10-28 03:00 (UTC):", "2026-10-28T03:00:00+00:00"),
    ("KuCoin Will Delist Multiple Tokens on 2026-12-07", "", "2026-12-07T00:00:00+00:00"),
    ("Notice of Delisting 3 Spot Trading Pairs on December 11, 2026", "", "2026-12-11T00:00:00+00:00"),
    ("OKX to delist ICE spot trading pairs", "", None),
])
def test_effective_date(title, body, expected):
    assert ann.parse(title, body)["effective_at"] == expected


def test_reason_only_when_the_text_says_it():
    boilerplate = ("At Binance, we periodically review each digital asset. Factors we consider:\n"
                   "New regulatory requirements\nBased on our most recent reviews, we have decided to delist")
    assert ann.parse("Binance Will Delist EPIC on 2026-10-28", boilerplate)["reason"] == "periodic-review"
    assert ann.parse("OKX to delist ICE spot trading pairs")["reason"] == "unspecified"
    assert ann.parse("Binance Will Delist XMR to comply with MiCA regulations")["reason"] == "regulatory"


def test_a_failed_source_raises_instead_of_looking_empty(monkeypatch):
    def boom(url, **_):
        raise OSError("blocked")

    monkeypatch.setattr(ann, "get_json", boom)
    with pytest.raises(OSError):
        ann.fetch("binance", "delisting")
    items, errors = ann.fetch_all("listing")
    assert items == [] and set(errors) == {"binance", "okx", "kucoin", "bitget"}


def test_bitget_is_read_in_its_new_and_its_old_shape(monkeypatch):
    """2026-12-23: data became {"list": [...], "cursor": ...} and cTime became createdTime; 8 hours of announcements were missed."""
    row = {"annId": "7", "annTitle": "Notice of Delisting 4 Spot Trading Pairs on December 25, 2026", "annUrl": "u"}
    new = {"data": {"list": [{**row, "createdTime": "1797912029000"}], "cursor": "6"}}
    old = {"data": [{**row, "cTime": "1797912029000"}]}
    for answer, cursor in ((new, "6"), (old, "7")):
        monkeypatch.setattr(ann, "get_json", lambda url, _a=answer, **_: _a)
        (item,) = ann.fetch("bitget", "delisting")
        assert (item["id"], item["announced_at"][:10]) == ("7", "2026-12-22")
        assert ann.bitget_page(answer, "delisting")[1] == cursor


def test_a_changed_response_shape_is_a_failure(monkeypatch):
    monkeypatch.setattr(ann, "get_json", lambda url, **_: {"code": "000000", "data": {}})
    with pytest.raises(ValueError):
        ann.fetch("binance", "delisting")


def test_console_output_survives_exchange_unicode(monkeypatch):
    stream = io.TextIOWrapper(io.BytesIO(), encoding="cp1252")
    monkeypatch.setattr(sys, "stdout", stream)
    cli._safe_console()
    print("Binance Futures USDⓈ-M 哭哭马")   # must not raise
    stream.flush()


def test_notices_that_name_no_coin_are_counted_not_hidden(monkeypatch, tmp_path):
    from agents.A015_Exchange_Listing_Delisting_Intelligence.tools import watch_sources

    items = [{"id": "1", "kind": "delisting", "exchange": "kucoin", "body": "", "code": None,
              "title": "KuCoin Will Delist Multiple Tokens on 2026-12-07"},
             {"id": "2", "kind": "delisting", "exchange": "kucoin", "body": "", "code": None,
              "title": "KuCoin Futures Will Delist Multiple Perpetual Contracts"}]
    monkeypatch.setattr(ann, "fetch", lambda exchange, kind: items)
    result = watch_sources.run_one("watch.announcement_delisting.kucoin", "announcement_delisting", "kucoin")
    assert result["ok"] and result["unread"] == 1


@pytest.mark.parametrize("title, tokens", [
    # real Binance title: a coin named FOR (and others named like English words) must not end the list
    ("Binance Will Delist CVP, EPX, FOR, LOOM, REEF, VGX on 2024-08-26", ["CVP", "EPX", "FOR", "LOOM", "REEF", "VGX"]),
    ("Binance Will Delist ON, TRADING, WITH on 2026-01-01", ["ON", "TRADING", "WITH"]),
    ("OKX to delist ZKJ, FOR and SD spot trading pairs", ["ZKJ", "FOR", "SD"]),
    ("Binance Will Delist EPIC, QUICK on 2026-10-28", ["EPIC", "QUICK"]),
])
def test_a_coin_named_like_an_english_word_does_not_end_the_coin_list(title, tokens):
    assert ann.parse(title)["tokens"] == tokens
