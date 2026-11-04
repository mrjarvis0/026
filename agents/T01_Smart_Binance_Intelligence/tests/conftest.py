import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


@pytest.fixture(autouse=True)
def _isolated_watchlist(tmp_path, monkeypatch):
    """The bot publishes a watchlist for A005; tests must never touch the real data/market/ file."""
    from backend import config
    monkeypatch.setattr(config, "MARKET_WATCHLIST_PATH", tmp_path / "watchlist.json")
