"""Entry pause flags (A015 -> bus -> a file T01 reads). A flag can only stop a NEW BUY.

Design: docs/superpowers/specs/2026-10-29-slice2-t01-pause-flags-design.md (S2b).
Run:  python -m pytest agents/T01_Smart_Binance_Intelligence/tests/test_t01_pause_flags.py -q
"""
import asyncio
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend import config
from backend.analysis.signals import Signal
from backend.bot import TradingBot
from backend.data import collector, database as db, market_source as ms
from backend.safety import pause_flags

FLAG = "market:binance:BTC/USDT"


@pytest.fixture
def temp_db(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "t01_pause.db")
    monkeypatch.setattr(config, "PAUSE_FLAGS_PATH", tmp_path / "pause_flags.json")
    db.init_db()
    return db


def write(flags):
    Path(config.PAUSE_FLAGS_PATH).write_text(json.dumps({"version": 1, "flags": flags}), encoding="utf-8")


def flag(expires_at=None, reason="delisting announced by the exchange"):
    return {"set_at": "2026-12-05T00:00:00+00:00", "expires_at": expires_at, "reason": reason, "event_id": "e"}


def cycle(monkeypatch, action, price=100.0):
    bars = [[i * 300_000, price, price, price, price, 1.0] for i in range(60)]
    monkeypatch.setattr(collector, "fetch_ohlcv", lambda *a, **k: bars)
    monkeypatch.setattr(ms, "get_market",
                        lambda s: ms.MarketView(price, price, price, [], [], "a005", {}))
    bot = TradingBot()
    bot.symbol = "BTC/USDT"

    async def decide(df, params):
        return Signal(action, 0.9, "test", price, {})

    monkeypatch.setattr(bot, "_decide", decide)
    asyncio.run(bot._cycle())
    return bot


def open_symbols():
    return [t["symbol"] for t in db.get_open_trades("paper")]


def test_a_flag_blocks_a_new_buy_and_says_why(temp_db, monkeypatch):
    write({FLAG: flag()})
    bot = cycle(monkeypatch, "buy")
    assert open_symbols() == []
    assert any("[PAUSED]" in e["message"] and "delisting announced" in e["message"] for e in bot.activity)


def test_without_a_flag_for_this_market_the_buy_happens(temp_db, monkeypatch):
    write({"market:binance:ETH/USDT": flag(), "market:okx:BTC/USDT": flag()})
    cycle(monkeypatch, "buy")
    assert open_symbols() == ["BTC/USDT"]


def test_sell_and_stop_loss_still_run_while_paused(temp_db, monkeypatch):
    cycle(monkeypatch, "buy")
    write({FLAG: flag()})
    cycle(monkeypatch, "sell")
    assert open_symbols() == []
    cycle(monkeypatch, "hold")
    Path(config.PAUSE_FLAGS_PATH).unlink()
    with db.get_conn() as con:                      # a rebuy waits for the next candle
        con.execute("UPDATE trades SET closed_at='2026-12-05T00:00:00+00:00'")
        con.commit()
    cycle(monkeypatch, "buy")
    write({FLAG: flag()})
    cycle(monkeypatch, "hold", price=1.0)          # far below any stop
    assert open_symbols() == []
    assert [t["exit_reason"] for t in db.get_closed_trades("paper")].count("stop_loss") == 1


@pytest.mark.parametrize("content", [None, "not json", "[]", '{"flags": []}', '{"flags": {"market:binance:BTC/USDT": 5}}'])
def test_a_missing_or_broken_file_changes_nothing(temp_db, content):
    if content is not None:
        Path(config.PAUSE_FLAGS_PATH).write_text(content, encoding="utf-8")
    assert pause_flags.reason("BTC/USDT") is None


def test_expiry(temp_db):
    now = datetime.now(timezone.utc)
    write({FLAG: flag((now - timedelta(minutes=1)).isoformat())})
    assert pause_flags.reason("BTC/USDT") is None
    write({FLAG: flag((now + timedelta(hours=1)).isoformat(), "market status BREAK")})
    assert pause_flags.reason("BTC/USDT") == "market status BREAK"
    write({FLAG: flag("garbage")})
    assert pause_flags.reason("BTC/USDT") == "delisting announced by the exchange"   # unreadable expiry: stay safe


def test_the_operator_can_switch_it_off(temp_db, monkeypatch):
    write({FLAG: flag()})
    monkeypatch.setattr(config, "PAUSE_FLAGS_ENABLED", False)
    assert pause_flags.reason("BTC/USDT") is None
