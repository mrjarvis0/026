import numpy as np
import pandas as pd

import onset


def frame(close, high=None, low=None):
    close = np.array(close, float)
    idx = pd.date_range("2025-01-01", periods=len(close), freq="1min", tz="UTC")
    return pd.DataFrame({"Open": np.r_[close[0], close[:-1]], "High": close if high is None else np.array(high, float),
                         "Low": close if low is None else np.array(low, float), "Close": close, "Volume": 1.0}, index=idx)


def test_first_hit_gives_the_minute_and_the_side_from_each_row():
    high = np.array([100, 100, 100, 103, 100, 100.0])
    low = np.array([100, 100, 100, 100, 97, 100.0])
    step, side = onset.first_hit(np.full(6, 100.0), high, low, np.full(6, 0.02), 4)
    assert step[0] == 3 and side[0] == 1  # the first barrier reached counts, the later drop does not
    assert step[4] == 0 and side[4] == 0  # nothing reached in the rows that are left
    assert step[1] == 2 and side[1] == 1 and step[3] == 1 and side[3] == -1


def test_a_trigger_needs_a_five_minute_move_over_the_floor_and_gives_its_direction():
    close = [100.0] * 700 + [100, 100, 100.2, 100.8, 101.5] + [101.5] * 100
    t = onset.triggers(frame(close), 0.01)
    assert t.i.tolist() == [704] and t.way.tolist() == [1]  # one alert per 60 minutes, not one per minute
    down = onset.triggers(frame([100.0] * 700 + [99.5, 98.7] + [98.7] * 100), 0.01)
    assert down.way.tolist() == [-1]
    assert len(onset.triggers(frame([100.0] * 900), 0.01)) == 0


def test_outcomes_start_at_the_next_open_and_pay_the_cost():
    close = [100.0] * 700 + [100, 100, 100, 100, 101.5] + [101.5] * 3 + [103.0] * 100
    high = list(close)
    d = frame(close, high=high)
    t = onset.triggers(d, 0.01)
    out = onset.outcomes(d, t, 0.01)
    assert out.entry.iloc[0] == 101.5  # open of the minute after the trigger
    assert out.first.iloc[0] == 1  # went on +1 % before it fell back 1 %
    assert round(out.net_60.iloc[0], 5) == round(103.0 / 101.5 - 1 - onset.COST, 5)
