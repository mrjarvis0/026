"""Operator rule (2026-12-08): when the app goes off, paper trades are closed.

The desktop app force-kills T01, so nothing can run at shutdown. The bot therefore remembers the
last price it saw, and on the next start books the close at that price and time. Paper only.

Run:  python -m pytest agents/T01_Smart_Binance_Intelligence/tests/test_t01_app_closed.py -q
"""
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.data import database as db
from backend.trading import fees
from backend.trading.paper_engine import PaperEngine


@pytest.fixture
def engine(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "closed.db")
    db.init_db()
    return PaperEngine(start_balance=1000.0)


def ago(seconds):
    return (datetime.now(timezone.utc) - timedelta(seconds=seconds)).isoformat()


def test_trade_left_by_a_closed_app_is_booked_at_the_last_seen_price(engine):
    trade = engine.open_trade("BTC/USDT", 100.0)
    went_off = ago(3600)
    engine.remember_marks({"BTC/USDT": 101.0}, at=went_off)
    [closed] = PaperEngine().close_left_open()          # next app start
    assert closed["exit_reason"] == "app_closed"
    [row] = db.get_closed_trades(mode="paper")
    assert row["exit_price"] == 101.0 and row["closed_at"] == went_off
    assert row["pnl"] == pytest.approx(fees.round_trip_pnl(100.0, 101.0, trade["quantity"], 0.001)[0])
    assert PaperEngine().open_positions() == []
    assert PaperEngine().balance == pytest.approx(1000.0 + row["pnl"])


def test_a_quick_restart_keeps_the_trade(engine):
    engine.open_trade("BTC/USDT", 100.0)
    engine.remember_marks({"BTC/USDT": 101.0}, at=ago(3600))   # old price, but a service was just alive
    engine.heartbeat(at=ago(5))
    assert engine.close_left_open() == [] and len(engine.open_positions()) == 1


def test_no_remembered_price_leaves_the_trade_open(engine):
    """Positions from before this rule have no price: never invent a loss for them."""
    engine.open_trade("BTC/USDT", 100.0)
    db.set_state("paper_last_marks", "")
    assert engine.close_left_open() == [] and len(engine.open_positions()) == 1


def test_opening_a_trade_remembers_its_price_at_once(engine):
    engine.open_trade("BTC/USDT", 100.0)
    assert engine.last_marks()["BTC/USDT"][0] == 100.0


def test_service_start_closes_leftovers(engine, monkeypatch):
    from fastapi.testclient import TestClient

    from backend import config, main

    engine.open_trade("BTC/USDT", 100.0)
    engine.remember_marks({"BTC/USDT": 99.0}, at=ago(600))
    monkeypatch.setattr(config, "AUTO_START", False)
    monkeypatch.setattr(main.bot, "running", False)

    async def idle():
        return None

    monkeypatch.setattr(main.bot, "run_forever", idle)
    monkeypatch.setattr(main.bot, "exit_watch_forever", idle)
    with TestClient(main.app):
        assert engine.open_positions() == []


def test_backdated_close_never_sorts_before_an_already_closed_trade(engine):
    """The bus relay only picks up closes stamped AFTER the last one it sent."""
    engine.open_trade("BTC/USDT", 100.0)
    engine.remember_marks({"BTC/USDT": 101.0}, at=ago(3600))
    other = engine.open_trade("ETH/USDT", 10.0)
    engine.close_trade(other, 11.0, "take_profit")              # closed after BTC's last mark
    newest = db.get_closed_trades()[0]["closed_at"]
    engine.close_left_open()
    [left] = [t for t in db.get_closed_trades() if t["symbol"] == "BTC/USDT"]
    assert left["closed_at"] > newest and left["exit_price"] == 101.0


def test_a_trade_can_be_paid_out_only_once(engine):
    trade = engine.open_trade("BTC/USDT", 100.0)
    second = PaperEngine()                         # another instance / the other loop
    assert engine.close_trade(trade, 110.0, "take_profit") is not None
    balance = PaperEngine().balance
    assert second.close_trade(trade, 110.0, "take_profit") is None
    assert PaperEngine().balance == pytest.approx(balance)


def test_a_stale_balance_in_memory_never_overwrites_the_wallet(engine):
    other = PaperEngine()
    first = engine.open_trade("BTC/USDT", 100.0)
    engine.close_trade(first, 120.0, "take_profit")
    won = PaperEngine().balance
    second = other.open_trade("ETH/USDT", 10.0)    # `other` still thinks the old balance
    other.close_trade(second, 10.0, "signal_sell")
    assert PaperEngine().balance == pytest.approx(won - second["quantity"] * 10.0 * 0.002)


def test_a_damaged_saved_price_does_not_stop_the_service(engine, monkeypatch):
    engine.open_trade("BTC/USDT", 100.0)
    db.set_state("paper_last_marks", '{"BTC/USDT": []}')
    assert engine.close_left_open() == []
