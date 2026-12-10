"""T03's first answer can take 35 s (it downloads bars), over the 20 s veto limit: the veto silently did not
apply. Now it is warmed up at start and a missed veto is written to the log.

Run:  python -m pytest agents/T01_Smart_Binance_Intelligence/tests/test_t01_t03_warmup.py -q
"""
import asyncio
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend import bot as bot_module
from backend import config
from backend.analysis import signals
from backend.data import database as db
from backend.strategy import engine


@pytest.fixture(autouse=True)
def temp_db(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "warm.db")
    db.init_db()


def test_warm_up_asks_t03_once_for_the_active_symbol(monkeypatch):
    asked = []
    monkeypatch.setattr(config, "T03_ENABLED", True)
    monkeypatch.setattr(engine, "_t03_consensus", lambda symbol=None: asked.append(symbol) or (0, 0.0))
    bot = bot_module.TradingBot()
    asyncio.run(bot.warm_t03())
    assert asked == [bot.symbol] and "T03 ready" in bot.activity[-1]["message"]


def test_warm_up_does_nothing_when_t03_is_off_and_never_raises(monkeypatch):
    monkeypatch.setattr(config, "T03_ENABLED", False)
    monkeypatch.setattr(engine, "_t03_consensus", lambda symbol=None: pytest.fail("called"))
    asyncio.run(bot_module.TradingBot().warm_t03())
    monkeypatch.setattr(config, "T03_ENABLED", True)

    def boom(symbol=None):
        raise RuntimeError("no network")

    monkeypatch.setattr(engine, "_t03_consensus", boom)
    asyncio.run(bot_module.TradingBot().warm_t03())


def test_a_veto_that_did_not_arrive_in_time_is_logged(monkeypatch):
    monkeypatch.setattr(bot_module, "T03_TIMEOUT_S", 0.05)
    monkeypatch.setattr(engine, "apply_t03_veto", lambda sig, symbol: time.sleep(0.5) or sig)
    buy = signals.Signal("buy", 0.5, "BUY", 100.0, {})
    monkeypatch.setattr(signals, "generate_signal", lambda df, params: buy)
    bot = bot_module.TradingBot()
    assert asyncio.run(bot._decide(None, {})).action == "buy"          # still a soft veto: no stall
    assert "T03 veto not applied" in bot.activity[-1]["message"]
