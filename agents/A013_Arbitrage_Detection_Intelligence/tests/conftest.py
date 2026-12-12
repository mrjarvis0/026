"""Every A013 test runs against throwaway runtime paths, never the real data/arb/ directory."""
import pytest

from agents.A013_Arbitrage_Detection_Intelligence.core import config


@pytest.fixture(autouse=True)
def isolated_runtime(tmp_path, monkeypatch):
    # Code reads these as `config.X` at call time, so patching the module attribute is enough.
    root = tmp_path / "_arb"
    monkeypatch.setattr(config, "DATA_DIR", root)
    monkeypatch.setattr(config, "DB_PATH", root / "arb.db")
    monkeypatch.setattr(config, "LIVE_PATH", root / "live.json")
    monkeypatch.setattr(config, "LOCK_PATH", root / "a013.lock")
    monkeypatch.setattr(config, "HISTORY_DIR", root / "history")
