"""Agents talk to each other only through the orchestrator: gated, budgeted, traced."""
import pytest

from orchestrator.core.conductor import Conductor
from orchestrator.event_bus import MessageBus


@pytest.fixture
def bus():
    b = MessageBus()
    b.register("A002", lambda m: {"heard": m.payload["intent"], "from": m.sender})
    b.register("T01", lambda m: {"position": "flat"})
    b.register("A015", lambda m: 1 / 0)
    return b


def test_one_agent_asks_another_through_the_orchestrator(bus):
    r = Conductor(bus).ask("T01", "A002", "stats")
    assert r.ok and r.payload == {"heard": "stats", "from": "T01"}
    assert any(e["from"] == "T01" and e["to"] == "A002" for e in bus.trace.replay(r.trace_id))


def test_an_unknown_sender_is_refused(bus):
    r = Conductor(bus).ask("stranger", "A002", "stats")
    assert (r.ok, r.status) == (False, "denied")


def test_asking_a_missing_agent_says_so(bus):
    assert Conductor(bus).ask("T01", "A006", "x").status == "no_handler"


def test_roll_call_asks_everyone_and_one_failure_does_not_stop_it(bus):
    out = Conductor(bus).roll_call({"A002": "stats", "A015": "latest_events", "T01": "status", "A006": "x"})
    assert [out[a]["ok"] for a in ("A002", "A015", "T01", "A006")] == [True, False, True, False]
    assert "ZeroDivisionError" in out["A015"]["answer"] and "flat" in out["T01"]["answer"]
