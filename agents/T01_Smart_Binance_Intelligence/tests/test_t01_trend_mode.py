"""T01 follows the orchestrator (operator-approved 2026-12-10: the trend rule beat T01's vote in
research/t01_study). Paper only: buy when it says allow, sell when the trend turns down.

Run:  python -m pytest agents/T01_Smart_Binance_Intelligence/tests/test_t01_trend_mode.py -q
"""
import asyncio
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend import config
from backend.bot import TradingBot
from backend.data import database as db
from backend.safety import orchestrator_view
from backend.trading.paper_engine import PaperEngine


@pytest.fixture(autouse=True)
def temp_db(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "trend.db")
    monkeypatch.setattr(config, "ENTRY_MODE", "trend")
    db.init_db()


def say(allow, regime, *, age_min=1, reason="r"):
    at = (datetime.now(timezone.utc) - timedelta(minutes=age_min)).isoformat()
    config.ORCHESTRATOR_PATH.write_text(json.dumps({"as_of": at, "assets": {"BTC": {
        "new_entries": "allow" if allow else "hold", "regime": regime, "reasons": [reason]}}}), encoding="utf-8")


def step(bot, price=100.0, allowed=True, marks=None):
    mark = {bot.symbol: price, **(marks or {})}
    return asyncio.run(bot._trend_step(price, mark, allowed))


def bot_on_btc():
    b = TradingBot()
    b.symbol = "BTC/USDT"
    return b


def held():
    return db.get_open_trades(mode="paper")


@pytest.mark.parametrize("content", [None, "not json", "{}", '{"as_of": "x", "assets": {}}'])
def test_no_readable_assessment_means_no_entry_and_unknown_trend(content):
    if content is not None:
        config.ORCHESTRATOR_PATH.write_text(content, encoding="utf-8")
    view = orchestrator_view.read()
    assert (view["allow"], view["regime"]) == (False, "unknown")


def test_an_assessment_older_than_30_minutes_is_not_obeyed():
    say(True, "up", age_min=31)
    assert orchestrator_view.read()["allow"] is False
    say(True, "up", age_min=29)
    assert orchestrator_view.read()["allow"] is True


def test_allow_buys_with_the_whole_paper_wallet_and_no_stop_or_target():
    say(True, "up")
    step(bot_on_btc())
    [pos] = held()
    assert pos["entry_factor"] == "trend_rule" and pos["stop_loss"] is None and pos["take_profit"] is None
    assert PaperEngine().balance < 1.0


def test_a_trend_position_ignores_price_swings_and_never_gets_a_trailing_stop():
    say(True, "up")
    step(bot_on_btc())
    engine = PaperEngine()
    assert engine.check_exits({"BTC/USDT": 150.0}) == [] and held()[0]["stop_loss"] is None
    assert engine.check_exits({"BTC/USDT": 50.0}) == []


def test_trend_down_sells_and_records_why():
    say(True, "up")
    bot = bot_on_btc()
    step(bot, 100.0)
    say(False, "down", reason="trend rule SMA50 says cash")
    step(bot, 110.0)
    assert held() == []
    [trade] = db.get_closed_trades(mode="paper")
    assert trade["exit_reason"] == "trend_off" and trade["pnl"] > 0


@pytest.mark.parametrize("allow,regime,age", [(False, "unknown", 1), (False, "up", 1), (True, "up", 90)])
def test_hold_or_not_knowing_keeps_an_open_position(allow, regime, age):
    say(True, "up")
    bot = bot_on_btc()
    step(bot)
    say(allow, regime, age_min=age)
    step(bot)
    assert len(held()) == 1


def test_one_position_only():
    say(True, "up")
    bot = bot_on_btc()
    step(bot)
    step(bot)
    assert len(held()) == 1


def test_hold_or_a_halt_opens_nothing():
    say(False, "up", reason="veto: delisting")
    step(bot_on_btc())
    say(True, "up")
    step(bot_on_btc(), allowed=False)
    assert held() == []


def test_only_bitcoin_is_traded_because_the_rule_is_computed_on_bitcoin():
    say(True, "up")
    bot = bot_on_btc()
    bot.symbol = "ETH/USDT"
    step(bot)
    assert held() == []


def test_closing_the_app_does_not_close_a_trend_position():
    """These are held for weeks; closing and reopening on every restart would pay the fee every day."""
    say(True, "up")
    step(bot_on_btc())
    engine = PaperEngine()
    old = (datetime.now(timezone.utc) - timedelta(hours=5)).isoformat()
    engine.remember_marks({"BTC/USDT": 90.0}, at=old)
    assert engine.close_left_open() == [] and len(held()) == 1


def say_assets(**per_asset):
    """{"BTC": ("allow","up"), ...} -> the assessment file."""
    at = datetime.now(timezone.utc).isoformat()
    assets = {a: {"new_entries": d, "regime": r, "reasons": [f"{a} {r}"]} for a, (d, r) in per_asset.items()}
    config.ORCHESTRATOR_PATH.write_text(json.dumps({"as_of": at, "assets": assets}), encoding="utf-8")


def test_each_coin_follows_its_own_verdict():
    """Operator 2026-12-12: trade ETH or SOL, not only BTC."""
    say_assets(BTC=("hold", "down"), ETH=("allow", "up"), SOL=("hold", "down"))
    assert orchestrator_view.read("ETH")["allow"] is True
    assert orchestrator_view.read("BTC")["allow"] is False
    bot = bot_on_btc()
    bot.symbol = "ETH/USDT"
    step(bot, 3000.0)
    [pos] = held()
    assert pos["symbol"] == "ETH/USDT" and pos["entry_factor"] == "trend_rule"


def test_a_coin_the_orchestrator_does_not_cover_is_never_bought():
    say_assets(BTC=("allow", "up"))
    view = orchestrator_view.read("DOGE")
    assert view["allow"] is False and "no assessment for DOGE" in view["reason"]
    bot = bot_on_btc()
    bot.symbol = "DOGE/USDT"
    step(bot, 0.4)
    assert held() == []


def test_a_market_that_is_not_quoted_in_usdt_is_refused():
    say_assets(BTC=("allow", "up"))
    bot = bot_on_btc()
    bot.symbol = "ETH/BTC"
    step(bot, 0.03)
    assert held() == [] and "not a USDT market" in bot.last_signal["reason"]


def test_a_coin_is_sold_when_its_own_trend_turns_down():
    say_assets(SOL=("allow", "up"))
    bot = bot_on_btc()
    bot.symbol = "SOL/USDT"
    step(bot, 100.0)
    say_assets(SOL=("hold", "down"), BTC=("allow", "up"))
    step(bot, 110.0)
    assert held() == [] and db.get_closed_trades(mode="paper")[0]["exit_reason"] == "trend_off"


def test_a_held_coin_is_judged_by_its_own_trend_not_the_one_on_screen():
    say_assets(SOL=("allow", "up"), BTC=("allow", "up"))
    bot = bot_on_btc()
    bot.symbol = "SOL/USDT"
    step(bot, 100.0)
    bot.symbol = "BTC/USDT"                       # the operator switches the screen to BTC
    say_assets(SOL=("hold", "down"), BTC=("allow", "up"))
    step(bot, 50000.0, marks={"SOL/USDT": 110.0})
    assert [t["symbol"] for t in db.get_closed_trades(mode="paper")] == ["SOL/USDT"]
    assert db.get_closed_trades(mode="paper")[0]["exit_reason"] == "trend_off"
    assert [p["symbol"] for p in held()] == ["BTC/USDT"]       # and BTC was bought, its own trend is up
