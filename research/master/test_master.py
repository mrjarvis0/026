"""Master study: the checker itself must catch wrong rows, and thresholds use only the early period."""
import numpy as np
import pandas as pd

import study


def _frame():
    rng = np.random.default_rng(1)
    close = 0.5 * np.exp(np.cumsum(rng.normal(0, 0.001, 3000)))
    close[1000:] *= 1.06
    return pd.DataFrame({"open": close, "high": close * 1.0004, "low": close * 0.9996, "close": close, "volume": 1.0,
                         "taker_buy": 0.5}, index=pd.date_range("2024-01-01", periods=3000, freq="5min", tz="UTC"))


def test_raw_check_passes_true_rows_and_catches_every_kind_of_lie(monkeypatch):
    import events
    df = _frame()
    monkeypatch.setattr(study, "load", lambda coin, tf: df)
    rows = pd.DataFrame(events.find(df, "5m"))
    assert len(rows) == 1 and study.check_rows("XRP", rows) == 0
    for column, value in (("start_utc", rows.start_utc.iloc[0] - pd.Timedelta("1h")), ("move_pct", 19.6),
                          ("price_start", 0.51), ("duration_min", 2)):
        wrong = rows.copy()
        wrong.loc[0, column] = value
        assert study.check_rows("XRP", wrong) == 1, column


def test_flat_or_untraded_candles_are_not_a_comparison():
    flat = pd.DataFrame({"high": [1.0] * 10, "low": [1.0] * 10, "volume": [0.0] * 10})
    live = pd.DataFrame({"high": np.linspace(1, 2, 10), "low": np.linspace(0.9, 1.9, 10), "volume": [5.0] * 10})
    assert study.thin(flat, 10) and study.thin(None, 10)
    assert not study.thin(live, 10)
    assert study.thin(live.iloc[:3], 10)  # a few candles out of the many expected
