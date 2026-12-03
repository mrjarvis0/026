import numpy as np
import pandas as pd

import dvol
import lab


def test_dvol_pages_run_backwards_and_join():
    hour = 3_600_000
    start = int(dvol.START.timestamp() * 1000)
    bars = [[start + i * hour, 0, 0, 0, float(i)] for i in range(5)]
    pages = iter([{"data": bars[3:], "continuation": start + 2 * hour}, {"data": bars[:3], "continuation": None}])
    s = dvol.fetch("BTC", get=lambda url: next(pages), pause=0)
    assert list(s) == [0.0, 1.0, 2.0, 3.0, 4.0] and s.index[0] == dvol.START


def test_training_stops_a_horizon_before_the_judged_period():
    t = pd.Series(pd.date_range("2022-12-31 00:00", "2024-01-02", freq="1h", tz="UTC"))
    train, judge = lab.masks(t, pd.Timestamp("2023-01-01", tz="UTC"), pd.Timestamp("2024-01-01", tz="UTC"), horizon=4)
    assert t[train].max() == pd.Timestamp("2022-12-31 19:00", tz="UTC")  # its label ends before 2023
    assert t[judge].min() == pd.Timestamp("2023-01-01", tz="UTC")
    assert t[judge].max() == pd.Timestamp("2023-12-31 23:00", tz="UTC")


def test_walk_forward_never_trains_on_the_quarter_it_scores():
    t = pd.Series(pd.date_range("2022-01-01", "2023-12-31", freq="1h", tz="UTC"))
    d = pd.DataFrame({"_time": t, "x": np.arange(len(t), dtype=float)})
    y = (np.arange(len(t)) % 7 == 0).astype(float)
    seen = []

    class Spy:
        def fit(self, x, y):
            self.last = x.x.max()
            return self

        def predict_proba(self, x):
            seen.append((self.last, x.x.min(), x.x.max()))
            return np.c_[1 - x.x / 1e6, x.x / 1e6]

    lab.scores(d, y, ["x"], Spy, pd.Timestamp("2023-01-01", tz="UTC"), pd.Timestamp("2024-01-01", tz="UTC"), 4, "QS")
    scored = [(last, first) for last, first, end in seen if first >= 24 * 365]  # skip the train-score calls
    assert len(scored) == 4 and all(first - last > 4 for last, first in scored)
