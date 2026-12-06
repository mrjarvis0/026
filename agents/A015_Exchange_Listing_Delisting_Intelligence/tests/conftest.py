"""Every A015 test runs against throwaway runtime paths, never the real memory/ directory."""
import pytest

from agents.A015_Exchange_Listing_Delisting_Intelligence.core import board, canary, event_log, outcomes, poll_status, watcher
from agents.A015_Exchange_Listing_Delisting_Intelligence.tools import ccxt_market_poller as poller
from agents.A015_Exchange_Listing_Delisting_Intelligence.tools import history, listener


@pytest.fixture(autouse=True)
def isolated_runtime(tmp_path, monkeypatch):
    # Tests that need a specific layout re-patch these (later patches win); the rest are safe by default.
    monkeypatch.setattr(poll_status, "POLL_STATUS_FILE", tmp_path / "_iso" / "poll_status.json")
    monkeypatch.setattr(event_log, "EVENT_LOG_DIR", tmp_path / "_iso" / "event_log")
    monkeypatch.setattr(poller, "_SNAPSHOT_DIR", tmp_path / "_iso" / "symbol_snapshots")
    monkeypatch.setattr(watcher, "STATE_DIR", tmp_path / "_iso" / "state")
    monkeypatch.setattr(outcomes, "OUTCOMES_FILE", tmp_path / "_iso" / "outcomes.json")
    monkeypatch.setattr(listener, "STATUS_FILE", tmp_path / "_iso" / "listen_status.json")
    monkeypatch.setattr(canary, "CANARY_FILE", tmp_path / "_iso" / "canary.json")
    monkeypatch.setattr(board, "HISTORY_FILE", tmp_path / "_iso" / "board_history.jsonl")
    monkeypatch.setattr(history, "HISTORY_DIR", tmp_path / "_iso" / "history")
