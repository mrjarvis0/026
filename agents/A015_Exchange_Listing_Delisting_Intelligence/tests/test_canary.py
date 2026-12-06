"""The parser watchdog: a source that reads notices but never finds a coin has probably changed its layout."""
import json

from agents.A015_Exchange_Listing_Delisting_Intelligence.core import canary


def test_no_alarm_while_coins_are_found(tmp_path):
    path = tmp_path / "c.json"
    assert canary.record("okx", [True, False, True, False, True, True, False, True, True], path) is None


def test_alarm_after_a_run_of_unreadable_notices_and_not_before(tmp_path):
    path = tmp_path / "c.json"
    assert canary.record("okx", [True], path) is None
    assert canary.record("okx", [False] * (canary.RUN - 1), path) is None
    alarm = canary.record("okx", [False], path)
    assert alarm and "okx" in alarm and str(canary.RUN) in alarm


def test_one_readable_notice_clears_it(tmp_path):
    path = tmp_path / "c.json"
    canary.record("okx", [False] * canary.RUN, path)
    assert canary.record("okx", [True], path) is None
    assert canary.record("okx", [False] * (canary.RUN - 1), path) is None


def test_sources_are_independent_and_a_broken_file_is_not_an_alarm(tmp_path):
    path = tmp_path / "c.json"
    canary.record("okx", [False] * canary.RUN, path)
    assert canary.record("kucoin", [False], path) is None
    path.write_text("{not json")
    assert canary.record("okx", [False], path) is None


def test_the_window_is_bounded(tmp_path):
    path = tmp_path / "c.json"
    canary.record("okx", [True] * 500, path)
    assert len(json.loads(path.read_text())["okx"]) <= canary.KEEP


def test_a_source_whose_layout_changed_is_reported_failed(monkeypatch):
    """Real KuCoin article text with its marker sentence reworded: nothing parses, the source must go red."""
    from agents.A015_Exchange_Listing_Delisting_Intelligence.tools import watch_sources
    from agents.A015_Exchange_Listing_Delisting_Intelligence.tools.text_feeds import announcements as ann

    page = "<p>Delisting list</p><p>Aleph Zero (AZERO)</p><p>The schedule</p>"        # old wording gone
    monkeypatch.setattr(ann, "get_text", lambda url: page)

    def notices(n):
        return [{"exchange": "kucoin", "kind": "delisting", "id": f"{n}-{i}", "body": "", "code": None,
                 "title": "KuCoin Will Delist Multiple Tokens", "url": "https://www.kucoin.com/a", "announced_at": None}
                for i in range(n)]

    monkeypatch.setattr(ann, "fetch", lambda ex, kind: notices(canary.RUN + 1))
    first = watch_sources.run_one("watch.announcement_delisting.kucoin", "announcement_delisting", "kucoin")
    assert first["ok"] is False and "canary" in first["error"] and first["unread"] == canary.RUN + 1


# --- golden articles: the check that does not depend on how often odd notices appear -------------------------

GOLDEN = {"url": "https://www.kucoin.com/a", "title": "KuCoin Will Delist Multiple Tokens on 2026-12-07",
          "tokens": ["AZERO", "IDOS"], "effective_at": "2026-12-07T08:00:00+00:00"}
GOOD_PAGE = ("<p>Project and Token to Be Delisted</p><p>Aleph Zero (AZERO)</p><p>idOS (IDOS)</p>"
             "<p>The delisting schedule is as follows</p><p>removed from the platform at 8:00 on December 7, "
             "2026 (UTC).</p>")


def test_golden_passes_on_the_known_layout_and_fails_when_it_is_reworded_or_gone(monkeypatch):
    from agents.A015_Exchange_Listing_Delisting_Intelligence.tools import watch_sources
    from agents.A015_Exchange_Listing_Delisting_Intelligence.tools.text_feeds import announcements as ann

    monkeypatch.setattr(ann, "get_text", lambda url: GOOD_PAGE)
    assert watch_sources.check_golden("kucoin", GOLDEN)["ok"] is True
    monkeypatch.setattr(ann, "get_text", lambda url: GOOD_PAGE.replace("Token to Be Delisted", "Section X"))
    bad = watch_sources.check_golden("kucoin", GOLDEN)
    assert bad["ok"] is False and "golden" in bad["error"] and "tokens" in bad["error"]
    monkeypatch.setattr(ann, "get_text", lambda url: GOOD_PAGE.replace("8:00 on", "sometime on"))
    assert "effective_at" in watch_sources.check_golden("kucoin", GOLDEN)["error"]

    def gone(url):
        raise OSError("404")

    monkeypatch.setattr(ann, "get_text", gone)
    assert watch_sources.check_golden("kucoin", GOLDEN)["ok"] is False


def test_golden_is_part_of_the_watch_plan_and_the_slow_watch_only():
    from agents.A015_Exchange_Listing_Delisting_Intelligence.core import watch_plan
    from agents.A015_Exchange_Listing_Delisting_Intelligence.tools import watch_sources
    names = [n for n, kind, _ in watch_plan.sources() if kind == "golden"]
    assert names == ["watch.golden.kucoin", "watch.golden.bitget", "watch.golden.okx"]
    assert "golden" not in watch_sources.ANNOUNCEMENT_KINDS
