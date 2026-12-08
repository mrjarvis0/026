"""Paper entries must be able to pay their own fees, and never risk more than they can win.

Found 2026-12-04 in T01's own history: 11 of 22 targets were below the 0.2 % round trip, and
reflection had widened the stop to 3 x ATR = the target.

Run:  python -m pytest agents/T01_Smart_Binance_Intelligence/tests/test_t01_fee_gate.py -q
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend import config
from backend.analysis import risk
from backend.data import database as db
from backend.trading.paper_engine import PaperEngine

PRICE = 80_000.0


@pytest.fixture
def engine(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "gate.db")
    monkeypatch.setattr(config, "USE_ATR_STOPS", True)
    db.init_db()
    return PaperEngine(start_balance=1000.0)


def atr_for_target(pct):
    return PRICE * pct / config.ATR_TP_MULT


def test_target_too_small_for_the_fee_opens_nothing(engine):
    assert risk.target_worth_it(PRICE, atr_for_target(0.0015)) is False   # a typical 1m target
    assert engine.open_trade("BTC/USDT", PRICE, atr=atr_for_target(0.0059)) is None
    assert engine.open_positions() == [] and engine.balance == 1000.0


def test_target_of_three_fees_opens(engine):
    assert risk.target_worth_it(PRICE, atr_for_target(0.0061)) is True
    assert engine.open_trade("BTC/USDT", PRICE, atr=atr_for_target(0.0061)) is not None


def test_flat_percent_fallback_still_trades(engine):
    assert engine.open_trade("BTC/USDT", PRICE, atr=0.0) is not None


def test_learned_wide_stop_cannot_reach_the_target(engine):
    trade = engine.open_trade("BTC/USDT", PRICE, atr=atr_for_target(0.009), meta={"stop_mult": 3.0})
    risked = PRICE - trade["stop_loss"]
    reward = trade["take_profit"] - PRICE
    assert reward / risked == pytest.approx(1.5)


def test_a_narrower_learned_stop_is_left_alone(engine):
    atr = atr_for_target(0.009)
    trade = engine.open_trade("BTC/USDT", PRICE, atr=atr, meta={"stop_mult": 1.75})
    assert PRICE - trade["stop_loss"] == pytest.approx(1.75 * atr)
