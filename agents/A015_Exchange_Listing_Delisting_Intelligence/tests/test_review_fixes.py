"""Defects found in review, 2026-12-05. Each test names the one it guards."""
import asyncio
import json
from datetime import datetime, timezone

import pytest

from agents.A015_Exchange_Listing_Delisting_Intelligence import cli
from agents.A015_Exchange_Listing_Delisting_Intelligence.core import calendar, poll_status
from agents.A015_Exchange_Listing_Delisting_Intelligence.detectors import signals
from agents.A015_Exchange_Listing_Delisting_Intelligence.tools import listener
from agents.A015_Exchange_Listing_Delisting_Intelligence.tools.text_feeds import announcements as ann

NOW = datetime(2026, 12, 5, 12, tzinfo=timezone.utc)


@pytest.mark.parametrize("title, body, when, exact", [
    ("KuCoin Will Delist Multiple Tokens on 2026-12-07",
     "the following projects will be delisted and removed from the platform at 8:00 on December 7, 2026 (UTC) .",
     "2026-12-07T08:00:00+00:00", True),
    ("Notice of Delisting 3 Spot Trading Pairs on December 11, 2026",
     "Withdrawal services will remain open until March 11, 2027, 10:00 AM (UTC).\n"
     "Bitget will delist the following trading pairs on December 11, 2026, 10:00 AM (UTC): KOR/USDT",
     "2026-12-11T10:00:00+00:00", True),
    # the withdrawal deadline must never be taken for the delisting time
    ("OKX to delist selected USD spot trading pair",
     "We will suspend withdrawal of ZKJ starting from 8:00 am UTC on March 2, 2027. "
     "Execution time: We will delist NAVX/USDC at 8:00 am - 9:00 am UTC on December 11, 2026",
     "2026-12-11T08:00:00+00:00", True),
    ("OKX to delist ICE spot trading pairs", "Deposits close on December 2, 2026.", None, False),
    ("Binance Will Delist EPIC on 2026-10-28", "", "2026-10-28T00:00:00+00:00", False),
    ("Bitget Will Delist X", "We will delist X/USDT at 1:00 PM (UTC) on December 11, 2026",
     "2026-12-11T13:00:00+00:00", True),
])
def test_effective_time(title, body, when, exact):
    parsed = ann.parse(title, body)
    assert (parsed["effective_at"], parsed["effective_time_known"]) == (when, exact)


def test_a_time_zone_label_is_not_a_coin():
    assert ann.parse("KuCoin Will Delist Token at 10:00 (UTC)")["tokens"] == []


def test_a_delisting_title_without_a_date_still_gets_its_article_read(monkeypatch):
    monkeypatch.setattr(ann, "get_text", lambda url: "<p>We will delist ICE/USDT at 8:00 am UTC on December 11, 2026</p>")
    item = {"exchange": "okx", "kind": "delisting", "title": "OKX to delist ICE spot trading pairs", "body": "",
            "url": "https://www.okx.com/help/a", "code": None}
    got = ann.with_body(item)
    assert ann.parse(got["title"], got["body"])["effective_at"] == "2026-12-11T08:00:00+00:00"


def test_an_article_that_fails_on_the_first_read_is_not_marked_seen():
    def enrich(item):
        raise OSError("525")

    new = {"1": {"exchange": "kucoin", "kind": "delisting", "id": "1", "title": "KuCoin Will Delist Multiple Tokens",
                 "body": "", "url": "u", "announced_at": None, "code": None}}
    assert signals.announcements("kucoin", None, new, NOW, enrich=enrich) == [] and new == {}


def test_a_refused_subscription_is_not_healthy():
    refusal = json.dumps({"channel": "announcement.summary_delisting", "event": "subscribe",
                          "error": {"code": 2, "message": "Unknown channel"}, "result": {"status": "fail"}})

    class Socket:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        async def send(self, text):
            pass

        async def recv(self):
            await asyncio.sleep(0.01)
            return refusal

    asyncio.run(listener.run(seconds=0.2, connect=lambda url: Socket()))
    health = poll_status.read_poll_status(listener.STATUS_FILE)["listen.gate"]
    assert health["ok"] is False and "Unknown channel" in health["error"]


def _memory(tmp_path):
    (tmp_path / "state").mkdir()
    (tmp_path / "event_log").mkdir()
    (tmp_path / "state" / "watch.maintenance.kraken.json").write_text(json.dumps({"state": {
        "old": {"title": "XION migration", "starts_at": "2026-12-03T15:00:00+00:00",
                "ends_at": "2026-12-20T00:00:00+00:00", "status": "in_progress"}}}))
    (tmp_path / "event_log" / "1.json").write_text(json.dumps([{
        "event_type": "DELISTING_ANNOUNCED", "exchange": "binance", "symbol": "EPIC", "base": "EPIC",
        "effective_at": "2026-12-14T00:00:00+00:00", "effective_time_known": False,
        "announced_at": "2026-12-05T08:00:00+00:00"}]))
    return tmp_path


def test_ongoing_is_not_upcoming_and_an_unknown_time_says_so(tmp_path):
    result = calendar.build(memory=_memory(tmp_path), now=NOW)
    assert [r["subject"] for r in result["ongoing"]] == ["XION migration"]
    [row] = result["upcoming"]
    assert row["subject"] == "EPIC" and row["time_known"] is False


def test_events_rows_fit_a_terminal_and_old_data_is_announced(tmp_path, monkeypatch, capsys):
    memory = _memory(tmp_path)
    monkeypatch.setattr(calendar, "_MEMORY", memory)
    status = tmp_path / "poll_status.json"
    status.write_text(json.dumps({"binance": {"ok": True, "polled_at": "2020-01-01T00:00:00+00:00"}}))
    monkeypatch.setattr(poll_status, "POLL_STATUS_FILE", status)
    assert cli.main(["events", "--days", "100000"]) == 0
    out = capsys.readouterr().out
    assert "PURANA DATA" in out and "ABHI CHAL RAHA" in out
    assert max(len(line) for line in out.splitlines() if line.startswith("  ")) <= 100


def test_okx_schedule_table_takes_the_earliest_row():
    body = ("Delisting time\nDORA/USDT\nOctober 3, 2026, 08:00 - 10:00 UTC\nICX/USDC\n"
            "September 30, 2026, 08:00 - 10:00 UTC")
    parsed = ann.parse("OKX to delist DORA and ICX spot trading pairs", body)
    assert (parsed["effective_at"], parsed["effective_time_known"]) == ("2026-09-30T08:00:00+00:00", True)


def test_a_local_time_zone_is_never_read_as_utc():
    parsed = ann.parse("OKX to delist ICE spot trading pairs",
                       "We will delist ICE/USDT on November 23, 2026, at 16:05 (UTC+8)")
    assert parsed["effective_time_known"] is False


def test_a_single_affected_pair_is_read():
    body = "we will be delisting the following USD spot trading pair.\nAffected trading pair\nAEON/USD\nExecution time"
    assert ann.parse("OKX to delist selected USD spot trading pair", body)["pairs"] == ["AEON/USD"]


def test_a_title_with_a_date_but_no_hour_gets_the_article_read(monkeypatch):
    monkeypatch.setattr(ann, "get_text", lambda url: "<p>KuCoin will delist Monero (XMR) at 8:00 on November 30, "
                        "2026 (UTC).</p><p>KuCoin Earn will delist XMR at 12:00 on November 30, 2026 (UTC).</p>")
    item = {"exchange": "kucoin", "kind": "delisting", "title": "KuCoin Will Delist Monero (XMR) on 2026-11-30",
            "body": "", "url": "https://www.kucoin.com/a", "code": None}
    got = ann.with_body(item)
    assert ann.parse(got["title"], got["body"])["effective_at"] == "2026-11-30T08:00:00+00:00"


def test_a_margin_close_that_mentions_margin_after_the_time_is_not_the_delisting():
    body = ("Positions will be closed: Bitget will close positions on December 4, 2026, 03:00 AM (UTC), cancel all "
            "pending orders in margin accounts.\n"
            "Bitget will delist the CRO/USDT spot trading pair on December 4, 2026, 10:00 AM (UTC).")
    parsed = ann.parse("Bitget Will Delist CRO/USDT Spot Trading Pair on December 4, 2026", body)
    assert parsed["effective_at"] == "2026-12-04T10:00:00+00:00"
