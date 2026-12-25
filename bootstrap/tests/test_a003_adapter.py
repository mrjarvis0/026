"""Kernel wiring proof for A003: gated + budgeted on the bus, brain writes scoped to `defi`."""
import pytest

from agents.A003_DeFi_Flow_Intelligence.core import demo_data
from agents.A003_DeFi_Flow_Intelligence.store.db import Store
from bootstrap.adapters import a003
from brain.access import AgentBrainView, NamespaceDenied
from brain.store import Brain
from orchestrator.event_bus import Message, MessageBus


def test_a003_empty_store_returns_zero_not_fabricated(tmp_path):
    bus = MessageBus()
    a003.register(bus, manifest=a003.load_manifest())
    res = bus.send(Message(to="A003", type="task.query", payload={"db_path": str(tmp_path / "none.db")}))
    assert res.ok and res.payload["count"] == 0 and res.payload["findings"] == []


def test_a003_returns_muted_findings_from_store(tmp_path):
    db = tmp_path / "a.db"
    s = Store(db)
    s.add_snapshots(demo_data.protocol_series("o", last_flow_mult=0.6))
    s.db.close()
    bus = MessageBus()
    a003.register(bus, manifest=a003.load_manifest())
    res = bus.send(Message(to="A003", type="task.query", payload={"db_path": str(db), "only_deviations": True}))
    assert res.ok and res.payload["count"] == 1
    f = res.payload["findings"][0]
    assert f["alert_allowed"] is False and f["confidence"] == "withheld" and f["status"] == "deviation"


def test_a003_execution_action_denied_by_gate():
    bus = MessageBus()
    a003.register(bus, manifest=a003.load_manifest())
    res = bus.send(Message(to="A003", type="task.act", action={"tool": "brain.write", "kind": "order"}))
    assert res.status == "denied" and not res.ok


def test_a003_brain_write_is_scoped_to_defi(tmp_path):
    db = tmp_path / "a.db"
    s = Store(db)
    s.add_snapshots(demo_data.protocol_series("o", last_flow_mult=0.6))
    s.db.close()
    brain, manifest, bus = Brain(":memory:"), a003.load_manifest(), MessageBus()
    a003.register(bus, brain=brain, manifest=manifest)
    assert bus.send(Message(to="A003", type="task.query", payload={"db_path": str(db)})).ok
    view = AgentBrainView(brain, "A003", manifest)
    assert view.read("defi", "latest_deviations") is not None
    with pytest.raises(NamespaceDenied):
        view.write("trading", "x", {"n": 1})


def test_the_bus_can_ask_for_hack_reports_without_running_the_heavy_detectors(tmp_path, monkeypatch):
    from agents.A003_DeFi_Flow_Intelligence.core.models import Provenance
    db, prov = tmp_path / "a.db", Provenance("D146", "u", "2026-12-25T12:00:00+00:00", "h" * 64, "slowmist")
    r = {"name": "Old", "day": "2026-12-01", "usd": 5e6, "method": None, "text": "", "url": None, "alert_ms": None, "bridge": False}
    s = Store(db)
    s.add_incidents("slowmist", [r], 1_798_100_000, prov, {})
    s.add_incidents("slowmist", [{**r, "name": "Onyx L1", "day": "2026-12-24"}], 1_798_200_000, prov, {})
    s.db.close()
    monkeypatch.setattr(a003, "run_all", lambda store: pytest.fail("ran every detector"))
    bus = MessageBus()
    a003.register(bus, manifest=a003.load_manifest())
    res = bus.send(Message(to="A003", type="task.query", payload={"intent": "incidents", "db_path": str(db), "now": 1_798_200_000}))
    assert res.ok and [f["metrics"]["name"] for f in res.payload["findings"]] == ["Onyx L1"]
