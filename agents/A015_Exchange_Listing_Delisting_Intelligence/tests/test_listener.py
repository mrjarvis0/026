"""The Gate announcement push feed. Messages captured 2026-12-05; no network."""
import asyncio
import json

from agents.A015_Exchange_Listing_Delisting_Intelligence.core import event_log, poll_status
from agents.A015_Exchange_Listing_Delisting_Intelligence.tools import listener


def message(channel, title, n, brief=""):
    return json.dumps({"channel": f"announcement.{channel}", "event": "update", "result": {
        "lang": "en", "origin_url": f"https://www.gate.io/article/{n}", "title": title, "brief": brief,
        "published_at": 1796282836}})


def logged():
    files = sorted(event_log.EVENT_LOG_DIR.glob("*.json"))
    return [r for p in files for r in json.loads(p.read_text())]


def test_first_message_is_a_baseline_then_new_notices_become_events():
    listener.handle(message("summary_delisting", "Gate Will Delist OLD", 1))
    assert logged() == []
    listener.handle(message("summary_delisting", "Gate Will Delist FOO and BAR", 2))
    assert [(r["event_type"], r["exchange"], r["base"]) for r in logged()] == [
        ("DELISTING_ANNOUNCED", "gate", "FOO"), ("DELISTING_ANNOUNCED", "gate", "BAR")]
    assert logged()[0]["url"] == "https://www.gate.io/article/2"
    listener.handle(message("summary_delisting", "Gate Will Delist FOO and BAR", 2))     # resent on reconnect
    assert len(logged()) == 2


def test_futures_notices_and_noise_are_ignored():
    for n, text in enumerate(("Gate Will Delist OLD", "Gate Will Delist CATE, PTB and 9 Other Tokens Perpetuals")):
        listener.handle(message("summary_delisting", text, n))
    listener.handle("not json")
    listener.handle(json.dumps({"channel": "announcement.summary_delisting", "event": "subscribe",
                                "result": {"status": "success"}}))
    listener.handle(message("summary_fee", "Gate Will Delist FEE", 9))
    assert logged() == []


class FakeSocket:
    def __init__(self, messages):
        self.messages, self.sent = list(messages), []

    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        return False

    async def send(self, text):
        self.sent.append(json.loads(text))

    async def recv(self):
        if self.messages:
            return self.messages.pop(0)
        await asyncio.sleep(3600)


def test_run_subscribes_both_channels_records_health_and_stops_on_time(monkeypatch):
    socket = FakeSocket([message("summary_listing", "Gate Will List Foo (FOO)", 1)])
    assert asyncio.run(listener.run(seconds=0.3, connect=lambda url: socket)) == 0
    assert [m["channel"] for m in socket.sent] == ["announcement.summary_listing", "announcement.summary_delisting"]
    health = poll_status.read_poll_status(listener.STATUS_FILE)["listen.gate"]
    assert health["ok"] is True and health["spot_markets"] == 1


def test_a_dead_connection_is_recorded_as_failed():
    def refuse(url):
        raise OSError("no route")

    assert asyncio.run(listener.run(seconds=0.2, connect=refuse)) == 1
    health = poll_status.read_poll_status(listener.STATUS_FILE)["listen.gate"]
    assert health["ok"] is False and "no route" in health["error"]
