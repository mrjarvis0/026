import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


@pytest.fixture(autouse=True)
def _isolated_watchlist(tmp_path, monkeypatch):
    """The bot publishes a watchlist for A005; tests must never touch the real data/market/ file."""
    from backend import config
    monkeypatch.setattr(config, "MARKET_WATCHLIST_PATH", tmp_path / "watchlist.json")


@pytest.fixture(autouse=True)
def _no_t03_import_leak(monkeypatch):
    """T01's T03 veto puts T03's directory on sys.path and imports its `core` package, which would
    shadow A001's `core` for every later test in the process. Tests run with T03 off unless they enable
    it themselves (test_t01_wiring does, with a stubbed consensus); as a safety net, anything that still
    leaks a `core` module or a sys.path entry is undone after the test."""
    from backend import config
    monkeypatch.setattr(config, "T03_ENABLED", False)
    path_before = list(sys.path)
    core_before = {k: v for k, v in sys.modules.items() if k == "core" or k.startswith("core.")}
    yield
    for k in [k for k in sys.modules if (k == "core" or k.startswith("core.")) and k not in core_before]:
        del sys.modules[k]
    sys.modules.update(core_before)
    sys.path[:] = path_before


@pytest.fixture(autouse=True)
def _vote_mode_and_isolated_assessment(tmp_path, monkeypatch):
    """Older tests exercise the vote strategy; trend-mode tests switch it on. Never read the real assessment."""
    from backend import config
    monkeypatch.setattr(config, "ENTRY_MODE", "vote", raising=False)
    monkeypatch.setattr(config, "MACRO_CALENDAR_PATH", tmp_path / "calendar.json")  # never the real one: a test must not fail on a news day
    monkeypatch.setattr(config, "RULE_BOOK_ENABLED", False)  # test_t01_rule_book.py switches it on
    monkeypatch.setattr(config, "ORCHESTRATOR_PATH", tmp_path / "assessment.json", raising=False)


@pytest.fixture(autouse=True)
def _isolated_pause_flags(tmp_path, monkeypatch):
    """The real data/risk/pause_flags.json must never decide a test's outcome."""
    from backend import config
    monkeypatch.setattr(config, "PAUSE_FLAGS_PATH", tmp_path / "pause_flags.json")


@pytest.fixture(autouse=True)
def _older_tests_without_the_trade_rules(monkeypatch):
    """Older tests use a 1000 USDT wallet and any coin price; test_t01_trade_rules switches the rules on."""
    from backend import config
    from backend.data import collector
    monkeypatch.setattr(collector, "min_order", lambda symbol: None)     # never ask Binance from a test
    for k, v in {"PRICE_BELOW_CAPITAL": False, "POS_CAP_PCT": 1.0, "POS_CAP_PCT_PROVEN": 1.0,
                 "MIN_ORDER_USDT": 0.0, "PAPER_START_BALANCE": 1000.0, "FUT_START_BALANCE": 1000.0}.items():
        monkeypatch.setattr(config, k, v, raising=False)
