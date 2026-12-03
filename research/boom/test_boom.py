"""The ways a boom detector can lie, each pinned by a test: future data in the features, a wrong
label, a split that leaks, a score that "finds" signal in noise."""
import numpy as np
import pandas as pd
import pytest

import boom


def frame(n=3000, seed=0, freq="15min"):
    rng = np.random.default_rng(seed)
    close = 100 * np.exp(np.cumsum(rng.normal(0, 0.002, n)))
    wick = np.abs(rng.normal(0, 0.001, (2, n)))
    open_ = np.r_[close[0], close[:-1]]
    return pd.DataFrame({
        "Open": open_,
        "High": np.maximum(open_, close) * (1 + wick[0]),
        "Low": np.minimum(open_, close) * (1 - wick[1]),
        "Close": close,
        "Volume": rng.lognormal(3, 0.5, n),
    }, index=pd.date_range("2025-01-01", periods=n, freq=freq, tz="UTC"))


def test_features_never_see_the_future():
    df, btc = frame(), frame(seed=1)
    full = boom.features(df, btc)
    for t in (600, 1234, 2999):
        cut = boom.features(df.iloc[: t + 1], btc.iloc[: t + 1])
        pd.testing.assert_series_equal(cut.iloc[-1], full.iloc[t], check_names=False, atol=1e-9)
    # and changing the future must not change the past
    poked = df.copy()
    poked.iloc[2000:, poked.columns.get_loc("Close")] *= 3
    pd.testing.assert_frame_equal(boom.features(poked, btc).iloc[:2000], full.iloc[:2000])


def _flat(n=700):
    idx = pd.date_range("2025-01-01", periods=n, freq="15min", tz="UTC")
    rng = np.random.default_rng(3)
    close = 100 * (1 + rng.choice([-1, 1], n) * 0.001)
    return pd.DataFrame({"Open": close, "High": close, "Low": close, "Close": close, "Volume": 1.0}, index=idx)


def test_label_is_the_barrier_hit_first_within_the_horizon():
    df = _flat()
    col = df.columns.get_loc
    base = df.Close.iloc[599]
    df.iloc[602, col("High")] = base * 1.10   # up first
    df.iloc[603, col("Low")] = base * 0.90
    y = boom.labels(df, horizon=4, k=3.0, floor=0.005)
    assert y.iloc[599] == 1
    df.iloc[601, col("Low")] = base * 0.90    # now down comes first
    assert boom.labels(df, horizon=4, k=3.0, floor=0.005).iloc[599] == -1
    assert y.iloc[590] == 0                   # nothing within 4 bars
    assert np.isnan(y.iloc[-1])               # future not observed: unknown, not "no boom"


def test_both_barriers_in_one_bar_is_unknown():
    df = _flat()
    base = df.Close.iloc[599]
    df.iloc[600, df.columns.get_loc("High")] = base * 1.10
    df.iloc[600, df.columns.get_loc("Low")] = base * 0.90
    assert np.isnan(boom.labels(df, horizon=4, k=3.0, floor=0.005).iloc[599])


def test_split_is_by_time_with_a_gap_the_length_of_the_horizon():
    idx = pd.date_range("2025-01-01", periods=1000, freq="1h", tz="UTC")
    times = pd.Series(idx.append(idx))  # two symbols share the clock
    train, valid, hold = boom.split(times, horizon=pd.Timedelta("24h"))
    assert times[train].max() + pd.Timedelta("24h") < times[valid].min()
    assert times[valid].max() + pd.Timedelta("24h") < times[hold].min()
    assert 0.55 < train.mean() < 0.62 and 0.17 < hold.mean() < 0.21


def test_alerts_are_not_repeated_while_the_same_horizon_runs():
    got = boom.decluster(np.array([True, True, False, True, True, False, True]), np.array(["a"] * 7), horizon=3)
    assert got.tolist() == [True, False, False, True, False, False, True]
    two = boom.decluster(np.array([True, True]), np.array(["a", "b"]), horizon=3)
    assert two.tolist() == [True, True]


def test_noise_shows_no_edge_and_a_planted_signal_is_found():
    rng = np.random.default_rng(5)
    n = 40_000
    x = pd.DataFrame({"a": rng.normal(size=n), "b": rng.normal(size=n)})
    times = pd.Series(pd.date_range("2025-01-01", periods=n, freq="15min", tz="UTC"))
    sym = np.array(["a"] * n)
    noise = (rng.random(n) < 0.05).astype(float)
    planted = (rng.random(n) < np.where(x.a > 1.5, 0.5, 0.02)).astype(float)
    for y, found in ((noise, False), (planted, True)):
        r = boom.study(x, y, times, sym, horizon=4, bar=pd.Timedelta("15min"), model="logistic")
        assert (r["valid"]["lift_low"] > 1.5) == found, r["valid"]


def test_symbols_that_are_not_crypto_are_left_out():
    assert "XAUT" not in boom.SYMBOLS and "NVDAB" not in boom.SYMBOLS and "BTC" in boom.SYMBOLS
