"""Every new feature must use only what existed at that hour."""
import numpy as np
import pandas as pd

import features


def _five_minute(n=12 * 24 * 45, seed=0):
    rng = np.random.default_rng(seed)
    close = 100 * np.exp(np.cumsum(rng.normal(0, 0.002, n)))
    return pd.DataFrame({"open": close, "high": close * 1.001, "low": close * 0.999, "close": close,
                         "volume": rng.lognormal(3, 0.4, n), "quote": rng.lognormal(8, 0.4, n),
                         "trades": rng.integers(50, 200, n), "taker_buy": rng.lognormal(2, 0.4, n)},
                        index=pd.date_range("2024-01-01", periods=n, freq="5min", tz="UTC"))


def _futures(index, seed=1):
    rng = np.random.default_rng(seed)
    m = pd.DataFrame({"oi": rng.uniform(90, 110, len(index)), "top_ls": rng.uniform(1, 2, len(index)),
                      "all_ls": rng.uniform(1, 2, len(index)), "taker_ratio": rng.uniform(0.5, 1.5, len(index))}, index=index)
    return m, pd.Series(rng.normal(0.0001, 0.0001, len(index[::96])), index=index[::96])


def test_coin_features_do_not_change_when_the_future_is_removed():
    d = _five_minute()
    m, fund = _futures(d.index)
    dvol = pd.Series(np.linspace(40, 80, len(d) // 12), index=d.index[::12])
    full = features.coin_features(d, m, fund, dvol)
    t = full.index[900]
    cut = features.coin_features(d[d.index < t], m[m.index <= t], fund[fund.index <= t], dvol[dvol.index + pd.Timedelta("1h") <= t])
    pd.testing.assert_series_equal(cut.loc[t], full.loc[t], check_names=False, rtol=1e-6)
    assert len(full.columns) > 30


def test_an_hour_sees_only_candles_that_have_closed():
    d = _five_minute()
    m, fund = _futures(d.index)
    dvol = pd.Series(50.0, index=d.index[::12])
    t = pd.Timestamp("2024-02-01 12:00", tz="UTC")
    poked = d.copy()
    poked.loc[t:, ["high", "close"]] *= 3                 # everything from the 12:00 candle on
    a = features.coin_features(d, m, fund, dvol).loc[t]
    b = features.coin_features(poked, m, fund, dvol).loc[t]
    pd.testing.assert_series_equal(a, b)


def test_labels_look_only_forward():
    idx = pd.date_range("2024-01-01", periods=600, freq="1h", tz="UTC")
    h = pd.DataFrame({"high": 100.0, "low": 100.0, "close": 100.0}, index=idx)
    h["close"] = 100 + np.random.default_rng(4).normal(0, 0.3, 600)
    h["high"], h["low"] = h.close + 0.1, h.close - 0.1
    h.iloc[503, h.columns.get_loc("high")] = 130.0
    y, way = features.surprise_labels(h, horizon=4)
    assert y.iloc[500] == 1 and way.iloc[500] == 1
    assert y.iloc[503] == 0                  # the bar itself is not its own future
    assert np.isnan(y.iloc[-1])              # unknown, not "no"


def test_cross_coin_features_leave_the_coin_itself_out():
    idx = pd.date_range("2024-01-01", periods=5, freq="1h", tz="UTC")
    frames = {c: pd.DataFrame({"rv_4h_x": [v] * 5}, index=idx) for c, v in (("A", 1.0), ("B", 2.0), ("C", 6.0))}
    out = features.add_cross(frames)
    assert out["A"].others_rv_4h_x.iloc[0] == 4.0 and out["C"].others_rv_4h_x.iloc[0] == 1.5
    assert out["A"].others_spiking.iloc[0] == 2.0   # B and C are above 1.5
