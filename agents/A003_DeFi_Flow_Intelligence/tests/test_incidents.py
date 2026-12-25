"""The live hack feed: what counts as new, how two lists become one incident, and what may be said about it."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from agents.A003_DeFi_Flow_Intelligence import incidents as feed
from agents.A003_DeFi_Flow_Intelligence.core.models import Provenance
from agents.A003_DeFi_Flow_Intelligence.detectors import incident as det
from agents.A003_DeFi_Flow_Intelligence.store.db import Store

PAGE = (Path(__file__).parent / "fixtures" / "slowmist_page.html").read_text(encoding="utf-8")
DAY = 86400
NOW = 1_798_200_000  # 2026-12-25 12:00 UTC
PROV = Provenance("D146", "https://hacked.slowmist.io/", "2026-12-25T12:00:00+00:00", "h" * 64, "slowmist")


def row(name="Onyx L1", day="2026-12-24", usd=17e6, **kw):
    return {"name": name, "day": day, "usd": usd, "method": None, "text": "", "url": None, "alert_ms": None, "bridge": False, **kw}


@pytest.fixture
def store():
    s = Store(":memory:")
    s.add_incidents("slowmist", [row("Old One", "2026-12-01")], NOW - 9 * DAY, PROV, {})   # the first look: history, not news
    s.add_incidents("defillama", [row("Old One", "2026-12-01")], NOW - 9 * DAY, PROV, {})
    return s


def test_the_first_look_at_a_list_is_history_not_news(store):
    assert store.incidents(NOW - 30 * DAY)[0]["news"] is False
    assert det.run(store, NOW) == []


def test_an_entry_that_appears_later_is_news_once(store):
    assert store.add_incidents("slowmist", [row()], NOW, PROV, {"onyx": "XCN"}) == 1
    assert store.add_incidents("slowmist", [row()], NOW + 1800, PROV, {"onyx": "XCN"}) == 0
    got = [i for i in store.incidents(NOW - 30 * DAY) if i["news"]]
    assert [(i["name"], i["coin"], i["first_seen"]) for i in got] == [("Onyx L1", "XCN", NOW)]


def test_the_same_hack_in_both_lists_is_one_incident_and_a_disagreement_stays_visible(store):
    store.add_incidents("slowmist", [row()], NOW, PROV, {})
    store.add_incidents("defillama", [row("Onyx", "2026-12-25", 12e6)], NOW + DAY, PROV, {})
    got = [i for i in store.incidents(NOW - 30 * DAY) if i["news"]]
    assert len(got) == 1 and got[0]["first_seen"] == NOW
    assert got[0]["usd_by_source"] == {"slowmist": 17e6, "defillama": 12e6}
    assert "defillama says $12.0M" in det.run(store, NOW + DAY)[0].text


def test_the_same_target_hacked_again_months_later_is_another_incident(store):
    store.add_incidents("slowmist", [row(day="2026-09-01"), row()], NOW, PROV, {})
    assert len([i for i in store.incidents(NOW - 300 * DAY) if i["name"] == "Onyx L1"]) == 2


def test_a_corrected_loss_replaces_the_old_number_but_not_the_first_sighting(store):
    store.add_incidents("slowmist", [row(usd=None)], NOW, PROV, {})
    store.add_incidents("slowmist", [row(usd=17e6)], NOW + 3600, PROV, {})
    got = [i for i in store.incidents(NOW - 30 * DAY) if i["news"]][0]
    assert (got["usd_by_source"], got["first_seen"]) == ({"slowmist": 17e6}, NOW)


def test_only_a_big_loss_or_a_coin_on_binance_is_reported_and_an_old_one_no_longer(store):
    store.add_incidents("slowmist", [row("Tiny", usd=9e3), row("Small Coin", usd=9e3), row("Nobody Knows", usd=None), row()], NOW, PROV,
                        {"small": "SML"})
    assert {f.subject for f in det.run(store, NOW)} == {"small:2026-12-24", "onyx:2026-12-24"}
    assert det.run(store, NOW + 8 * DAY) == []


def test_what_is_said_is_a_report_not_a_verdict(store):
    store.add_incidents("slowmist", [row(alert_ms=(NOW - 7200) * 1000)], NOW, PROV, {"onyx": "XCN"})
    f = det.run(store, NOW)[0]
    assert f.status == "reported" and f.confidence == "withheld" and not f.alert_allowed
    assert "third party" in f.text and "XCN" in f.text and "2.0 h after the alert" in f.text
    assert f.metrics["coin"] == "XCN" and f.metrics["usd"] == 17e6
    for word in ("sell", "short", "buy", "bearish"):
        assert word not in f.text.lower()


def _fetcher(slow=PAGE, llama="[]", fail=()):
    def get(url):
        for host in fail:
            if host in url:
                raise OSError("no answer")
        return (slow if "slowmist" in url else '[{"name": "Butter Network", "symbol": "btr"}, {"name": "Gone", "symbol": "OFF"}]'
                if "protocols" in url else llama if "llama" in url else '[{"symbol": "XCNUSDT"}, {"symbol": "BTRUSDT"}]' if "ticker" in url
                else json.dumps({"data": [{"assetCode": "XCN", "assetName": "Onyx"}]})).encode("utf-8")
    return get


def test_a_poll_reads_both_lists_and_one_failing_does_not_stop_the_other(tmp_path, capsys):
    s = Store(":memory:")
    old = PAGE[PAGE.rindex("<li>"):]
    llama = json.dumps([{"date": NOW - 3 * DAY, "name": "Paribu", "amount": 13600000}])
    assert feed.poll(s, NOW - 1800, fetcher=_fetcher(old, llama), names_file=tmp_path / "names.json") == 0
    assert feed.poll(s, NOW, fetcher=_fetcher(fail=("llama",)), names_file=tmp_path / "names.json") == 1
    news = {i["name"]: i["coin"] for i in s.incidents(NOW - 30 * DAY) if i["news"]}
    assert news["Onyx L1"] == "XCN" and news["Butter Network"] == "BTR"   # Binance's own name; the protocol's token
    assert "FAILED" in capsys.readouterr().out
    assert s.last_observed("D146", "incidents") == NOW and s.last_observed("D007", "incidents") == NOW - 1800


def test_a_page_without_a_single_entry_is_a_failure_not_a_quiet_day(tmp_path):
    """If SlowMist changes its page, 'no hacks' would be a lie."""
    s = Store(":memory:")
    assert feed.poll(s, NOW, fetcher=_fetcher("<html>new design</html>"), names_file=tmp_path / "n.json") == 1
    assert s.last_observed("D146", "incidents") is None


def test_coin_names_missing_means_no_coin_not_no_incident(tmp_path):
    s = Store(":memory:")
    s.add_incidents("slowmist", [row("Old One", "2026-12-01")], NOW - DAY, PROV, {})
    assert feed.poll(s, NOW, fetcher=_fetcher(fail=("www.binance",)), names_file=tmp_path / "n.json") == 1
    assert {i["coin"] for i in s.incidents(NOW - 30 * DAY)} == {None}


@pytest.mark.parametrize("torn", ["", "{", '{"at": 1798199000, "names": {"XCN": "Onyx"}}', "[]"])
def test_a_torn_or_older_name_file_is_read_again_not_kept_forever(tmp_path, torn):
    """Seen live 2026-12-25: a file of an older make made every poll fail with KeyError."""
    path = tmp_path / "n.json"
    path.write_text(torn, encoding="utf-8")
    assert feed.coin_names(NOW, path, _fetcher())["onyx"] == "XCN"
    assert feed.coin_names(NOW, path, _fetcher(fail=("binance",)))["onyx"] == "XCN"   # now from the file


def test_the_link_of_a_stranger_is_kept_but_never_opened(tmp_path):
    asked = []
    get = _fetcher()
    feed.poll(Store(":memory:"), NOW, fetcher=lambda u: asked.append(u) or get(u), names_file=tmp_path / "n.json")
    assert {u.split("/")[2] for u in asked} == {"hacked.slowmist.io", "api.llama.fi", "www.binance.com", "api.binance.com"}
