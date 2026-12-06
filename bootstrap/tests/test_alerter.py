"""The alert path is gated by maturity: nothing from an unvalidated detector gets through."""
import json

import pytest

from bootstrap.consumers import alerter
from bootstrap.relays import a015 as relay_a015
from bootstrap.tests.test_relay_a015_signals import manifests, real_reports  # noqa: F401 (fixture)
from orchestrator.event_bus.store import EventStore
from orchestrator.event_bus.tests.helpers import FakeClock


@pytest.fixture
def store(tmp_path, manifests):  # noqa: F811
    return EventStore(tmp_path / "bus.db", manifests=manifests, clock=FakeClock())


def publish(store, maturity):
    for r in real_reports():
        if r["event_type"] == "DELISTING_ANNOUNCED":
            store.publish(relay_a015.to_envelope(r, maturity))


def run(store, tmp_path):
    sent = []
    alerter.run_once(store, tmp_path / "alerts.jsonl", send=sent.extend)
    try:
        rows = [json.loads(x) for x in (tmp_path / "alerts.jsonl").read_text().splitlines()]
    except OSError:
        rows = []
    return rows, sent


def test_an_implemented_detector_never_alerts(store, tmp_path):
    publish(store, {"DELISTING_ANNOUNCED": "implemented"})
    assert run(store, tmp_path) == ([], [])


def test_validated_for_one_exchange_alerts_for_that_exchange_only(store, tmp_path):
    maturity = {"DELISTING_ANNOUNCED": "implemented", "DELISTING_ANNOUNCED@binance": "validated"}
    publish(store, maturity)
    rows, _ = run(store, tmp_path)
    assert [r["maturity"] for r in rows] == ["validated"] and "binance delisting.announced EPIC" in rows[0]["text"]
    other = {**real_reports()[0], "exchange": "okx", "event_id": "evt_" + "9" * 16}
    assert relay_a015.to_envelope(other, maturity)["detector"]["maturity"] == "implemented"


def test_only_the_measured_detector_on_the_measured_exchange_is_promoted():
    grades = relay_a015.manifest_detector_maturity()
    assert {k: v for k, v in grades.items() if v != "implemented"} == {"DELISTING_ANNOUNCED@binance": "validated"}


def test_validated_for_in_a_manifest_becomes_a_per_exchange_grade(monkeypatch):
    from bootstrap.adapters import a015 as adapter
    monkeypatch.setattr(adapter, "load_manifest", lambda *a: {"evidence": {"detectors": [
        {"id": "DELISTING_ANNOUNCED", "maturity": "validated", "validated_for": ["binance"]}]}})
    assert relay_a015.manifest_detector_maturity() == {
        "DELISTING_ANNOUNCED": "implemented", "DELISTING_ANNOUNCED@binance": "validated"}
