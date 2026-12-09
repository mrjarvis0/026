"""Tests must never touch machine-local runtime files: the pause-flags file (bootstrap.consume writes it by
default) and the files `bootstrap.relay.main` reads (A015/A005 event logs, A005 snapshot, T01 trades.db)."""
import pytest

from bootstrap import risk_flags
from bootstrap.relays import a001 as relay_a001
from bootstrap.relays import a002 as relay_a002
from bootstrap.relays import a005 as relay_a005
from bootstrap.relays import a015 as relay_a015
from bootstrap.relays import t01 as relay_t01
from bootstrap.relays import t03_trend as relay_t03


@pytest.fixture(autouse=True)
def _isolated_flags_file(tmp_path, monkeypatch):
    monkeypatch.setattr(risk_flags, "FLAGS_FILE", tmp_path / "isolated" / "pause_flags.json")


@pytest.fixture(autouse=True)
def _isolated_relay_sources(tmp_path, monkeypatch):
    """Point every relay source at a path that does not exist; a test that needs data sets its own later."""
    none = tmp_path / "isolated_relay_sources"
    monkeypatch.setattr(relay_t01, "DB_PATH", none / "trades.db")
    monkeypatch.setattr(relay_a001, "DB_PATH", none / "a001.db")
    monkeypatch.setattr(relay_t03, "STATE_PATH", none / "trend_state.json")
    monkeypatch.setattr(relay_a002, "DB_PATH", none / "a002.db")
    monkeypatch.setattr(relay_a005, "EVENT_LOG_DIR", none / "a005_events")
    monkeypatch.setattr(relay_a005, "SNAPSHOT_PATH", none / "live.json")
    monkeypatch.setattr(relay_a015.event_log, "EVENT_LOG_DIR", none / "a015_events")
    monkeypatch.setattr(relay_a015.poll_status, "POLL_STATUS_FILE", none / "a015_status.json")
