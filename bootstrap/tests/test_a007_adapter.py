"""Kernel wiring proof for A007: gated + budgeted on the bus, brain writes scoped to
`public_record`, and nothing it returns may alert."""
import pytest

from agents.A007_Public_Record_Intelligence.ingestion import dumps
from agents.A007_Public_Record_Intelligence.normalization.cleaner import (
    normalize_congress_row,
    normalize_insider_row,
)
from agents.A007_Public_Record_Intelligence.store.db import Store
from bootstrap.adapters import a007
from brain.access import AgentBrainView, NamespaceDenied
from brain.store import Brain
from orchestrator.event_bus import Message, MessageBus


def _store(path):
    s = Store(str(path))
    congress = [normalize_congress_row(r) for r in dumps.mock_congress_rows()]
    insiders = [normalize_insider_row(r) for r in dumps.mock_insider_rows()]
    s.add_congress(congress)
    s.add_insiders(insiders)
    for dataset, rows in (("congress-trades", congress), ("insider-transactions", insiders)):
        s.record_coverage({"dataset": dataset, "year": None, "endpoint": "https://x/latest.json",
                           "fetched_at": "2026-12-12T00:00:00+00:00", "source_id": "S119",
                           "response_hash": "h" * 64, "rows": len(rows)}, rows=rows, stored=len(rows))
    s.close()
    return str(path)


def _bus(**kw):
    bus = MessageBus()
    a007.register(bus, manifest=a007.load_manifest(), **kw)
    return bus


def test_a007_missing_store_returns_zero_not_fabricated(tmp_path):
    res = _bus().send(Message(to="A007", type="task.query",
                              payload={"db_path": str(tmp_path / "none.db")}))
    assert res.ok and res.payload["count"] == 0 and res.payload["findings"] == []


def test_a007_unobserved_store_cannot_determine_rather_than_report_nothing(tmp_path):
    """An empty-but-present store is not evidence of no filings. The adapter must say so
    instead of returning a clean zero (coverage_required_for_absence)."""
    db = tmp_path / "empty.db"
    Store(str(db)).close()
    res = _bus().send(Message(to="A007", type="task.query", payload={"db_path": str(db)}))
    assert res.ok and res.payload["coverage"] == "cannot_be_determined"
    assert res.payload["observed_datasets"] == []


def test_a007_returns_muted_findings_from_store(tmp_path):
    res = _bus().send(Message(to="A007", type="task.query",
                              payload={"db_path": _store(tmp_path / "a.db")}))
    assert res.ok and res.payload["count"] == 2            # one cluster, one correlation
    for f in res.payload["findings"]:
        assert f["alert_allowed"] is False and f["confidence"] == "withheld"
        assert f["evidence_urls"]


def test_a007_every_finding_reports_when_it_became_public(tmp_path):
    res = _bus().send(Message(to="A007", type="task.query",
                              payload={"db_path": _store(tmp_path / "a.db")}))
    assert all(f["known_at"] for f in res.payload["findings"])


def test_a007_coverage_intent_reports_the_observed_windows(tmp_path):
    res = _bus().send(Message(to="A007", type="task.query",
                              payload={"intent": "coverage", "db_path": _store(tmp_path / "a.db")}))
    assert res.ok
    assert sorted(res.payload["observed_datasets"]) == ["congress-trades", "insider-transactions"]
    assert res.payload["unusable"]["rows_without_side"] == 2    # the grant and the exercise


def test_a007_unknown_intent_is_an_error_not_an_empty_answer(tmp_path):
    res = _bus().send(Message(to="A007", type="task.query", payload={"intent": "please_trade"}))
    assert res.payload["error"] == "unknown intent"


def test_a007_execution_action_denied_by_gate():
    res = _bus().send(Message(to="A007", type="task.act",
                              action={"tool": "brain.write", "kind": "order"}))
    assert res.status == "denied" and not res.ok


def test_a007_brain_write_is_scoped_to_public_record(tmp_path):
    brain, manifest, bus = Brain(":memory:"), a007.load_manifest(), MessageBus()
    a007.register(bus, brain=brain, manifest=manifest)
    assert bus.send(Message(to="A007", type="task.query",
                            payload={"db_path": _store(tmp_path / "a.db")})).ok
    view = AgentBrainView(brain, "A007", manifest)
    assert view.read("public_record", "latest_records") is not None
    with pytest.raises(NamespaceDenied):
        view.write("trading", "x", {"n": 1})


def test_a007_writes_nothing_to_the_brain_when_it_found_nothing(tmp_path):
    """A record of "no findings" in the shared brain would read to another agent as an
    observed quiet window. Nothing observed, nothing written."""
    brain, bus = Brain(":memory:"), MessageBus()
    a007.register(bus, brain=brain, manifest=a007.load_manifest())
    db = tmp_path / "empty.db"
    Store(str(db)).close()
    assert bus.send(Message(to="A007", type="task.query", payload={"db_path": str(db)})).ok
    assert AgentBrainView(brain, "A007", a007.load_manifest()).read("public_record", "latest_records") is None
