import numpy as np
import pandas as pd
import pytest

from scan import find, resolve
from test_strategy import bars, dump


def with_time(df):
    df.insert(0, "time", pd.date_range("2026-01-01", periods=len(df), freq="15min", tz="UTC"))
    return df


def test_finds_the_shape_and_marks_whether_it_meets_the_frozen_rule():
    df = with_time(dump(bars()))                       # about a 3.25 % drop
    daily_down = lambda ts: False                      # daily trend is down
    [s] = find(df, daily_down)
    assert s["time"] == df["time"].iat[204].isoformat() and s["daily_up"] is False
    assert s["qualifies"] is False                     # under 4 %: logged, not part of the forward test
    assert s["drop"] == pytest.approx(0.0325, abs=1e-3)


def test_a_four_percent_fall_qualifies_only_in_a_downtrend():
    df = with_time(dump(bars()))
    df.loc[204, "open"] = 95.95
    df.loc[204, "close"] = 96.04            # green, and 4.0 % under the 3 h high
    down, up = find(df, lambda ts: False), find(df, lambda ts: True)
    assert down[0]["qualifies"] is True and up[0]["qualifies"] is False


def test_outcome_is_filled_only_when_24_hours_have_passed_and_never_twice():
    df = with_time(dump(bars(n=500)))
    for i in range(205, 400):
        df.loc[i, ["open", "high", "low", "close"]] = [96.8, 96.9, 96.7, 96.8]
    record = find(df.iloc[:260], lambda ts: False)[0]
    assert resolve(record, df.iloc[:260]) == record          # only 55 bars after entry: still open
    done = resolve(record, df)
    assert done["outcome_net"] < 0 and done["exit_reason"] == "time"
    assert resolve(done, df) == done
