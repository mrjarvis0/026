"""Coins named only inside the article, and fallbacks for undocumented endpoints. Text captured 2026-12-05."""
import pytest

from agents.A015_Exchange_Listing_Delisting_Intelligence.tools.sources import exchange_state as src
from agents.A015_Exchange_Listing_Delisting_Intelligence.tools.text_feeds import announcements as ann

KUCOIN = """HomeAnnouncementsKuCoin Will Delist Multiple Tokens on 2026-12-07
In accordance with the Special Treatment Rules of KuCoin, the following projects will be delisted, and its associated token will be removed from the platform at 8:00 on December 7, 2026 (UTC).
Project and Token to Be Delisted
375ai (EAT)
Aleph Zero (AZERO)
idOS (IDOS)
The delisting schedule is as follows:
Deposit
Trading Bot support (BOT) continues for Bitcoin (BTC)
"""
BITGET = """Withdrawal services will remain open for users until March 11, 2027, 10:00 AM (UTC).
Bitget will delist the following trading pairs from the unified account (spot trading) on December 11, 2026, 10:00 AM (UTC): KOR/USDT; NERO/USDT; DMC/USDT
The following trading pairs will be removed from Bitget spot trading bots on December 11: KOR/USDT
Related: ALIGN/USDT margin"""
OKX = """we will be delisting several trading pairs that do not fulfill our listing criteria.
Affected trading pairs are as follows:
ZKJ/USDT, NAVX/USDT, RVN/EUR
Execution time: We will delist NAVX/USDC at 8:00 am UTC on December 11, 2026
You can still trade BTC/USDT."""


@pytest.mark.parametrize("title, body, tokens, pairs", [
    ("KuCoin Will Delist Multiple Tokens on 2026-12-07", KUCOIN, ["EAT", "AZERO", "IDOS"], []),
    ("Notice of Delisting 3 Spot Trading Pairs on December 11, 2026", BITGET, [],
     ["KOR/USDT", "NERO/USDT", "DMC/USDT"]),
    ("OKX to delist selected USD spot trading pair", OKX, [], ["ZKJ/USDT", "NAVX/USDT", "RVN/EUR"]),
])
def test_coins_come_only_from_the_listing_section(title, body, tokens, pairs):
    parsed = ann.parse(title, body)
    assert (parsed["tokens"], parsed["pairs"]) == (tokens, pairs)


def test_an_unrecognised_body_gives_nothing_rather_than_every_ticker_on_the_page():
    parsed = ann.parse("KuCoin Will Delist Multiple Tokens", "Read about Bitcoin (BTC) and ETH/USDT here")
    assert parsed["tokens"] == [] and parsed["pairs"] == []


def test_the_article_is_read_only_when_the_title_names_nothing(monkeypatch):
    asked = []
    monkeypatch.setattr(ann, "get_text", lambda url: asked.append(url) or
                        "<head><script>var x='(ZZZ)'</script></head><p>Project and Token to Be Delisted</p>"
                        "<p>Aleph Zero (AZERO)</p><p>The delisting schedule</p>")
    named = {"exchange": "kucoin", "title": "KuCoin Will Delist Monero (XMR)", "url": "https://www.kucoin.com/a",
             "body": "", "code": None}
    assert ann.with_body(named) is named and asked == []
    unnamed = {**named, "title": "KuCoin Will Delist Multiple Tokens on 2026-12-07"}
    got = ann.with_body(unnamed)
    assert ann.parse(got["title"], got["body"])["tokens"] == ["AZERO"] and asked == ["https://www.kucoin.com/a"]


def test_article_links_outside_the_exchange_are_not_followed(monkeypatch):
    monkeypatch.setattr(ann, "get_text", lambda url: pytest.fail("must not fetch " + url))
    item = {"exchange": "kucoin", "title": "KuCoin Will Delist Multiple Tokens", "body": "", "code": None,
            "url": "https://kucoin.com.evil.example/a"}
    assert ann.with_body(item) is item


def test_binance_falls_back_to_its_second_list_path(monkeypatch):
    def get(url, **_):
        if "catalog/list/query" in url:
            return {"data": {"articles": [{"code": "c1", "title": "Binance Will Delist EPIC on 2026-12-18"}]}}
        raise OSError("HTTP 400")

    monkeypatch.setattr(ann, "get_json", get)
    [item] = ann.fetch("binance", "delisting")
    assert item["id"] == "c1" and item["announced_at"] is None      # this path carries no publish time


@pytest.mark.parametrize("call, rows", [
    (lambda: src.risk_tags("binance"), [{"b": "FOO"}]),                     # no 'tags' field any more
    (lambda: src.wallets("binance"), [{"coin": "FOO"}]),                    # no enable flags any more
    (lambda: src.schedules("gate"), [{"base": "FOO", "quote": "USDT"}]),    # no delisting_time field
])
def test_a_changed_reply_shape_fails_loudly(monkeypatch, call, rows):
    monkeypatch.setattr(src, "get_json", lambda url, **_: rows if "gateio" in url else {"data": rows})
    with pytest.raises(ValueError, match="field"):
        call()


def test_one_unreadable_article_is_retried_and_does_not_block_the_others():
    from datetime import datetime, timezone

    from agents.A015_Exchange_Listing_Delisting_Intelligence.detectors import signals

    def item(ident, title):
        return {"exchange": "kucoin", "kind": "delisting", "id": ident, "title": title, "body": "", "url": "u",
                "announced_at": None, "code": None}

    def enrich(it):
        if it["id"] == "bad":
            raise OSError("blocked")
        return it

    new = {"bad": item("bad", "KuCoin Will Delist Multiple Tokens"),
           "ok": item("ok", "KuCoin Will Delist Monero (XMR) on 2026-12-30")}
    reports = signals.announcements("kucoin", {}, new, datetime(2026, 12, 5, tzinfo=timezone.utc), enrich=enrich)
    assert [r["base"] for r in reports] == ["XMR"]
    assert list(new) == ["ok"]          # not remembered, so the next run reads it again


@pytest.mark.parametrize("code", [429, 418])
def test_a_rate_limit_stops_instead_of_trying_the_other_path(monkeypatch, code):
    import urllib.error

    asked = []

    def get(url, **_):
        asked.append(url)
        raise urllib.error.HTTPError(url, code, "slow down", {}, None)

    monkeypatch.setattr(ann, "get_json", get)
    with pytest.raises(urllib.error.HTTPError):
        ann.fetch("binance", "delisting")
    assert len(asked) == 1


def test_a_rate_limited_article_fails_the_source_so_nothing_is_marked_seen(tmp_path):
    import urllib.error

    from agents.A015_Exchange_Listing_Delisting_Intelligence.core import watcher
    from agents.A015_Exchange_Listing_Delisting_Intelligence.detectors import signals

    def enrich(item):
        raise urllib.error.HTTPError("u", 429, "slow down", {}, None)

    items = {"1": {"exchange": "binance", "kind": "delisting", "id": "1", "title": "Binance Will Delist EPIC",
                   "body": "", "url": "u", "announced_at": None, "code": "1"}}
    result = watcher.run_source("a", "binance", lambda: dict(items),
                                lambda *a: signals.announcements(*a, enrich=enrich), guard=False, keep_old=True,
                                state_dir=tmp_path / "s", log_dir=tmp_path / "log")
    assert result["ok"] is False and "429" in result["error"] and not (tmp_path / "s" / "a.json").exists()


def test_gate_with_nothing_scheduled_is_not_a_broken_reply(monkeypatch):
    """Gate sends `delisting_time` only on pairs that have one (28 of 2116 on 2026-12-10, none the day before);
    its docs call the field optional. The reply is intact if the fields every pair has are there."""
    rows = [{"base": "FOO", "quote": "USDT", "trade_status": "tradable"},
            {"base": "BAR", "quote": "USDT", "trade_status": "sellable"}]
    monkeypatch.setattr(src, "get_json", lambda url, **_: rows)
    assert src.schedules("gate") == {"FOO/USDT": None, "BAR/USDT": None}
    rows[1]["delisting_time"] = 1797994800
    assert src.schedules("gate")["BAR/USDT"].startswith("2026-12-")
