"""Scheduled listings, maintenance, stale snapshots and the events calendar. No network."""
import json
import os
from datetime import datetime, timedelta, timezone

import pytest

from agents.A015_Exchange_Listing_Delisting_Intelligence.core import calendar, watcher
from agents.A015_Exchange_Listing_Delisting_Intelligence.detectors import signals
from agents.A015_Exchange_Listing_Delisting_Intelligence.tools import ccxt_market_poller as poller
from agents.A015_Exchange_Listing_Delisting_Intelligence.tools.sources import exchange_state as src

NOW = datetime(2026, 12, 5, 12, tzinfo=timezone.utc)
SOON, LATER, PAST = "2026-12-06T08:00:00+00:00", "2026-12-14T08:00:00+00:00", "2026-11-01T00:00:00+00:00"


def run(name, state, kind, tmp_path, **kw):
    return watcher.run_source(name, "kraken", lambda: state, signals.DETECTORS[kind], state_dir=tmp_path / "s",
                              log_dir=tmp_path / "log", now=NOW, **kw)


def window(title, starts, ends, status="scheduled"):
    return {"title": title, "starts_at": starts, "ends_at": ends, "status": status}


def test_scheduled_listing_only_when_it_is_still_ahead(tmp_path):
    [r] = run("ls", {"NEW/USDT": SOON, "OLD/USDT": PAST, "X/USDT": None}, "listing_schedule", tmp_path)["reports"]
    assert (r["event_type"], r["symbol"], r["effective_at"]) == ("LISTING_SCHEDULED", "NEW/USDT", SOON)


def test_maintenance_new_and_changed_status_but_not_finished_ones_at_first(tmp_path):
    first = run("m", {"a": window("API upgrade", SOON, LATER), "b": window("done", PAST, PAST, "completed")},
                "maintenance", tmp_path, guard=False, allow_empty=True)
    assert [(r["symbol"], r["first_observation"]) for r in first["reports"]] == [("a", True)]
    second = run("m", {"a": window("API upgrade", SOON, LATER, "in_progress")}, "maintenance", tmp_path,
                 guard=False, allow_empty=True)
    [r] = second["reports"]
    assert (r["event_type"], r["status"], r["title"]) == ("MAINTENANCE", "in_progress", "API upgrade")


def test_no_maintenance_at_all_is_a_good_read(tmp_path):
    result = run("m", {}, "maintenance", tmp_path, guard=False, allow_empty=True)
    assert result["ok"] and result["reports"] == []


def test_maintenance_and_listing_shapes(monkeypatch):
    replies = {
        "status.kraken.com": {"scheduled_maintenances": [{"id": "m1", "name": "Order entry", "status": "scheduled",
                              "scheduled_for": "2026-12-06T08:00:00Z", "scheduled_until": "2026-12-06T09:00:00Z"}]},
        "okx.com/api/v5/system": {"code": "0", "data": [{"title": "Upgrade", "state": "scheduled",
                                  "begin": "1796544000000", "end": "1796547600000"}]},
        "binance.com/sapi": {"status": 0, "msg": "normal"},
        "currency_pairs": [{"base": "FOO", "quote": "USDT", "buy_start": 1796544000},
                           {"base": "BAR", "quote": "USDT", "buy_start": 0}],
    }
    monkeypatch.setattr(src, "get_json", lambda url, **_: next(v for k, v in replies.items() if k in url))
    assert src.maintenance("kraken") == {"m1": window("Order entry", "2026-12-06T08:00:00+00:00",
                                                      "2026-12-06T09:00:00+00:00")}
    [only] = src.maintenance("okx").values()
    assert only["title"] == "Upgrade" and only["starts_at"] == "2026-12-06T08:00:00+00:00"
    assert src.maintenance("binance") == {}
    assert src.listing_schedules("gate") == {"FOO/USDT": "2026-12-06T08:00:00+00:00", "BAR/USDT": None}
    monkeypatch.setattr(src, "get_json", lambda url, **_: {"page": {}})
    with pytest.raises(ValueError):
        src.maintenance("kraken")           # no list at all is not the same as an empty list


def test_a_snapshot_too_old_to_date_changes_is_a_new_baseline(tmp_path, monkeypatch):
    monkeypatch.setattr(poller, "_SNAPSHOT_DIR", tmp_path)

    class Fake:
        def fetch_markets(self):
            return [{"symbol": "NEW/USDT", "type": "spot", "active": True}]

    monkeypatch.setattr(poller, "_init_exchange", lambda eid: Fake())
    path = tmp_path / "gate.json"
    path.write_text(json.dumps({"OLD/USDT": {"symbol": "OLD/USDT", "type": "spot"}}))
    old = (datetime.now(timezone.utc) - timedelta(days=30)).timestamp()
    os.utime(path, (old, old))
    result = poller.poll_exchange("gate")
    assert result["baseline"] and result["changes"] == [] and list(json.loads(path.read_text())) == ["NEW/USDT"]


def _memory(tmp_path):
    state, log = tmp_path / "state", tmp_path / "event_log"
    state.mkdir()
    log.mkdir()
    (state / "watch.schedule.okx.json").write_text(json.dumps({"state": {"NAVX/USDT": LATER, "OLD/USDT": PAST}}))
    (state / "watch.listing_schedule.gate.json").write_text(json.dumps({"state": {"NEW/USDT": SOON}}))
    (state / "watch.maintenance.kraken.json").write_text(json.dumps(
        {"state": {"m": window("Order entry", SOON, LATER)}}))
    (log / "1.json").write_text(json.dumps([
        {"event_type": "DELISTING_ANNOUNCED", "exchange": "binance", "symbol": "EPIC", "base": "EPIC",
         "effective_at": LATER, "announced_at": "2026-12-05T08:00:00+00:00", "observed_at": NOW.isoformat(),
         "url": "u"},
        {"event_type": "WALLET_STATUS_CHANGED", "exchange": "gate", "symbol": "SEI", "deposit_enabled": False,
         "withdraw_enabled": True, "observed_at": (NOW - timedelta(days=1)).isoformat()},
        {"event_type": "NEW_LISTING", "exchange": "okx", "symbol": "ABC/USDT",
         "observed_at": (NOW - timedelta(days=20)).isoformat()}]))
    return tmp_path


def test_calendar_upcoming_in_time_order_and_recent_within_days(tmp_path):
    result = calendar.build(memory=_memory(tmp_path), now=NOW, days=7)
    assert [(r["at"], r["exchange"], r["what"], r["subject"]) for r in result["upcoming"]] == [
        (SOON, "gate", "listing opens", "NEW/USDT"), (SOON, "kraken", "maintenance", "Order entry"),
        (LATER, "binance", "delisting", "EPIC"), (LATER, "okx", "delisting", "NAVX/USDT")]
    assert [r["subject"] for r in result["recent"]] == ["EPIC", "SEI"]
    assert result["recent"][1]["detail"] == "deposit off, withdraw on"


def test_calendar_filters_by_coin_and_exchange(tmp_path):
    memory = _memory(tmp_path)
    assert [r["subject"] for r in calendar.build(memory=memory, now=NOW, coin="navx")["upcoming"]] == ["NAVX/USDT"]
    only = calendar.build(memory=memory, now=NOW, exchange="binance")
    assert {r["exchange"] for r in only["upcoming"] + only["recent"]} == {"binance"}
