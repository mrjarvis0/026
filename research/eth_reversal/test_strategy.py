"""The detector and the trade simulation do what PREREGISTRATION.md says. python -m pytest research/eth_reversal -q"""
import numpy as np
import pandas as pd
import pytest

from strategy import signals, simulate

N = 300


def bars(n=N, price=100.0):
    o = np.full(n, price)
    return pd.DataFrame({"open": o.copy(), "high": o + 0.05, "low": o - 0.05, "close": o.copy(),
                         "volume": np.full(n, 10.0)})


def dump(df, at=200):
    """Bars at..at+3 fall 4 % on 5x volume; bar at+4 is green; bar at+5 is flat."""
    path = [99.0, 98.0, 97.0, 96.0]
    prev = 100.0
    for i, c in enumerate(path):
        df.loc[at + i, ["open", "high", "low", "close", "volume"]] = [prev, prev + 0.05, c - 0.05, c, 50.0]
        prev = c
    df.loc[at + 4, ["open", "high", "low", "close", "volume"]] = [96.0, 97.0, 95.9, 96.8, 30.0]
    return df


def test_the_shape_is_found_at_the_first_green_bar():
    assert signals(dump(bars()), D=0.03, V=3, trigger="green").tolist() == [204]


def test_break_trigger_needs_a_close_above_the_previous_high():
    df = dump(bars())
    df.loc[204, ["high", "close"]] = [97.3, 97.1]                           # previous high is 97.05
    assert signals(df, D=0.02, V=3, trigger="break").tolist() == [204]
    df.loc[204, "close"] = 97.0
    assert signals(df, D=0.02, V=3, trigger="break").tolist() == []


def test_no_volume_spike_or_too_small_a_drop_is_no_signal():
    df = dump(bars())
    df.loc[200:204, "volume"] = 10.0
    assert signals(df, D=0.03, V=3, trigger="green").tolist() == []
    assert signals(dump(bars()), D=0.06, V=3, trigger="green").tolist() == []


def test_only_one_signal_per_four_hours():
    df = dump(bars())
    df.loc[206, ["open", "high", "low", "close"]] = [96.5, 96.9, 96.4, 96.9]
    assert len(signals(df, D=0.03, V=3, trigger="green")) == 1


def test_the_future_cannot_change_a_signal():
    df = dump(bars())
    before = signals(df, D=0.03, V=3, trigger="green").tolist()
    df.loc[210:, ["open", "high", "low", "close", "volume"]] = [500.0, 501.0, 499.0, 500.0, 999.0]
    assert [i for i in signals(df, D=0.03, V=3, trigger="green").tolist() if i <= 204] == before


def test_target_hit_pays_costs_and_enters_at_the_next_open():
    df = dump(bars())
    df.loc[205, ["open", "high", "low", "close"]] = [96.8, 110.0, 96.7, 100.0]
    [t] = simulate(df, [204], R=2, H=16, fee=0.001, slip=0.0005)
    stop = 95.9 * 0.999                               # lowest low of the last 4 bars minus 0.1 %
    assert t["entry"] == 96.8 and t["reason"] == "target"
    assert t["exit"] == pytest.approx(96.8 + 2 * (96.8 - stop))
    gross = t["exit"] / t["entry"] - 1
    assert t["net"] == pytest.approx(gross - 0.003, abs=3e-4) and t["gross"] == pytest.approx(gross)


def test_stop_wins_when_one_bar_touches_both_and_gaps_fill_at_the_open():
    df = dump(bars())
    df.loc[205, ["open", "high", "low", "close"]] = [96.8, 120.0, 90.0, 100.0]
    assert simulate(df, [204], R=2, H=16)[0]["reason"] == "stop"
    df.loc[206, ["open", "high", "low", "close"]] = [90.0, 91.0, 89.0, 90.0]
    df.loc[205, ["open", "high", "low", "close"]] = [96.8, 96.9, 96.7, 96.8]
    [t] = simulate(df, [204], R=2, H=16)
    assert t["reason"] == "stop" and t["exit"] == 90.0


def test_time_exit_after_h_bars():
    df = dump(bars())
    for i in range(205, 230):
        df.loc[i, ["open", "high", "low", "close"]] = [96.8, 96.9, 96.7, 96.8]
    [t] = simulate(df, [204], R=3, H=16)
    assert t["reason"] == "time" and t["bars"] == 16


def test_hold_exit_keeps_one_position_at_a_time_and_uses_the_disaster_stop():
    from strategy import hold_trades
    df = dump(bars(n=500))
    for i in range(205, 400):
        df.loc[i, ["open", "high", "low", "close"]] = [96.8, 96.9, 96.7, 96.8]
    df.loc[350, "close"] = 98.0
    [t] = hold_trades(df, [204, 230], H=96, stop=None)        # the second signal arrives while holding
    assert t["bars"] == 96 and t["reason"] == "time" and t["gross"] == pytest.approx(96.8 / 96.8 - 1)
    df.loc[220, "low"] = 90.0
    [t] = hold_trades(df, [204], H=96, stop=0.05)
    assert t["reason"] == "stop" and t["exit"] == pytest.approx(96.8 * 0.95)
    assert t["net"] == pytest.approx(t["gross"] - 0.003, abs=3e-4)
