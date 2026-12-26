"""The collectors of public data (A006 macro calendar, A009 flow view, A003 stablecoin supply and hack lists) run in their own lane, on their own cadence, and a failure of one does not stop the other."""
from datetime import datetime, timezone

import pytest

from live import supervisor as sup

NOW = datetime(2026, 12, 22, 8, 0, tzinfo=timezone.utc)


def test_the_flow_lane_owns_exactly_the_collectors_and_nothing_else_runs_them():
    assert set(sup.LANES["flow"]) == {"a006", "a009flow", "a003supply", "a003incidents"} and set(sup.LANES["flow"]) <= set(sup.JOB_NAMES)
    others = set().union(*(set(v) for k, v in sup.LANES.items() if k != "flow"))
    assert not (set(sup.LANES["flow"]) & others)
    assert sup.FLOW_EVERY_MIN >= 30 and sup.SUPPLY_EVERY_MIN >= 60   # the numbers only change on the hour; no point hammering Binance


def test_the_collectors_run_the_right_modules(monkeypatch):
    seen = []
    monkeypatch.setattr(sup, "run", lambda args, label, *a, **k: seen.append((args, label)) or True)
    sup.a006_macro(); sup.a009_flow(); sup.a003_supply(); sup.a003_incidents()
    assert seen == [(["bootstrap.relays.a006"], "A006 macro"), (["agents.A009_Technical_Pattern_Intelligence.cli", "flow"], "A009 flow"), (["agents.A003_DeFi_Flow_Intelligence.cli", "supply"], "A003 supply"),
                    (["bootstrap.relays.a003", "--incidents"], "A003 incidents")]


def test_a_flow_lane_tick_runs_each_once_and_a_failure_of_one_does_not_stop_the_other(monkeypatch):
    ran = []
    monkeypatch.setattr(sup, "a006_macro", lambda: ran.append("macro") or True)
    monkeypatch.setattr(sup, "a009_flow", lambda: ran.append("flow") or False)
    monkeypatch.setattr(sup, "a003_supply", lambda: ran.append("supply") or True)
    monkeypatch.setattr(sup, "a003_incidents", lambda: ran.append("incidents") or True)
    state = sup._fresh_state()
    sup.tick(state, NOW, clock=lambda: NOW, lane="flow")
    assert ran == ["macro", "flow", "supply", "incidents"]
    assert state["a009flow_fails"] == 1 and state["a003supply_fails"] == 0
    sup.tick(state, NOW, clock=lambda: NOW, lane="flow")      # the same minute: the good one is not due again, the failed one waits for its backoff
    assert ran == ["macro", "flow", "supply", "incidents"]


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
