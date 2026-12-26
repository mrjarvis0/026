"""The collectors of public data (A009 flow view, A003 stablecoin supply and hack lists) run in their own lane, on their own cadence, and a failure of one does not stop the other."""
from datetime import datetime, timezone

import pytest

from live import supervisor as sup

NOW = datetime(2026, 12, 22, 8, 0, tzinfo=timezone.utc)


def test_the_flow_lane_owns_exactly_the_collectors_and_nothing_else_runs_them():
    assert set(sup.LANES["flow"]) == {"a009flow", "a003supply", "a003incidents"} and set(sup.LANES["flow"]) <= set(sup.JOB_NAMES)
    others = set().union(*(set(v) for k, v in sup.LANES.items() if k != "flow"))
    assert not (set(sup.LANES["flow"]) & others)
    assert sup.FLOW_EVERY_MIN >= 30 and sup.SUPPLY_EVERY_MIN >= 60   # the numbers only change on the hour; no point hammering Binance


def test_the_collectors_run_the_right_modules(monkeypatch):
    seen = []
    monkeypatch.setattr(sup, "run", lambda args, label, *a, **k: seen.append((args, label)) or True)
    sup.a009_flow(); sup.a003_supply(); sup.a003_incidents()
    assert seen == [(["agents.A009_Technical_Pattern_Intelligence.cli", "flow"], "A009 flow"), (["agents.A003_DeFi_Flow_Intelligence.cli", "supply"], "A003 supply"),
                    (["bootstrap.relays.a003", "--incidents"], "A003 incidents")]


def test_a_flow_lane_tick_runs_each_once_and_a_failure_of_one_does_not_stop_the_other(monkeypatch):
    ran = []
    monkeypatch.setattr(sup, "a009_flow", lambda: ran.append("flow") or False)
    monkeypatch.setattr(sup, "a003_supply", lambda: ran.append("supply") or True)
    monkeypatch.setattr(sup, "a003_incidents", lambda: ran.append("incidents") or True)
    state = sup._fresh_state()
    sup.tick(state, NOW, clock=lambda: NOW, lane="flow")
    assert ran == ["flow", "supply", "incidents"]
    assert state["a009flow_fails"] == 1 and state["a003supply_fails"] == 0
    sup.tick(state, NOW, clock=lambda: NOW, lane="flow")      # the same minute: the good one is not due again, the failed one waits for its backoff
    assert ran == ["flow", "supply", "incidents"]


def test_other_lanes_do_not_touch_the_collectors(monkeypatch):
    monkeypatch.setattr(sup, "a006_macro", lambda: pytest.fail("macro ran in another lane"))
    monkeypatch.setattr(sup, "a009_flow", lambda: pytest.fail("flow ran in another lane"))
    monkeypatch.setattr(sup, "a003_supply", lambda: pytest.fail("supply ran in another lane"))
    monkeypatch.setattr(sup, "a003_incidents", lambda: pytest.fail("incidents ran in another lane"))
    for name in ("a002_scan", "a003_cycle", "a001_ingest", "a015_poll", "a015_watch", "a015_fast", "a015_listen", "a015_outcomes", "bus_cycle", "bus_prune"):
        monkeypatch.setattr(sup, name, lambda: True)
    state = sup._fresh_state()
    for lane in ("slow", "fast", "quick"):
        sup.tick(state, NOW, clock=lambda: NOW, lane=lane)


def test_a_release_is_waited_for_in_a_lane_of_its_own(monkeypatch):
    """A006 may wait half an hour for a figure: nothing else may stand behind it, and nothing may make it late."""
    assert sup.LANES["macro"] == ("a006",) and not any("a006" in v for k, v in sup.LANES.items() if k != "macro")
    seen = []
    monkeypatch.setattr(sup, "run", lambda args, label, timeout=None, **k: seen.append((args, timeout)) or True)
    state = sup._fresh_state()
    sup.tick(state, NOW, clock=lambda: NOW, lane="macro")
    assert seen == [(["bootstrap.relays.a006"], sup.MACRO_TIMEOUT_SEC)]
    from agents.A006_Macro_Econ_Intelligence import agenda
    assert sup.MACRO_EVERY_MIN * 60 < agenda.LEAD, "a look always starts before the release it must wait for"
    assert sup.MACRO_TIMEOUT_SEC > agenda.LEAD + agenda.STAY, "and is not cut off while it waits"


def test_a_waiting_macro_lane_is_not_a_dead_supervisor():
    from datetime import timedelta
    ago = lambda **d: (NOW - timedelta(**d)).isoformat()  # noqa: E731
    fresh = {f"heartbeat_{lane}": ago(seconds=5) for lane in sup.LANES}
    assert sup.is_stale({**fresh, "heartbeat_macro": ago(minutes=40)}, NOW) is False
    assert sup.is_stale({**fresh, "heartbeat_macro": ago(minutes=60)}, NOW) is True and sup.is_stale({**fresh, "heartbeat_flow": ago(minutes=40)}, NOW) is True
