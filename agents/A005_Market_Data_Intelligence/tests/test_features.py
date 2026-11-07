"""Behavior tests for the pure feature functions (None, never a guess)."""
import math

from agents.A005_Market_Data_Intelligence.core.features import (
    Bar1s,
    book_imbalance,
    log_return,
    mid_and_spread_bps,
    realized_vol,
    relative_strength,
    taker_buy_ratio,
    volume_burst_z,
)


def _bars(closes, volume=1.0, taker_frac=0.5, t0=0):
    return [
        Bar1s(t0 + i * 1000, c, c, c, c, volume, volume * taker_frac)
        for i, c in enumerate(closes)
    ]


def test_imbalance_all_bids_is_plus_one():
    assert book_imbalance([(100.0, 5.0)], []) == 1.0


def test_imbalance_balanced_is_zero():
    assert book_imbalance([(100.0, 3.0)], [(100.1, 3.0)]) == 0.0


def test_imbalance_none_when_both_empty():
    assert book_imbalance([], []) is None


def test_spread_bps_known_book():
    mid, spread = mid_and_spread_bps([(100.0, 1.0)], [(100.1, 1.0)])
    assert math.isclose(mid, 100.05)
    assert math.isclose(spread, 0.1 / 100.05 * 1e4)
    assert math.isclose(spread, 9.995, abs_tol=1e-3)


def test_spread_none_when_a_side_empty():
    assert mid_and_spread_bps([], [(100.1, 1.0)]) is None


def test_taker_buy_ratio_half():
    assert taker_buy_ratio(_bars([100.0] * 10), 10) == 0.5


def test_ratio_none_when_no_volume():
    assert taker_buy_ratio(_bars([100.0] * 10, volume=0.0), 10) is None


def test_log_return_known():
    assert math.isclose(log_return(_bars([100.0, 101.0]), 1), math.log(1.01))


def test_returns_none_when_too_few_bars():
    assert log_return(_bars([100.0]), 1) is None
    assert log_return(_bars([100.0, 101.0]), 5) is None
    assert taker_buy_ratio(_bars([100.0] * 3), 10) is None
    assert realized_vol(_bars([100.0] * 5), 60) is None
    assert volume_burst_z(_bars([100.0] * 10)) is None


def test_log_return_none_on_gap():
    bars = [Bar1s(0, 100, 100, 100, 100, 1, 0), Bar1s(5000, 101, 101, 101, 101, 1, 0)]
    assert log_return(bars, 1) is None


def test_realized_vol_flat_is_zero():
    assert realized_vol(_bars([100.0] * 70), 60) == 0.0


def test_volume_burst_z_spike():
    bars = _bars([100.0] * 300)
    vols = [1.0 + (0.01 if i % 2 else -0.01) for i in range(300)]
    bars = [Bar1s(b.ts, b.open, b.high, b.low, b.close, v, 0.0) for b, v in zip(bars, vols)]
    bars[-5:] = [Bar1s(b.ts, b.open, b.high, b.low, b.close, 50.0, 0.0) for b in bars[-5:]]
    assert volume_burst_z(bars) > 5


def test_volume_burst_none_on_constant_history():
    assert volume_burst_z(_bars([100.0] * 300)) is None


def test_volume_burst_none_on_noise_level_std():
    vols = [1.0 + (1e-15 if i % 2 else 0.0) for i in range(300)]  # float-noise std, not a real distribution
    bars = [Bar1s(i * 1000, 100, 100, 100, 100, v, 0.0) for i, v in enumerate(vols)]
    bars[-5:] = [Bar1s(b.ts, 100, 100, 100, 100, 50.0, 0.0) for b in bars[-5:]]
    assert volume_burst_z(bars) is None


def test_relative_strength_none_if_either_missing():
    assert relative_strength(None, 0.01) is None
    assert relative_strength(0.01, None) is None
    assert math.isclose(relative_strength(0.03, 0.01), 0.02)
