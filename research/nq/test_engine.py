"""Checks for costs.py, engine.py, strategies.py, run.py.  Run: python -m research.nq.test_engine"""
from __future__ import annotations

import numpy as np
import pandas as pd

from research.nq.costs import MNQ, NQ
from research.nq.engine import run


def make_bars(opens, closes=None, ids=None):
    """1-minute UTC bars; closes default to opens, one contract unless ids given."""
    opens = np.asarray(opens, dtype=float)
    closes = opens if closes is None else np.asarray(closes, dtype=float)
    idx = pd.date_range("2024-01-02 14:30", periods=len(opens), freq="1min", tz="UTC", name="ts_event")
    return pd.DataFrame(
        {"open": opens, "high": np.maximum(opens, closes), "low": np.minimum(opens, closes),
         "close": closes, "volume": 1, "instrument_id": 1 if ids is None else np.asarray(ids)},
        index=idx,
    )


def fixed(target):
    return lambda bars: np.asarray(target)


def test_buy_fills_higher():
    assert NQ.fill_price(100.0, +1) == 100.25


def test_sell_fills_lower():
    assert NQ.fill_price(100.0, -1) == 99.75


def test_fee_scales_with_contracts():
    assert abs(NQ.fee(3) - 6.30) < 1e-9
    assert abs(NQ.fee(-2) - 4.20) < 1e-9


def test_mnq_point_value():
    assert MNQ.point_value == 2.0


def test_round_trip_known_pnl():
    r = run(make_bars([100, 100, 105, 110]), fixed([1, 1, 0, 0]), NQ)
    assert len(r.trades) == 1
    assert abs(r.gross - 200.0) < 1e-9
    assert abs(r.slippage - 10.0) < 1e-9
    assert abs(r.fees - 4.20) < 1e-9
    assert abs(r.net - 185.80) < 1e-9


def test_roll_gap_is_not_pnl():
    ids = [1, 1, 1, 2, 2, 2]
    r = run(make_bars([100] * 3 + [600] * 3, ids=ids), fixed([1] * 6), NQ)
    assert len(r.trades) == 2
    assert abs(r.gross) < 1e-9
    assert abs(r.fees - 8.40) < 1e-9
    assert abs(r.slippage - 20.0) < 1e-9
    assert abs(r.net - (-28.40)) < 1e-9


def test_totals_reconcile():
    rng = np.random.default_rng(7)
    px = 15000 + np.cumsum(rng.normal(0, 3, 500))
    ids = np.repeat([1, 2, 3, 4], 125)
    target = np.repeat(rng.integers(-1, 2, 50), 10)
    r = run(make_bars(px, px + rng.normal(0, 1, 500), ids=ids), fixed(target), NQ)
    assert len(r.trades) > 3
    assert abs(r.trades.fees.sum() - r.fees) < 1e-6
    assert abs(r.trades.slippage.sum() - r.slippage) < 1e-6
    assert abs(r.gross - r.fees - r.slippage - r.net) < 1e-6
    assert abs(r.equity.iloc[-1] - r.net) < 1e-6


def test_flip_pays_two_contracts():
    r = run(make_bars([100] * 5), fixed([1, 1, -1, -1, 0]), NQ)
    assert abs(r.fees - 4 * 2.10) < 1e-9
    assert len(r.trades) == 2


def test_open_position_closed_at_end():
    bars = make_bars([100, 101, 102, 103])
    r = run(bars, fixed([1, 1, 1, 1]), NQ)
    assert len(r.trades) == 1
    assert r.trades.exit_ts.iloc[0] == bars.index[-1]


def test_empty_and_single_bar():
    for n in (0, 1):
        r = run(make_bars([100] * n), fixed([0] * n), NQ)
        assert len(r.trades) == 0 and r.net == 0.0


def test_bad_strategy_output_raises():
    bars = make_bars([100] * 4)
    for bad in ([1, 1, 1], [1, np.nan, 0, 0], [1, 0.5, 0, 0]):
        try:
            run(bars, fixed(bad), NQ)
        except ValueError:
            continue
        raise AssertionError(f"no ValueError for {bad}")


def test_no_lookahead():
    from research.nq.strategies import ema_cross
    rng = np.random.default_rng(3)
    bars = make_bars(15000 + np.cumsum(rng.normal(0, 3, 500)))
    full = ema_cross()(bars)
    for cut in (300, 400, 499):
        assert ema_cross()(bars.iloc[:cut + 1])[cut] == full[cut]


def test_report_lists_assumptions_and_year_table():
    from research.nq.run import build_report
    from research.nq.strategies import ema_cross
    rng = np.random.default_rng(5)
    bars = make_bars(15000 + np.cumsum(rng.normal(0, 30, 500)))
    bars.index = pd.date_range("2023-06-01", periods=500, freq="1D", tz="UTC", name="ts_event")
    r = run(bars, ema_cross(5, 20), NQ)
    text = build_report(r, NQ, bars)
    for needle in ("fee_per_side", "slippage_ticks", "gross", "net", "2023", "2024"):
        assert needle in text, needle


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
    print("OK")
