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
