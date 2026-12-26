"""A006 on the bus: a result is one event, a dead source is bad health, and the brain keeps it. No network."""
import json
from datetime import timedelta

import pytest

from agents.A006_Macro_Econ_Intelligence.agenda import alone
from bootstrap.adapters import readers
from bootstrap.relays import a006 as relay
from bootstrap.wire import build_bus, build_store
from orchestrator.event_bus import Message


@pytest.fixture
def world(tmp_path):
    bus = build_store(tmp_path / "bus.db")
    now = bus.now()
    iso = lambda **d: (now + timedelta(**d)).isoformat()  # noqa: E731

    def rel(key, at, quiet=None, **f):
        fig = {"forecast": "0.3%", "previous": "0.2%", "actual": None, **f}
        return {"id": key, "group": key.split(":")[0], "day": key.split(":")[1], "at": at, "timed": True, "title": "US consumer prices (CPI)", "quiet": quiet, "moves": {"crypto": 2.1}, "note": None, "figures": {"Core CPI m/m": fig}}
    out = dict(actual="0.4%", surprise=.1, read_at=iso(hours=-1), result_from="https://api.bls.gov/publicAPI/v1/timeseries/data/")
    path = tmp_path / "calendar.json"
    state = {"schema": 1, "as_of": iso(minutes=-5), "sources": {"fed": {"error": None}}, "events": [
        rel("cpi:2026-01-01", iso(days=-30), **out), rel("cpi:2026-12-10", iso(hours=-2), quiet=[iso(hours=-3), iso(hours=1)], **out),
        rel("cpi:2027-01-13", iso(days=10), quiet=[iso(days=9), iso(days=11)])]}
    path.write_text(json.dumps(state), encoding="utf-8")
    return bus, path, state


def test_a_result_is_one_event_with_both_numbers_and_its_source(world):
    bus, path, _ = world
    first = relay.relay_once(bus, path)
    assert (first.published, first.rejected) == (1, []), "not the old one, not the one to come"
    again = relay.relay_once(bus, path)
    assert (again.published, again.duplicates) == (0, 1)
    [e] = bus.read()
    assert e["type"] == "a006.macro.release" and "0.4%, forecast 0.3%" in e["data"]["finding"] and e["confidence"] is None
    assert e["evidence"][0]["locator"].startswith("https://api.bls.gov/")


def test_a_source_that_failed_is_bad_health(world):
    bus, path, state = world
    state["sources"]["fed"]["error"] = "OSError: no line"
    path.write_text(json.dumps(state), encoding="utf-8")
    relay.relay_once(bus, path)
    assert "not read: fed" in str(bus.health("A006:calendar"))
    relay.relay_once(bus, path.with_name("none.json"))
    assert "no calendar yet" in str(bus.health("A006:calendar"))


def test_the_librarian_keeps_releases_in_macro(world, tmp_path):
    from bootstrap.consumers.librarian import run_once
    from brain.store import Brain
    bus, path, _ = world
    relay.relay_once(bus, path)
    brain = Brain(str(tmp_path / "brain.db"))
    assert run_once(bus, brain).delivered == 1
    [e] = bus.read()
    assert brain.read("macro", f"event:{e['event_id']}", by="test")["data"]["group"] == "cpi"


def test_the_bus_answers_what_comes_next_and_whether_it_is_quiet(world, monkeypatch):
    _, path, state = world
    monkeypatch.setattr(readers, "A006_CALENDAR", path)
    ask = lambda: build_bus().send(Message(to="A006", type="task.query", payload={"intent": "next_release"}))  # noqa: E731
    got = ask().payload
    assert got["next_that_moves_prices"]["id"] == "cpi:2027-01-13" and got["quiet_now"]["id"] == "cpi:2026-12-10"
    state["as_of"] = "2020-01-01T00:00:00+00:00"
    path.write_text(json.dumps(state), encoding="utf-8")
    assert "error" in ask().payload or not ask().ok


def test_one_run_looks_publishes_and_says_what_failed(world, monkeypatch, capsys, tmp_path):
    import bootstrap.wire as wire
    bus, path, _ = world
    real = relay.relay_once
    looked = {"changes": [], "failed": ["week: ValueError: changed"], "alive": True}
    monkeypatch.setattr(relay.agenda, "FILE", tmp_path / "x" / "calendar.json")
    monkeypatch.setattr(relay.agenda, "alone", lambda: alone(path))
    monkeypatch.setattr(relay.agenda, "follow", lambda: iter([looked]))
    monkeypatch.setattr(relay.wake, "renew", lambda events: "Windows task renewed: 12 times until 2027-02-17")
    monkeypatch.setattr(relay.context, "refresh", lambda: ["boe: OSError: no line"])
    monkeypatch.setattr(wire, "build_store", lambda: bus)
    monkeypatch.setattr(relay, "relay_once", lambda store: real(store, path))
    assert relay.main() == 0, "one dead list must not put the whole job into backoff"
    said = capsys.readouterr().out
    assert "FAILED week" in said and "published 1" in said and "FAILED boe" in said and "Windows task renewed" in said
    looked["alive"] = False
    assert relay.main() == 1
    with alone(path):
        assert relay.main() == 0
    assert "another look is running" in capsys.readouterr().out


def test_a_result_is_on_the_bus_before_the_wait_is_over(world, monkeypatch, capsys):
    """The run may stay for minutes; what it reads must not wait for its end."""
    import bootstrap.wire as wire
    bus, path, state = world
    real, seen = relay.relay_once, []
    result = {"kind": "result", "id": "cpi:2026-12-10", "figures": {"Core CPI m/m": {**state["events"][1]["figures"]["Core CPI m/m"], "seconds_after": 52}}}

    def looks():
        yield {"changes": [result], "failed": [], "alive": True}
        seen.append(len(bus.read()))
        yield {"changes": [], "failed": [], "alive": True}
    monkeypatch.setattr(relay.agenda, "alone", lambda: alone(path))
    monkeypatch.setattr(relay.agenda, "follow", looks)
    monkeypatch.setattr(relay.wake, "renew", lambda events: None)
    monkeypatch.setattr(relay.context, "refresh", lambda: [])
    monkeypatch.setattr(wire, "build_store", lambda: bus)
    monkeypatch.setattr(relay, "relay_once", lambda store: real(store, path))
    assert relay.main() == 0 and seen == [1]
    assert capsys.readouterr().out.strip().splitlines()[-1] == "[A006] RESULT cpi:2026-12-10 52 s after the release: Core CPI m/m 0.4% (expected 0.3%)", "the supervisor's log keeps the last line"
