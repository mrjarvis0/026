"""The seven early-warning facts: real reports from the real detectors -> valid envelopes -> flags."""
from datetime import datetime, timezone

import pytest

from agents.A015_Exchange_Listing_Delisting_Intelligence.core import event_log
from agents.A015_Exchange_Listing_Delisting_Intelligence.detectors import signals
from agents.A015_Exchange_Listing_Delisting_Intelligence.detectors.derivatives import detect_derivatives
from bootstrap import risk_flags
from bootstrap.consumers import risk_flagger
from bootstrap.relays import a015 as relay_a015
from bootstrap.tests.test_risk_flagger import status
from orchestrator.event_bus.envelope import load_schemas, validate_event
from orchestrator.event_bus.store import EventStore
from orchestrator.event_bus.tests.helpers import FakeClock

NOW = datetime(2026, 12, 4, 12, tzinfo=timezone.utc)
FUTURE = "2026-12-14T08:00:00+00:00"


def _ann(ident, title, kind="delisting", exchange="binance"):
    return {"exchange": exchange, "kind": kind, "id": ident, "title": title, "url": f"https://x/{ident}",
            "announced_at": "2026-12-04T08:00:00+00:00", "body": "", "code": None}


def real_reports():
    """One report of every new kind, as the detectors build them (with ids as the event log stamps them)."""
    reports = (
        signals.announcements("binance", {}, {"1": _ann("1", "Binance Will Delist EPIC on 2026-12-18"),
                                              "2": _ann("2", "Binance Will List Monad (MON)", "listing")}, NOW)
        + signals.schedule("okx", None, {"NAVX/USDT": FUTURE}, NOW)
        + signals.risk_tag("binance", {"FTT": []}, {"FTT": ["Monitoring"]}, NOW)
        + signals.wallet("gate", {"SEI": {"deposit": True, "withdraw": True}},
                         {"SEI": {"deposit": True, "withdraw": False}}, NOW)
        + signals.listing_schedule("gate", None, {"NEW/USDT": FUTURE}, NOW)
        + signals.maintenance("kraken", {}, {"m1": {"title": "Order entry", "starts_at": FUTURE, "ends_at": FUTURE,
                                                    "status": "scheduled"}}, NOW)
        + detect_derivatives("okx", {"OLD/USDT:USDT": {"active": True}}, {"NEW/USDT:USDT": {"active": True}}, "swap|x"))
    return [{**r, "observed_at": NOW.isoformat(), "old_snapshot_at": "2026-12-04T11:45:00+00:00",
             "event_id": event_log.event_id("t", r["exchange"], r["event_type"], r["symbol"])} for r in reports]


@pytest.fixture
def manifests():
    return {"A015": relay_a015_manifest()}


def relay_a015_manifest():
    from bootstrap.adapters import a015 as adapter
    return adapter.load_manifest()


def test_every_new_report_kind_makes_a_valid_envelope(manifests):
    envelopes = [relay_a015.to_envelope(r, relay_a015.manifest_detector_maturity()) for r in real_reports()]
    for env in envelopes:
        validate_event(env, load_schemas(), manifests)
        promoted = env["type"] == "a015.delisting.announced" and env["data"]["exchange"] == "binance"
        assert env["untrusted"] is True and env["detector"]["maturity"] == ("validated" if promoted else "implemented")
    assert {e["type"] for e in envelopes} == {
        "a015.delisting.announced", "a015.listing.announced", "a015.delisting.scheduled",
        "a015.market.risk_tag_changed", "a015.wallet.status_changed", "a015.derivative.listed",
        "a015.derivative.delisted", "a015.listing.scheduled", "a015.exchange.maintenance"}


def test_provenance_matches_how_the_fact_was_seen():
    by_type = {e["type"]: e for e in
               (relay_a015.to_envelope(r, {}) for r in real_reports())}
    ann = by_type["a015.delisting.announced"]
    assert ann["subject"] == "asset:binance:EPIC" and ann["event_time"] == "2026-12-04T08:00:00+00:00"
    assert ann["evidence"][0]["locator"] == "https://x/1" and ann["coverage"]["complete"] is False
    assert by_type["a015.delisting.scheduled"]["subject"] == "market:okx:NAVX/USDT"
    assert by_type["a015.wallet.status_changed"]["evidence"][0]["source"] == "exchange-api:gate"
    assert by_type["a015.derivative.listed"]["coverage"]["note"] == "swap only"


def test_every_manifest_detector_has_an_event_type():
    detectors = {key for key in relay_a015.manifest_detector_maturity() if "@" not in key}
    assert detectors - {"ANNOUNCED_LISTING"} == set(relay_a015.EVENT_TYPES)


@pytest.fixture
def store(tmp_path, manifests):
    return EventStore(tmp_path / "bus.db", manifests=manifests, clock=FakeClock())


def publish(store, **kind):
    for report in real_reports():
        if all(report.get(k) == v for k, v in kind.items()):
            store.publish(relay_a015.to_envelope(report, {}))


def test_an_announced_binance_delisting_blocks_new_entries(store, tmp_path):
    path = tmp_path / "flags.json"
    publish(store, event_type="DELISTING_ANNOUNCED")
    risk_flagger.run_once(store, path)
    flag = risk_flags.load_flags(path)["market:binance:EPIC/USDT"]
    assert flag["expires_at"] is None and flag["reason"] == "delisting announced by the exchange"


def test_a_trading_status_does_not_lift_an_announced_delisting(store, tmp_path):
    path = tmp_path / "flags.json"
    publish(store, event_type="DELISTING_ANNOUNCED")
    event = status(7, "TRADING", symbol="EPIC/USDT")
    store.publish(event)
    risk_flagger.run_once(store, path)
    assert "market:binance:EPIC/USDT" in risk_flags.load_flags(path)


def test_listing_news_and_other_exchanges_set_no_flag(store, tmp_path):
    path = tmp_path / "flags.json"
    publish(store, event_type="LISTING_ANNOUNCED")
    publish(store, event_type="DELISTING_SCHEDULED")
    risk_flagger.run_once(store, path)
    assert risk_flags.load_flags(path) == {}
