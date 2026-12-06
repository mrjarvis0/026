"""The state watcher and its four feeds. No network: fetchers are injected."""
import json
from datetime import datetime, timezone

import pytest

from agents.A015_Exchange_Listing_Delisting_Intelligence.core import event_log, filelock, watcher
from agents.A015_Exchange_Listing_Delisting_Intelligence.detectors import signals
from agents.A015_Exchange_Listing_Delisting_Intelligence.tools.sources import exchange_state as src

NOW = datetime(2026, 12, 4, tzinfo=timezone.utc)
FUTURE, PAST = "2026-12-14T08:00:00+00:00", "2026-11-01T00:00:00+00:00"


def run(name, state, kind, tmp_path, exchange="okx", **kw):
    return watcher.run_source(name, exchange, lambda: state, signals.DETECTORS[kind], state_dir=tmp_path / "s",
                              log_dir=tmp_path / "log", now=NOW, **kw)


def logged(tmp_path):
    return [r for p in sorted((tmp_path / "log").glob("*.json")) for r in json.loads(p.read_text())]


def test_schedule_baseline_reports_only_future_times_then_only_changes(tmp_path):
    first = run("okx.sched", {"A/USDT": FUTURE, "B/USDT": PAST, "C/USDT": None}, "schedule", tmp_path)
    assert first["baseline"] and [r["symbol"] for r in first["reports"]] == ["A/USDT"]
    assert first["reports"][0]["first_observation"] is True
    second = run("okx.sched", {"A/USDT": FUTURE, "B/USDT": PAST, "C/USDT": FUTURE}, "schedule", tmp_path)
    [r] = second["reports"]
    assert (r["event_type"], r["symbol"], r["effective_at"]) == ("DELISTING_SCHEDULED", "C/USDT", FUTURE)
    assert len(logged(tmp_path)) == 2


def test_risk_tag_added_and_removed_but_never_on_baseline(tmp_path):
    assert run("t", {"FOO": ["Monitoring"], "BAR": []}, "risk_tag", tmp_path)["reports"] == []
    reports = run("t", {"FOO": [], "BAR": ["Monitoring"]}, "risk_tag", tmp_path)["reports"]
    assert {(r["symbol"], tuple(r["tags_added"]), tuple(r["tags_removed"])) for r in reports} == {
        ("FOO", (), ("Monitoring",)), ("BAR", ("Monitoring",), ())}


def test_wallet_change_and_a_coin_vanishing_is_not_a_change(tmp_path):
    run("w", {"FOO": {"deposit": True, "withdraw": True}, "OLD": {"deposit": True, "withdraw": True},
              "BAR": {"deposit": True, "withdraw": True}}, "wallet", tmp_path)
    [r] = run("w", {"FOO": {"deposit": False, "withdraw": True}, "BAR": {"deposit": True, "withdraw": True}},
              "wallet", tmp_path)["reports"]
    assert (r["symbol"], r["deposit_enabled"], r["withdraw_enabled"]) == ("FOO", False, True)
    assert r["previous"] == {"deposit": True, "withdraw": True}


def test_failed_empty_or_truncated_fetch_keeps_the_state(tmp_path):
    good = {f"C{i}": [] for i in range(10)}
    run("t", good, "risk_tag", tmp_path)
    saved = (tmp_path / "s" / "t.json").read_text()

    def boom():
        raise OSError("down")

    for fetch in (boom, dict, lambda: {"C0": []}):
        res = watcher.run_source("t", "okx", fetch, signals.DETECTORS["risk_tag"], state_dir=tmp_path / "s",
                                 log_dir=tmp_path / "log", now=NOW)
        assert res["ok"] is False and res["error"]
    assert (tmp_path / "s" / "t.json").read_text() == saved and logged(tmp_path) == []


def test_state_does_not_advance_when_the_log_write_fails(tmp_path, monkeypatch):
    run("t", {"FOO": []}, "risk_tag", tmp_path)
    monkeypatch.setattr(event_log, "append_events", lambda *a, **k: (_ for _ in ()).throw(OSError("disk full")))
    assert run("t", {"FOO": ["ST"]}, "risk_tag", tmp_path)["ok"] is False
    monkeypatch.undo()
    assert len(run("t", {"FOO": ["ST"]}, "risk_tag", tmp_path)["reports"]) == 1


def _ann(ident, title, announced="2026-12-02T08:00:00+00:00"):
    return {"exchange": "okx", "kind": "delisting", "id": ident, "title": title, "url": "u",
            "announced_at": announced, "body": "", "code": None}


def test_new_announcements_only_one_report_per_asset_with_stable_ids(tmp_path):
    items = {"1": _ann("1", "OKX to delist ICE spot trading pairs")}
    assert run("a", items, "announcement", tmp_path, guard=False, keep_old=True)["reports"] == []
    items = {"2": _ann("2", "OKX to delist ZKJ and RVN spot trading pairs")}      # page rotated: '1' is gone
    reports = run("a", items, "announcement", tmp_path, guard=False, keep_old=True)["reports"]
    assert [(r["event_type"], r["symbol"], r["base"]) for r in reports] == [
        ("DELISTING_ANNOUNCED", "ZKJ", "ZKJ"), ("DELISTING_ANNOUNCED", "RVN", "RVN")]
    assert len({r["event_id"] for r in logged(tmp_path)}) == 2
    assert reports[0]["announced_at"] and reports[0]["url"] == "u"
    # an id seen before is never reported again, even after it left the page and came back
    assert run("a", {"1": _ann("1", "OKX to delist ICE spot trading pairs")}, "announcement", tmp_path,
               guard=False, keep_old=True)["reports"] == []


def test_baseline_announcement_with_a_future_effective_date_is_reported(tmp_path):
    items = {"1": _ann("1", "KuCoin Will Delist Monero (XMR) on 2026-12-30"),
             "2": _ann("2", "KuCoin Will Delist Monero (ABC) on 2026-11-30")}
    [r] = run("a", items, "announcement", tmp_path, guard=False, keep_old=True)["reports"]
    assert r["base"] == "XMR" and r["first_observation"] is True


def test_listing_and_pair_announcements(tmp_path):
    run("a", {"0": _ann("0", "x")}, "announcement", tmp_path, guard=False, keep_old=True)
    listing = {**_ann("5", "Binance Will List Monad (MON) with Seed Tag Applied"), "kind": "listing"}
    pair = _ann("6", "Bitget Will Delist CRO/USDT Spot Trading Pair on December 30, 2026")
    reports = run("a", {"5": listing, "6": pair}, "announcement", tmp_path, guard=False, keep_old=True)["reports"]
    assert [(r["event_type"], r["symbol"], r["scope"]) for r in reports] == [
        ("LISTING_ANNOUNCED", "MON", "asset"), ("DELISTING_ANNOUNCED", "CRO/USDT", "pair")]


# --- source normalisation (shapes captured live 2026-12-04) ------------------

def test_source_shapes(monkeypatch):
    responses = {
        "okx.com": {"data": [{"instId": "A-USDT", "expTime": "1797235200000"}, {"instId": "B-USDT", "expTime": ""}]},
        "get-products": {"data": [{"b": "FOO", "tags": ["Seed", "Monitoring"]}, {"b": "BAR", "tags": ["AI"]}]},
        "getNetworkCoinAll": {"data": [{"coin": "FOO", "depositAllEnable": False, "withdrawAllEnable": True,
                                        "trading": True}]},
        "gateio.ws/api/v4/spot/currencies": [{"currency": "FOO", "deposit_disabled": True,
                                              "withdraw_disabled": False, "delisted": False}],
    }
    monkeypatch.setattr(src, "get_json", lambda url, **_: next(v for k, v in responses.items() if k in url))
    assert src.schedules("okx") == {"A/USDT": "2026-12-14T08:00:00+00:00", "B/USDT": None}
    assert src.risk_tags("binance") == {"FOO": ["Monitoring"], "BAR": []}
    assert src.wallets("binance") == {"FOO": {"deposit": False, "withdraw": True}}
    assert src.wallets("gate") == {"FOO": {"deposit": False, "withdraw": True}}


def test_wrong_shape_raises(monkeypatch):
    monkeypatch.setattr(src, "get_json", lambda url, **_: {"data": []})
    with pytest.raises(ValueError):
        src.wallets("binance")


def test_source_symbols_are_upper_case_like_the_market_list(monkeypatch):
    monkeypatch.setattr(src, "get_json", lambda url, **_: {"data": [
        {"baseCoin": "rFTH", "quoteCoin": "USDT", "offTime": ""}]})
    assert list(src.schedules("bitget")) == ["RFTH/USDT"]


def test_event_file_is_named_when_written_not_when_the_fetch_started(tmp_path):
    # regression: the relay skips files named before its mark, so a slow fetch must not backdate its file
    started = datetime(2020, 1, 1, tzinfo=timezone.utc)
    run("t", {"FOO": []}, "risk_tag", tmp_path)
    watcher.run_source("t", "okx", lambda: {"FOO": ["ST"]}, signals.DETECTORS["risk_tag"], state_dir=tmp_path / "s",
                       log_dir=tmp_path / "log", now=started)
    [path] = (tmp_path / "log").glob("*.json")
    assert not path.name.startswith("2020")


# --- two processes on one source (the fast announcement check and a manual `watch`) ---------------------

def test_a_second_run_on_a_busy_source_waits_then_gives_up_without_touching_state(tmp_path, monkeypatch):
    monkeypatch.setattr(watcher, "LOCK_WAIT_S", 0.3)
    state = tmp_path / "s"
    state.mkdir()
    (state / "t.json.lock").write_text("held")
    result = run("t", {"FOO": []}, "risk_tag", tmp_path)
    assert result["ok"] is False and "busy" in result["error"] and not (state / "t.json").exists()


def test_a_lock_left_by_a_crashed_run_is_taken_over(tmp_path, monkeypatch):
    import os
    import time
    state = tmp_path / "s"
    state.mkdir()
    lock = state / "t.json.lock"
    lock.write_text("crashed")
    old = time.time() - filelock.STALE_S - 5
    os.utime(lock, (old, old))
    assert run("t", {"FOO": []}, "risk_tag", tmp_path)["ok"] is True
    assert not lock.exists()            # released again


def test_the_lock_is_released_after_a_failed_fetch(tmp_path):
    def boom():
        raise OSError("down")

    watcher.run_source("t", "okx", boom, signals.DETECTORS["risk_tag"], state_dir=tmp_path / "s",
                       log_dir=tmp_path / "log", now=NOW)
    assert not (tmp_path / "s" / "t.json.lock").exists()
