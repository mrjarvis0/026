"""The entry bar used to only go up (all-time accuracy), until T01 stopped trading at all.

Run:  python -m pytest agents/T01_Smart_Binance_Intelligence/tests/test_t01_self_tune.py -q
"""
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.data import database as db
from backend.strategy import engine


@pytest.fixture(autouse=True)
def temp_db(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "tune.db")
    db.init_db()


def closed(pnl, hours_ago=0.0):
    ts = (datetime.now(timezone.utc) - timedelta(hours=hours_ago)).isoformat()
    tid = db.insert_trade({"mode": "paper", "symbol": "BTC/USDT", "side": "buy", "entry_price": 100.0,
                           "quantity": 1.0, "opened_at": ts})
    db.close_trade(tid, 100.0 + pnl, pnl, pnl, "signal_sell", closed_at=ts)


def threshold(value=None):
    params = engine.load_params()
    if value is not None:
        params["net_threshold"] = value
        engine.save_params(params)
    return engine.load_params()["net_threshold"]


def test_recent_winners_lower_the_bar_even_with_a_bad_old_record():
    for _ in range(40):
        closed(-1.0, hours_ago=2)
    for _ in range(20):
        closed(+1.0)
    threshold(2.0)
    engine.self_tune()
    assert threshold() == pytest.approx(1.95)


def test_recent_losers_raise_the_bar_but_never_past_the_cap():
    for _ in range(20):
        closed(-1.0)
    threshold(2.5)
    engine.self_tune()
    assert threshold() == pytest.approx(2.5)


def test_a_day_without_trades_lowers_the_bar_one_step_per_day():
    closed(-1.0, hours_ago=30)
    threshold(2.2)
    engine.relax_if_idle()
    assert threshold() == pytest.approx(2.1)
    engine.relax_if_idle()                      # same day: no second step
    assert threshold() == pytest.approx(2.1)
    assert db.get_param_history()[0]["source"] == "idle_relax"


def test_a_recent_trade_means_no_relaxing():
    closed(-1.0, hours_ago=2)
    threshold(2.2)
    engine.relax_if_idle()
    assert threshold() == pytest.approx(2.2)


def test_relaxing_stops_at_the_floor():
    threshold(1.0)
    engine.relax_if_idle()
    assert threshold() == pytest.approx(1.0)


def test_a_week_without_trades_also_opens_the_other_filters():
    closed(-1.0, hours_ago=8 * 24)
    params = engine.load_params()
    params.update(net_threshold=1.0, adx_min=10.0, factor_weights={"rsi": 0.6})
    engine.save_params(params)
    engine.relax_if_idle()
    after = engine.load_params()
    assert after["adx_min"] == 5.0 and after["factor_weights"]["rsi"] == pytest.approx(0.7)


def test_one_idle_day_does_not_undo_what_reflection_learned():
    closed(-1.0, hours_ago=30)
    params = engine.load_params()
    params.update(net_threshold=2.0, adx_min=20.0, factor_weights={"trend": 0.5})
    engine.save_params(params)
    engine.relax_if_idle()
    after = engine.load_params()
    assert after["net_threshold"] == pytest.approx(1.9)
    assert after["adx_min"] == 20.0 and after["factor_weights"] == {"trend": 0.5}


def test_no_relaxing_when_the_fee_gate_is_what_blocks_entries():
    closed(-1.0, hours_ago=30)
    threshold(2.2)
    db.set_state("last_fee_block_at", datetime.now(timezone.utc).isoformat())
    engine.relax_if_idle()
    assert threshold() == pytest.approx(2.2)
