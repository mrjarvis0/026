"""A005 relay -> bus (Task 7): each test names the rule or defect it guards."""
import json
from datetime import datetime, timedelta

import pytest

from bootstrap import relay
from bootstrap.relays import a005 as relay_a005
from bootstrap.relays.a005 import EVENT_TYPES, relay_once, to_envelope
from bootstrap.wire import build_store
from orchestrator.event_bus.envelope import EnvelopeError

OBSERVED = "2026-11-04T10:00:05+00:00"
FILE_1 = "20261104T100005000000-000-a005.json"
FILE_2 = "20261104T100505000000-000-a005.json"


def report(kind="VOLUME_BURST", n=1, **over):
    measured = ({"volume_burst_z": 6.2} if kind.endswith("_BURST")
                else {"spread_bps": 9.0, "spread_bps_median_15m": 2.0})
    base = {"event_type": kind, "symbol": "BTC/USDT", "observed_at": OBSERVED,
            "measured": measured, "event_id": f"evt_{n:016x}", "observed_window_s": 300}
    return {**base, **over}


@pytest.fixture
def store(tmp_path):
    return build_store(tmp_path / "bus.db")          # the REAL manifests and schemas


@pytest.fixture
def log_dir(tmp_path):
    d = tmp_path / "event_log"
    d.mkdir()
    return d


def write_events(log_dir, name, reports):
    (log_dir / name).write_text(json.dumps(reports), encoding="utf-8")


def snapshot(tmp_path, *, state="live", as_of):
    path = tmp_path / "live.json"
    path.write_text(json.dumps({"schema": 1, "as_of": as_of, "feed": {"state": state}}), encoding="utf-8")
    return path


def kw(tmp_path, log_dir):
    return dict(event_log_dir=log_dir, snapshot_path=tmp_path / "none.json", detector_maturity={})


# ---- pure mapping -----------------------------------------------------------------------------

@pytest.mark.parametrize("kind", sorted(EVENT_TYPES))
def test_envelope_validates_against_schema_and_manifest(store, kind):
    env = to_envelope(report(kind), {})
    store.validate(env)                                           # real schema + real A005 manifest
    assert env["type"] == EVENT_TYPES[kind] and env["source"] == "A005"
    assert env["subject"] == "market:binance:BTC/USDT"
    assert env["confidence"] is None and env["untrusted"] is True
    assert env["detector"]["id"] == {"LIQUIDITY_THIN": "DET-MKT-THIN-01", "OPEN_INTEREST_JUMP": "DET-MKT-OIJUMP-01"}.get(kind, "DET-MKT-BURST-01")
    assert env["detector"]["maturity"] == "implemented" and env["detector"]["ceiling"] is None
    if kind != "OPEN_INTEREST_JUMP":  # that one comes from a list, see below
        assert env["evidence"][0] == {"source": "binance.ws:kline_1s+depth20", "locator": "symbol:BTC/USDT",
                                      "retrieved_at": OBSERVED}
        assert env["coverage"] == {"complete": True, "as_of": OBSERVED, "lag_s": None, "note": "live 1 s feed"}
    assert env["data"] == {"symbol": "BTC/USDT", "measured": report(kind)["measured"],
                           "observed_window_s": 300}                           # nothing invented


@pytest.mark.parametrize("window, complete", [(300, True), (299, False), (None, False)])
def test_coverage_is_complete_only_for_a_fully_observed_window(window, complete):
    # audit G3: every event used to claim coverage complete, even straight after a reconnect
    env = to_envelope(report(observed_window_s=window), {})
    assert env["coverage"]["complete"] is complete


def test_old_event_files_still_relay_under_their_old_type():
    old = report("VOLATILITY_BURST")
    del old["observed_window_s"]
    env = to_envelope(old, {})
    assert env["type"] == "a005.market.volatility_burst" and env["coverage"]["complete"] is False
    assert to_envelope(report(), {})["type"] == "a005.market.volume_burst"


def test_a_jump_of_open_interest_names_its_own_source_and_coverage():
    """It comes from a 30-day list, not from the live feed: 'observed window not recorded' would be wrong."""
    full = to_envelope(report("OPEN_INTEREST_JUMP", measured={"oi_change_24h_pct": 29.5, "samples": 340}), {})
    assert full["type"] == "a005.market.open_interest_jump" and full["coverage"]["complete"] is True
    assert full["evidence"][0]["source"] == "binance.rest:openInterestHist"
    assert to_envelope(report("OPEN_INTEREST_JUMP", measured={"samples": 12}), {})["coverage"]["complete"] is False


def test_detector_maturity_comes_from_the_manifest_map():
    assert to_envelope(report(), {"DET-MKT-BURST-01": "validated"})["detector"]["maturity"] == "validated"


@pytest.mark.parametrize("missing", ["symbol", "measured", "event_id", "observed_at"])
def test_report_missing_a_required_field_is_rejected(missing):
    bad = report()
    del bad[missing]
    with pytest.raises(EnvelopeError):
        to_envelope(bad, {})


def test_unknown_event_type_is_rejected():
    with pytest.raises(EnvelopeError):
        to_envelope(report("MYSTERY"), {})


def test_manifest_maturity_is_read_from_the_a005_manifest():
    assert set(relay_a005.manifest_detector_maturity()) == {"DET-MKT-BURST-01", "DET-MKT-THIN-01", "DET-MKT-OIJUMP-01"}


# ---- relay_once -------------------------------------------------------------------------------

def test_relay_publishes_once_and_dedups_on_rerun(store, log_dir, tmp_path):
    write_events(log_dir, FILE_1, [report(n=1), report("LIQUIDITY_THIN", n=2)])
    res = relay_once(store, **kw(tmp_path, log_dir))
    assert (res.published, res.duplicates, res.files) == (2, 0, 1) and res.rejected == []
    assert store.get_state("a005", "last_file") == FILE_1
    again = relay_once(store, **kw(tmp_path, log_dir))
    assert (again.published, again.files) == (0, 0)
    store.set_state("a005", "last_file", "")                      # lose the cursor: replay is safe
    replay = relay_once(store, **kw(tmp_path, log_dir))
    assert (replay.published, replay.duplicates) == (0, 2) and len(store.read()) == 2


def test_restart_within_bucket_is_duplicate(store, log_dir, tmp_path):
    # Review Focus 4: a daemon restart re-detects the same (symbol, kind, 300 s bucket) in a NEW file;
    # the stable event_id makes the bus drop it instead of recording the episode twice
    write_events(log_dir, FILE_1, [report(n=7)])
    write_events(log_dir, FILE_2, [report(n=7, observed_at="2026-11-04T10:02:00+00:00")])
    res = relay_once(store, **kw(tmp_path, log_dir))
    assert (res.published, res.duplicates, res.files) == (1, 1, 2) and len(store.read()) == 1


def test_corrupt_file_rejected_and_skipped(store, log_dir, tmp_path):
    (log_dir / FILE_1).write_text("[{torn", encoding="utf-8")
    write_events(log_dir, FILE_2, [report(n=1)])
    res = relay_once(store, **kw(tmp_path, log_dir))
    assert res.published == 1 and any("corrupt" in r for r in res.rejected)
    assert store.get_state("a005", "last_file") == FILE_2


def test_bad_report_is_rejected_and_the_run_continues(store, log_dir, tmp_path):
    no_symbol = report(n=1)
    del no_symbol["symbol"]
    write_events(log_dir, FILE_1, [no_symbol, "not a dict", report(n=2)])
    res = relay_once(store, **kw(tmp_path, log_dir))
    assert res.published == 1 and len(res.rejected) == 2


def test_a_systemic_contract_failure_does_not_consume_the_file(log_dir, tmp_path):
    from orchestrator.event_bus.store import EventStore
    broken = EventStore(tmp_path / "broken.db", manifests={})     # A005 declares no produces
    write_events(log_dir, FILE_1, [report(n=1)])
    res = relay_once(broken, **kw(tmp_path, log_dir))
    assert res.published == 0 and res.rejected and broken.get_state("a005", "last_file", "") == ""


def test_missing_event_dir_and_snapshot_never_raise(store, tmp_path):
    res = relay_once(store, event_log_dir=tmp_path / "nope", snapshot_path=tmp_path / "nope.json",
                     detector_maturity={})
    assert res.files == 0 and store.health("A005:feed")["ok"] is False
    assert "no snapshot" in store.health("A005:feed")["detail"]


# ---- health -----------------------------------------------------------------------------------

def test_health_ok_only_when_feed_live_and_fresh(store, log_dir, tmp_path):
    now = store.now()
    fresh = snapshot(tmp_path, as_of=(now - timedelta(seconds=2)).isoformat())
    relay_once(store, event_log_dir=log_dir, snapshot_path=fresh, detector_maturity={})
    assert store.health("A005:feed")["ok"] is True

    stale = snapshot(tmp_path, as_of=(now - timedelta(seconds=42)).isoformat())
    relay_once(store, event_log_dir=log_dir, snapshot_path=stale, detector_maturity={})
    h = store.health("A005:feed")
    assert h["ok"] is False and "42 s old" in h["detail"]

    recon = snapshot(tmp_path, state="reconnecting", as_of=now.isoformat())
    relay_once(store, event_log_dir=log_dir, snapshot_path=recon, detector_maturity={})
    h = store.health("A005:feed")
    assert h["ok"] is False and "reconnecting" in h["detail"]


@pytest.mark.parametrize("content", [None, "{torn", "[]", '{"as_of": "x", "feed": {"state": "live"}}'])
def test_missing_or_corrupt_snapshot_is_not_ok_never_an_exception(store, log_dir, tmp_path, content):
    path = tmp_path / "live.json"
    if content is not None:
        path.write_text(content, encoding="utf-8")
    relay_once(store, event_log_dir=log_dir, snapshot_path=path, detector_maturity={})
    assert store.health("A005:feed")["ok"] is False


def test_health_is_recorded_before_events(store, log_dir, tmp_path, monkeypatch):
    write_events(log_dir, FILE_1, [report(n=1)])

    def killed(events):
        raise RuntimeError("killed")

    monkeypatch.setattr(store, "publish_many", killed)
    snap = snapshot(tmp_path, as_of=store.now().isoformat())
    with pytest.raises(RuntimeError):
        relay_once(store, event_log_dir=log_dir, snapshot_path=snap, detector_maturity={})
    assert store.health("A005:feed")["ok"] is True


# ---- monitor + CLI ----------------------------------------------------------------------------

def test_monitor_publishes_stale_when_a005_never_seen(store):
    assert relay.monitor_once(store, ["A005:feed"], 600) == ["A005:feed"]
    [ev] = store.read(types=["system.source.stale"])
    assert ev["data"]["source"] == "A005:feed" and ev["data"]["max_age_s"] == 600


def test_future_dated_snapshot_is_not_healthy_and_does_not_blind_the_monitor(store, log_dir, tmp_path):
    # review: a skewed daemon clock gave age < 0 -> ok, and last_ok_at in the future suppressed the stale event
    future = snapshot(tmp_path, as_of=(store.now() + timedelta(seconds=60)).isoformat())
    relay_once(store, event_log_dir=log_dir, snapshot_path=future, detector_maturity={})
    h = store.health("A005:feed")
    assert h["ok"] is False and "in the future" in h["detail"]
    assert h["last_ok_at"] is None and h["last_attempt_at"] <= store.now().isoformat()
    assert relay.monitor_once(store, ["A005:feed"], 600) == ["A005:feed"]


def test_main_runs_both_relays_merges_counts_and_monitors_a005(tmp_path, monkeypatch, capsys):
    from bootstrap.relays import a015 as relay_a015
    from bootstrap.relays import t01 as relay_t01
    monkeypatch.setattr(relay_t01, "DB_PATH", tmp_path / "no_t01.db")      # never the live trades.db
    monkeypatch.setattr(relay_a015.event_log, "EVENT_LOG_DIR", tmp_path / "no_a015_events")
    monkeypatch.setattr(relay_a015.poll_status, "POLL_STATUS_FILE", tmp_path / "no_a015_status.json")
    a005_dir = tmp_path / "a005_events"
    a005_dir.mkdir()
    write_events(a005_dir, FILE_1, [report(n=1)])
    monkeypatch.setattr(relay_a005, "EVENT_LOG_DIR", a005_dir)
    monkeypatch.setattr(relay_a005, "SNAPSHOT_PATH", tmp_path / "no_live.json")
    db = tmp_path / "bus.db"
    assert relay.main(["--once", "--db", str(db)]) == 0
    out = capsys.readouterr().out
    assert "published 1," in out and "files 1," in out and "health 1," in out     # A005's counts reach the line
    [ev] = [e for e in build_store(db).read(types=["system.source.stale"]) if e["data"]["source"] == "A005:feed"]
    assert ev["data"]["max_age_s"] == relay.load_bus_config()["a005_stale_s"] == 600
