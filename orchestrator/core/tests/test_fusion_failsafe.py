"""One test per way the review made the orchestrator say "allow" when it should not."""
from datetime import datetime, timedelta

import pytest

from orchestrator.core.fusion import HEALTH, fuse
from orchestrator.core.tests.test_fusion import NOW, UP, ago, event, healthy, regime
from orchestrator.event_bus import MessageBus
from orchestrator.event_bus.message import Message


@pytest.mark.parametrize("agent", ["A015", "A002", "T03"])
def test_a_dead_source_that_could_veto_means_hold(agent):
    h = healthy(**{HEALTH[agent]: {"ok": False, "last_ok_at": ago(days=3)}})
    a = fuse("BTC", UP, {}, h, NOW)
    assert a["new_entries"] == "hold" and any(agent in r for r in a["reasons"])


def test_no_health_at_all_means_hold():
    assert fuse("BTC", UP, {}, {}, NOW)["new_entries"] == "hold"


@pytest.mark.parametrize("agent", ["A005", "A003", "A001"])
def test_a_dead_context_only_source_is_a_gap_but_not_a_stop(agent):
    h = healthy(**{HEALTH[agent]: {"ok": False, "last_ok_at": ago(days=3)}})
    a = fuse("BTC", UP, {}, h, NOW)
    assert a["new_entries"] == "allow" and any(agent in g for g in a["gaps"])


def test_unreadable_pause_flags_mean_hold():
    a = fuse("BTC", UP, None, healthy(), NOW)
    assert a["new_entries"] == "hold" and "pause flags" in a["reasons"][0]


def test_a_later_revision_of_the_same_day_wins():
    first = dict(regime(1, "SMA50", True), seq=1)
    revised = dict(regime(2, "SMA50", False), seq=2)
    for order in ([first, revised], [revised, first]):
        assert fuse("BTC", order, {}, healthy(), NOW)["regime"] == "down"


def test_a_trend_verdict_older_than_two_days_is_unknown():
    assert fuse("BTC", [regime(1, "SMA50", True, day="2026-12-07")], {}, healthy(), NOW)["regime"] == "unknown"
    assert fuse("BTC", [regime(1, "SMA50", True, day="2026-12-08")], {}, healthy(), NOW)["regime"] == "up"


@pytest.mark.parametrize("damage", [
    lambda e: e["data"].pop("long"),
    lambda e: e["data"].update(long="yes"),
    lambda e: e.update(observed_at="not-a-date"),
    lambda e: e.update(observed_at=None),
])
def test_a_damaged_trend_event_is_a_gap_never_a_crash(damage):
    bad = regime(5, "SMA50", True)
    damage(bad)
    a = fuse("BTC", [bad], {}, healthy(), NOW)
    assert a["regime"] == "unknown" and any("unreadable" in g for g in a["gaps"])


def test_timestamps_without_a_timezone_are_read_as_utc():
    naive = NOW.replace(tzinfo=None) - timedelta(minutes=1)
    e = dict(regime(1, "SMA50", True), observed_at=naive.isoformat())
    h = {name: {"ok": True, "last_ok_at": naive.isoformat()} for name in HEALTH.values()}
    assert fuse("BTC", [e], {}, h, NOW)["new_entries"] == "allow"


def test_the_bus_itself_refuses_a_sender_that_is_not_an_agent():
    bus = MessageBus()
    bus.register("A002", lambda m: {"ok": 1})
    r = bus.send(Message(to="A002", type="task.query", sender="stranger"))
    assert (r.ok, r.status) == (False, "denied")
    assert bus.send(Message(to="A002", type="task.query")).ok                    # the orchestrator
