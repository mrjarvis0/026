"""Idea Lab Task 1: cost-aware engine and trade extraction."""
from __future__ import annotations

import sys
from pathlib import Path

T03_ROOT = Path(__file__).resolve().parent.parent
if str(T03_ROOT) not in sys.path:
    sys.path.insert(0, str(T03_ROOT))

import numpy as np
import pandas as pd
import pytest

from core.lab.engine import CostModel, backtest, summarize, trade_returns

COST = CostModel()  # fee 0.001 + slippage 0.0005 = 0.0015 per side
SIDE = 0.0015


def _idx(n):
    return pd.date_range("2024-01-01", periods=n, freq="h")


def test_signal_known_at_t_cannot_earn_on_bar_t():
    close = pd.Series(100.0 * 1.01 ** np.arange(10), index=_idx(10))
    pos = pd.Series(False, index=close.index)
    pos.iloc[5] = True
    net = backtest(pos, close, COST)
    assert net.iloc[5] == 0.0
    assert net.iloc[6] == pytest.approx(0.01 - SIDE, abs=1e-12)  # gross move minus entry cost
    assert net.iloc[7] == pytest.approx(-SIDE, abs=1e-12)  # exit cost, flat afterwards (applied 0 -> no gross)


def test_cost_arithmetic_hand_computed():
    close = pd.Series([100.0, 101.0, 101.0], index=_idx(3))
    pos = pd.Series([True, False, False], index=close.index)
    net = backtest(pos, close, COST)
    assert net.iloc[0] == 0.0
    assert net.iloc[1] == pytest.approx(0.01 - SIDE, abs=1e-12)
    assert net.iloc[2] == pytest.approx(-SIDE, abs=1e-12)
    assert net.sum() == pytest.approx(0.01 - SIDE * 2, abs=1e-12)


def test_trade_return_compounds_net_including_exit_cost_bar():
    close = pd.Series([100.0, 101.0, 101.0], index=_idx(3))
    pos = pd.Series([True, False, False], index=close.index)
    net = backtest(pos, close, COST)
    trades = trade_returns(pos, net)
    assert len(trades) == 1
    assert trades[0] == pytest.approx((1 + 0.01 - SIDE) * (1 - SIDE) - 1, abs=1e-12)


def test_always_flat_has_zero_trades_and_none_metrics():
    close = pd.Series([100.0, 101.0, 99.0, 100.0], index=_idx(4))
    pos = pd.Series(False, index=close.index)
    net = backtest(pos, close, COST)
    assert (net == 0.0).all()
    trades = trade_returns(pos, net)
    s = summarize(net, trades, 8760)
    assert trades == []
    assert s["n_trades"] == 0
    assert s["sharpe_bar"] is None
    assert s["hit_rate"] is None
    assert s["bars"] == 4
    assert s["net_return"] == 0.0
    assert s["max_drawdown"] == 0.0


def test_open_trade_at_end_is_closed_on_last_bar():
    close = pd.Series([100.0, 100.0, 100.0, 100.0, 102.0, 104.0], index=_idx(6))
    pos = pd.Series([False, False, False, True, True, True], index=close.index)
    net = backtest(pos, close, COST)
    trades = trade_returns(pos, net)
    assert len(trades) == 1  # still-open trade counted, closed at the last bar (no exit cost bar exists)
    # hand computed: entry bar 4 earns 102/100-1 minus one side; bar 5 earns 104/102-1; no exit bar
    assert trades[0] == pytest.approx((1 + 0.02 - SIDE) * (104 / 102) - 1, abs=1e-12)


def test_two_trades_and_summary_metrics():
    close = pd.Series([100, 102, 102, 100, 100, 101, 101.0], index=_idx(7))
    pos = pd.Series([True, False, False, True, False, False, False], index=close.index)
    net = backtest(pos, close, COST)
    trades = trade_returns(pos, net)
    assert len(trades) == 2
    assert trades[0] > 0 and trades[1] < 0
    s = summarize(net, trades, 8760)
    assert s["n_trades"] == 2
    assert s["hit_rate"] == 0.5
    assert s["net_return"] == pytest.approx(float(np.prod(1 + net.to_numpy()) - 1), abs=1e-12)
    assert s["max_drawdown"] < 0
    assert s["sharpe_bar"] == pytest.approx(net.mean() / net.std(ddof=1), abs=1e-12)


def test_never_returns_nan():
    close = pd.Series([100.0, 101.0, np.nan, 102.0], index=_idx(4))
    pos = pd.Series(True, index=close.index)
    with pytest.raises(ValueError, match=str(close.index[2])):
        backtest(pos, close, COST)


def test_inputs_not_mutated_and_index_must_match():
    close = pd.Series([100.0, 101.0, 102.0], index=_idx(3))
    pos = pd.Series([True, True, False], index=close.index)
    c0, p0 = close.copy(), pos.copy()
    net = backtest(pos, close, COST)
    pd.testing.assert_series_equal(close, c0)
    pd.testing.assert_series_equal(pos, p0)
    assert net.index.equals(close.index)
    assert not net.isna().any()
    with pytest.raises(ValueError):
        backtest(pos.iloc[:2], close, COST)


def test_nan_position_raises_not_silently_long():
    close = pd.Series([100.0, 101.0, 102.0, 103.0], index=_idx(4))
    pos = pd.Series([1.0, 1.0, np.nan, 0.0], index=close.index)
    with pytest.raises(ValueError, match=str(close.index[2])):
        backtest(pos, close, COST)
    with pytest.raises(ValueError, match=str(close.index[2])):
        trade_returns(pos, pd.Series(0.0, index=close.index))


def test_short_position_raises():
    close = pd.Series([100.0, 101.0, 102.0, 103.0], index=_idx(4))
    pos = pd.Series([0, -1, -1, 0], index=close.index)
    with pytest.raises(ValueError, match=str(close.index[1])):
        backtest(pos, close, COST)
    with pytest.raises(ValueError):
        backtest(pd.Series([0.0, 0.5, 0.0, 0.0], index=close.index), close, COST)


def test_bool_and_int_positions_accepted_and_equal():
    close = pd.Series([100.0, 101.0, 102.0, 101.0], index=_idx(4))
    b = pd.Series([True, True, False, False], index=close.index)
    nb = backtest(b, close, COST)
    pd.testing.assert_series_equal(nb, backtest(b.astype(int), close, COST))
    pd.testing.assert_series_equal(nb, backtest(b.astype(float), close, COST))
    assert trade_returns(b.astype(int), nb) == trade_returns(b, nb)


@pytest.mark.parametrize("bad", [0.0, -1.0, np.inf])
def test_bad_close_raises_naming_index(bad):
    close = pd.Series([100.0, 101.0, bad, 102.0], index=_idx(4))
    pos = pd.Series(False, index=close.index)
    with pytest.raises(ValueError, match=str(close.index[2])):
        backtest(pos, close, COST)


def test_empty_series_metrics_are_none():
    s = summarize(pd.Series([], dtype=float), [], 8760)
    assert s["bars"] == 0
    assert s["n_trades"] == 0
    assert s["net_return"] is None and s["max_drawdown"] is None
    assert s["sharpe_bar"] is None and s["hit_rate"] is None


def test_trade_returns_index_mismatch_raises():
    idx = _idx(4)
    pos = pd.Series([True, False, False, False], index=idx)
    with pytest.raises(ValueError):
        trade_returns(pos, pd.Series(0.0, index=_idx(5)[1:]))
