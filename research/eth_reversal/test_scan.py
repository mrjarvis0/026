import numpy as np
import pandas as pd
import pytest

from scan import find, resolve
from test_strategy import bars, dump


def with_time(df):
    df.insert(0, "time", pd.date_range("2027-01-01", periods=len(df), freq="15min", tz="UTC"))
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


# --- flaws found on 2026-12-14, one test each -------------------------------------------------------

import json                                                                      # noqa: E402

import scan                                                                      # noqa: E402

DOWN = lambda ts: False


def flat(df, a, b, price):
    for i in range(a, b):
        df.loc[i, ["open", "high", "low", "close", "volume"]] = [price, price + 0.05, price - 0.05, price, 10.0]


def test_signals_from_before_the_freeze_never_count_as_evidence():
    df = dump(bars())
    df.loc[204, "open"], df.loc[204, "close"] = 95.95, 96.04
    df.insert(0, "time", pd.date_range("2026-12-01", periods=len(df), freq="15min", tz="UTC"))
    [s] = find(df, DOWN)
    assert s["qualifies"] is False


def test_a_big_fall_is_not_lost_because_a_small_one_fired_an_hour_earlier():
    df = dump(bars())                                  # 3.25 % shape at bar 204
    df.loc[207, ["open", "high", "low", "close", "volume"]] = [96.8, 96.85, 94.0, 94.1, 60.0]
    df.loc[208, ["open", "high", "low", "close", "volume"]] = [94.1, 95.5, 94.0, 95.0, 40.0]   # 5 % under the high
    found = find(with_time(df), DOWN)
    assert [x["qualifies"] for x in found] == [False, True]


def test_the_same_moment_is_not_written_twice_when_the_window_moves():
    first = {"time": "2027-01-03T03:00:00+00:00", "drop": 0.03, "daily_up": False, "qualifies": False}
    again = dict(first, time="2027-01-03T03:45:00+00:00")        # 45 minutes later: the same event
    later = dict(first, time="2027-01-03T09:00:00+00:00")
    known = scan.merge({first["time"]: first}, [again, later])
    assert sorted(known) == [first["time"], later["time"]]
    qualifying = dict(again, qualifies=True)                     # a test signal is never swallowed by an info one
    assert qualifying["time"] in scan.merge({first["time"]: first}, [qualifying])


def test_a_signal_older_than_the_window_still_gets_its_result(tmp_path, monkeypatch):
    old = with_time(dump(bars(n=500)))
    flat(old, 205, 400, 96.8)
    recent = bars(n=300)
    recent.insert(0, "time", pd.date_range("2027-03-01", periods=300, freq="15min", tz="UTC"))
    daily = pd.DataFrame({"time": pd.date_range("2026-10-01", periods=120, freq="D", tz="UTC"), "close": 100.0})

    def fetch(interval, n, start=None):
        if interval == "1d":
            return daily
        return old.iloc[200:200 + n].reset_index(drop=True) if start is not None else recent

    monkeypatch.setattr(scan, "fetch", fetch)
    record = {"time": old["time"].iat[204].isoformat(), "drop": 0.05, "daily_up": False, "qualifies": True}
    (tmp_path / "signals.jsonl").write_text(json.dumps(record) + "\n", encoding="utf-8")
    scan.main(tmp_path)
    [saved] = [json.loads(x) for x in (tmp_path / "signals.jsonl").read_text(encoding="utf-8").splitlines()]
    assert saved["exit_reason"] == "time" and "outcome_net" in saved


def test_a_crash_while_saving_keeps_the_old_record(tmp_path, monkeypatch):
    path = tmp_path / "signals.jsonl"
    path.write_text('{"time": "a"}\n', encoding="utf-8")
    monkeypatch.setattr(scan.os, "replace", lambda *a: (_ for _ in ()).throw(OSError("power cut")))
    with pytest.raises(OSError):
        scan.save(path, [{"time": "b"}])
    assert path.read_text(encoding="utf-8") == '{"time": "a"}\n'


def rec(day, net, bars_held=96):
    at = pd.Timestamp("2027-01-01", tz="UTC") + pd.Timedelta(days=day)
    return {"time": at.isoformat(), "qualifies": True, "outcome_net": net, "bars": bars_held}


def test_no_verdict_before_thirty_trades_and_one_position_at_a_time():
    overlapping = [rec(0, 0.01), rec(0.5, 0.01), rec(2, 0.01)]     # the second arrives while holding
    v = scan.verdict(overlapping)
    assert v["trades"] == 2 and v["verdict"] == "not enough (2/30)"


def test_the_frozen_pass_rule():
    good = [rec(i * 9, 0.02 if i % 3 else -0.005) for i in range(40)]
    bad = [rec(i * 9, -0.01 if i % 3 else 0.005) for i in range(40)]
    assert scan.verdict(good)["verdict"] == "PASS" and scan.verdict(bad)["verdict"] == "FAIL"
    assert scan.verdict(good)["trades"] == 40


def test_a_losing_stretch_does_not_pass_on_a_good_average():
    lumpy = [rec(i, 0.001) for i in range(29)] + [rec(200, -0.001), rec(300, 0.5)]
    assert scan.verdict(lumpy)["mean"] > 0 and scan.verdict(lumpy)["verdict"] == "FAIL"
