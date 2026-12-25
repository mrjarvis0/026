"""A003 relay -> bus: each test names the rule or defect it guards."""
from agents.A003_DeFi_Flow_Intelligence.core import demo_data
from agents.A003_DeFi_Flow_Intelligence.store.db import Store
from bootstrap.relays.a003 import relay_once, to_envelope
from bootstrap.wire import build_store


def a003_store(path, **kw):
    s = Store(path)
    s.add_snapshots(demo_data.protocol_series("o", last_flow_mult=kw.get("flow", 0.6)))
    return s


def test_deviation_is_published_once_with_no_confidence_and_muted_maturity(tmp_path):
    bus = build_store(tmp_path / "bus.db")
    a003_store(tmp_path / "a.db")
    r1 = relay_once(bus, db_path=tmp_path / "a.db")
    r2 = relay_once(bus, db_path=tmp_path / "a.db")          # replay: duplicate, not a second fact
    assert r1.published >= 1 and not r1.rejected, r1.rejected
    assert r2.published == 0 and r2.duplicates == r1.published


def test_non_deviation_findings_are_never_published(tmp_path):
    bus = build_store(tmp_path / "bus.db")
    a003_store(tmp_path / "a.db", flow=1.0)                  # quiet market
    assert relay_once(bus, db_path=tmp_path / "a.db").published == 0


def test_missing_store_reports_health_not_events(tmp_path):
    r = relay_once(build_store(tmp_path / "bus.db"), db_path=tmp_path / "nope.db")
    assert r.published == 0 and r.health_updated == 1


def test_envelope_rejects_non_deviation():
    import pytest

    from orchestrator.event_bus.envelope import EnvelopeError
    from datetime import datetime, timezone
    with pytest.raises(EnvelopeError):
        to_envelope({"status": "none_observed", "detector": "DET-DEFI-FLOW-01"}, datetime.now(timezone.utc))


def test_scheduler_wrapper_polls_then_relays_each_cycle(monkeypatch, tmp_path):
    """Defect guarded: scheduled poll that never reaches the bus (or a wrapper that sleeps for real in tests)."""
    from agents.A003_DeFi_Flow_Intelligence import cli
    from bootstrap.relays import a003 as relay

    calls = []
    monkeypatch.setattr(cli, "poll", lambda p, n: calls.append("poll") or 0)
    monkeypatch.setattr(relay, "relay_once", lambda s, **k: calls.append("relay") or relay.RelayResult())
    monkeypatch.setattr(relay, "build_store", lambda *a, **k: None, raising=False)
    import bootstrap.wire as wire
    monkeypatch.setattr(wire, "build_store", lambda *a, **k: None)
    monkeypatch.setattr(cli.time, "sleep", lambda s: None)
    assert relay.main(["--cycles", "2"]) == 0
    assert calls == ["poll", "relay", "poll", "relay"]


def _incident_store(path, now):
    from agents.A003_DeFi_Flow_Intelligence.core.models import Provenance
    prov = Provenance("D146", "u", "2026-12-25T12:00:00+00:00", "h" * 64, "slowmist")
    r = {"name": "Old", "day": "2026-12-01", "usd": 5e6, "method": None, "text": "", "url": None, "alert_ms": None, "bridge": False}
    s = Store(path)
    s.add_incidents("slowmist", [r], now - 86400, prov, {})
    s.add_incidents("slowmist", [{**r, "name": "Onyx L1", "day": "2026-12-24", "usd": 17e6}], now, prov, {"onyx": "XCN"})
    return s


def test_a_hack_report_is_one_event_however_often_it_is_read_again(tmp_path):
    from bootstrap.relays.a003 import relay_incidents
    bus = build_store(tmp_path / "bus.db")
    now = int(bus.now().timestamp())
    _incident_store(tmp_path / "a.db", now)
    first = relay_incidents(bus, db_path=tmp_path / "a.db")
    assert (first.published, first.rejected) == (1, [])
    a = Store(tmp_path / "a.db")
    a.db.execute("UPDATE incident SET usd=12e6, fetched_at='2026-12-27T00:00:00+00:00'")   # corrected two days later
    a.db.commit()
    again = relay_incidents(bus, db_path=tmp_path / "a.db")
    assert (again.published, again.duplicates, again.rejected) == (0, 1, [])


def test_lists_that_were_not_read_are_bad_health_not_a_quiet_day(tmp_path):
    from bootstrap.relays.a003 import relay_incidents
    bus = build_store(tmp_path / "bus.db")
    s = _incident_store(tmp_path / "a.db", int(bus.now().timestamp()))
    relay_incidents(bus, db_path=tmp_path / "a.db")
    health = lambda: bus.health("A003:incidents")  # noqa: E731
    assert "not read" in str(health())
    for d in ("D146", "D007"):
        s.mark_observed(d, "incidents", int(bus.now().timestamp()))
    relay_incidents(bus, db_path=tmp_path / "a.db")
    assert "not read" not in str(health())


def test_the_librarian_keeps_what_a003_reports(tmp_path):
    """Defect guarded (found 2026-12-25): A003 published for weeks, and nothing of it reached the brain."""
    from bootstrap.consumers.librarian import run_once
    from bootstrap.relays.a003 import relay_incidents
    from brain.store import Brain
    bus, brain = build_store(tmp_path / "bus.db"), Brain(str(tmp_path / "brain.db"))
    _incident_store(tmp_path / "a.db", int(bus.now().timestamp()))
    relay_incidents(bus, db_path=tmp_path / "a.db")
    assert run_once(bus, brain).delivered == 1
    [event] = bus.read()
    assert brain.read("defi", f"event:{event['event_id']}", by="test")["data"]["metrics"]["coin"] == "XCN"
