"""The operator's trade rules of 2026-12-22 on the paper books: no trade under 15 m, 10 USDT wallets, coin
price below the capital, 10 % of capital per trade (26 % after 100 profitable trades), at most 1 % lost on a
full stop, and nothing Binance itself would reject.

Run:  python -m pytest agents/T01_Smart_Binance_Intelligence/tests/test_t01_trade_rules.py -q
"""
import os
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend import config
from backend.bot import TradingBot
from backend.data import collector, database as db
from backend.trading import futures_desk as fd
from backend.trading.paper_engine import PaperEngine

T01 = Path(__file__).resolve().parent.parent
REAL_MIN_ORDER = getattr(collector, "min_order", None)      # conftest replaces it: no network in tests


@pytest.fixture(autouse=True)
def _rules_on(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "rules.db")
    monkeypatch.setattr(fd, "DIARY", tmp_path / "diary.jsonl")
    for k, v in {"PRICE_BELOW_CAPITAL": True, "POS_CAP_PCT": 0.10, "POS_CAP_PCT_PROVEN": 0.26,
                 "PROVEN_AFTER_WINS": 100, "MIN_ORDER_USDT": 5.0, "RISK_PER_TRADE_PAPER": 0.01,
                 "FUT_RISK_PCT": 0.01, "FUT_LEVERAGE": 1, "FUT_MAX_POSITIONS": 5, "USE_ATR_STOPS": True,
                 "MAX_CONCURRENT_POSITIONS": 3}.items():
        monkeypatch.setattr(config, k, v, raising=False)
    db.init_db()


def _fresh_config(expr: str, **env) -> str:
    out = subprocess.run([sys.executable, "-c", f"from backend import config as c; print({expr})"], cwd=T01,
                         env={**os.environ, **env}, capture_output=True, text=True, check=True)
    return out.stdout.strip()


def _wins(mode: str, n: int) -> None:
    for i in range(n):
        tid = db.insert_trade({"mode": mode, "symbol": f"W{i}/USDT", "side": "buy", "entry_price": 1.0,
                               "quantity": 1.0, "opened_at": "2026-12-22T00:00:00+00:00"})
        db.close_trade(tid, 1.1, 0.1, 10.0, "take_profit")


def test_wallets_start_at_10_and_100_usdt_and_nothing_runs_under_15m():
    got = _fresh_config("c.PAPER_START_BALANCE, c.FUT_START_BALANCE, c.DEFAULT_TIMEFRAME, c.FUT_TIMEFRAME",
                        FUT_TIMEFRAME="5m", PAPER_START_BALANCE="", FUT_START_BALANCE="")
    assert got == "10.0 100.0 15m 15m"


def test_the_bot_raises_a_short_timeframe_to_15m():
    db.set_state("active_timeframe", "5m")
    bot = TradingBot()
    assert bot.timeframe == "15m"
    bot.set_symbol("XRP/USDT", "1m")
    assert bot.timeframe == "15m"
    bot.set_symbol("XRP/USDT", "1h")
    assert bot.timeframe == "1h"


def test_spot_refuses_a_coin_priced_at_or_above_the_capital():
    engine = PaperEngine(start_balance=1000.0)
    assert engine.open_trade("ETH/USDT", 2000.0, atr=20.0) is None
    assert "below the capital" in engine.refusal


def test_spot_puts_10pct_on_a_trade_and_26pct_only_after_100_profitable_ones():
    engine = PaperEngine(start_balance=1000.0)
    first = engine.open_trade("AAA/USDT", 2.0, atr=0.02)
    assert first["quantity"] * 2.0 == pytest.approx(100.0)
    _wins("paper", 100)
    later = engine.open_trade("BBB/USDT", 2.0, atr=0.02)
    capital = engine.balance + engine._open_cost()
    assert later["quantity"] * 2.0 == pytest.approx(0.26 * capital, rel=0.01)


def test_spot_never_places_an_order_binance_would_reject():
    engine = PaperEngine(start_balance=10.0)          # 10 % of 10 USDT is 1 USDT
    assert engine.open_trade("AAA/USDT", 2.0, atr=0.02) is None
    assert "minimum" in engine.refusal
    assert engine.balance == 10.0 and db.get_open_trades(mode="paper") == []


def test_a_full_stop_costs_at_most_1pct_of_capital_fees_included(monkeypatch):
    monkeypatch.setattr(config, "POS_CAP_PCT", 1.0)
    engine = PaperEngine(start_balance=1000.0)
    trade = engine.open_trade("AAA/USDT", 2.0, atr=0.2)
    res = engine.close_trade(trade, trade["stop_loss"], "stop_loss")
    assert -10.0 <= res["pnl"] < 0


def test_trend_entry_obeys_the_same_rules():
    engine = PaperEngine(start_balance=1000.0)
    assert engine.open_trend_trade("ETH/USDT", 2000.0, "trend") is None
    trade = engine.open_trend_trade("AAA/USDT", 2.0, "trend")
    assert trade["quantity"] * 2.0 == pytest.approx(100.0)


def test_futures_desk_obeys_the_same_rules(monkeypatch):
    monkeypatch.setattr(config, "FUT_START_BALANCE", 1000.0)
    book = fd.FuturesBook()
    assert book.open("ETH/USDT", "sell", 2000.0, 20.0) is None
    assert "below the capital" in book.refusal
    trade = book.open("AAA/USDT", "buy", 2.0, 0.02)
    assert trade["quantity"] * trade["entry_price"] == pytest.approx(100.0, rel=0.01)
    _wins(fd.MODE, 100)
    later = book.open("BBB/USDT", "buy", 2.0, 0.02)
    assert later["quantity"] * later["entry_price"] > 150.0


def test_futures_desk_with_10_usdt_cannot_meet_the_minimum(monkeypatch):
    monkeypatch.setattr(config, "FUT_START_BALANCE", 10.0)
    book = fd.FuturesBook()
    assert book.open("AAA/USDT", "buy", 2.0, 0.02) is None
    assert "minimum" in book.refusal and book.balance() == 10.0


def test_futures_desk_with_100_usdt_can_trade(monkeypatch):
    """The operator raised the futures paper wallet on 2026-12-24 because 10 USDT could never open anything."""
    monkeypatch.setattr(config, "FUT_START_BALANCE", 100.0)
    monkeypatch.setattr(config, "MIN_ORDER_USDT", 5.0)
    book = fd.FuturesBook()
    trade = book.open("AAA/USDT", "sell", 2.0, 0.02)
    assert trade["quantity"] * trade["entry_price"] == pytest.approx(10.0, rel=0.01)     # 10 % of the wallet
    assert book.open("SOL/USDT", "buy", 101.0, 1.0) is None and "below the capital" in book.refusal


def test_a_1_usdt_coin_can_be_traded_with_10_usdt_and_its_stop_sale_still_clears_the_minimum(monkeypatch):
    monkeypatch.setattr(collector, "min_order", lambda symbol: 1.0)
    engine = PaperEngine(start_balance=10.0)
    trade = engine.open_trade("DOGE/USDT", 2.0, atr=0.02)
    assert 1.0 <= trade["quantity"] * 2.0 <= 1.2
    assert trade["quantity"] * trade["stop_loss"] >= 1.0       # Binance would reject a smaller sell


def test_a_small_loss_does_not_stop_trading_but_a_deep_one_does(monkeypatch):
    monkeypatch.setattr(collector, "min_order", lambda symbol: 1.0)
    assert PaperEngine(start_balance=9.5).open_trade("AAA/USDT", 2.0, atr=0.02) is not None
    db.set_state("paper_balance", "7.0")           # plus the 1 USDT still open: capital about 8
    engine = PaperEngine()
    assert engine.open_trade("BBB/USDT", 2.0, atr=0.02) is None and "minimum" in engine.refusal


def test_the_minimum_order_comes_from_the_coins_own_market(monkeypatch):
    class Exchange:
        markets = {"DOGE/USDT": {"limits": {"cost": {"min": 1.0}}}}

        def load_markets(self):
            return self.markets

    monkeypatch.setattr(collector, "get_exchange", Exchange)
    assert REAL_MIN_ORDER("DOGE/USDT") == 1.0
    assert REAL_MIN_ORDER("NOPE/USDT") is None


def test_choosing_a_coin_keeps_the_timeframe_in_use(monkeypatch, tmp_path):
    """2026-12-23: every coin switch silently put the bot back on 15m, where the fee is a quarter of the risk."""
    from backend import main
    from backend.data import database

    monkeypatch.setattr(database, "DB_PATH", tmp_path / "t.db")
    database.init_db()
    monkeypatch.setattr(main.bot, "timeframe", "4h")
    assert main.select_symbol("ETH/USDT")["timeframe"] == "4h"
    assert main.select_symbol("ETH/USDT", "1h")["timeframe"] == "1h"
