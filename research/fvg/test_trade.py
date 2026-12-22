"""The gap traded: entry at the near edge (102), stop beyond the far edge (101 - 0.1 ATR), ATR 1, so risk 1.1."""
import numpy as np
import pandas as pd
import pytest

import trade

SIGNAL, FILL = (104, 103, 103.5), (103, 101.9, 102.5)


def run(bars, d=1):
    a = np.array(bars, dtype=float)
    top, bottom = (102, 101) if d == 1 else (99, 98)
    return trade.trade(a[:, 0], a[:, 1], a[:, 2], 0, d, top, bottom, 1.0)


def test_stop():
    out = run([SIGNAL, FILL, (102.6, 100.8, 101)])
    assert (out["r1"], out["r2"], out["entry"]) == (-1, -1, 102) and out["risk"] == pytest.approx(1.1)


def test_targets():
    out = run([SIGNAL, FILL, (103.2, 102.1, 103), (104.3, 103, 104)])
    assert (out["r1"], out["r2"]) == (1, 2)


def test_the_fill_candle_can_stop_but_not_win():
    assert run([SIGNAL, (105, 101.9, 102.5), (102.6, 100.8, 101)])["r1"] == -1
    assert run([SIGNAL, (103, 100.5, 102)])["r2"] == -1


def test_stop_and_target_in_one_candle_is_a_stop():
    assert run([SIGNAL, FILL, (105, 100.5, 102)])["r2"] == -1


def test_not_reached_means_no_trade():
    assert run([SIGNAL] + [(105, 103, 104)] * 60 + [(103, 101, 102)]) is None


def test_time_exit_at_the_close():
    out = run([SIGNAL, FILL] + [(102.6, 101.5, 102.55)] * 100)
    assert out["r2"] == pytest.approx(0.5)


def test_unknown_when_the_data_ends_first():
    out = run([SIGNAL, FILL, (103.2, 102.1, 103)])
    assert out["r1"] == 1 and out["r2"] is None


def test_a_short_is_the_mirror():
    bars = [(200 - lo, 200 - hi, 200 - c) for hi, lo, c in [SIGNAL, FILL, (103.2, 102.1, 103), (104.3, 103, 104)]]
    out = run(bars, d=-1)
    assert (out["r1"], out["r2"], out["entry"]) == (1, 2, 98)


def test_strong_volume_is_twice_the_twenty_before_the_middle_candle():
    vol = np.ones(30)
    vol[24] = 2.0
    assert trade.strong_volume(vol, 25) and not trade.strong_volume(vol, 27)


def test_interval_resamples_whole_days():
    rng = np.random.default_rng(1)
    same = pd.DataFrame({"day": np.repeat(range(20), 4), "real": [1, 1, 0, 0] * 20, "x": np.repeat(rng.normal(size=20), 4)})
    out = trade.interval(same, "x", rng)
    assert out["diff"] == pytest.approx(0) and out["lo"] == pytest.approx(0) and out["hi"] == pytest.approx(0)
    better = same.assign(x=same.x + same.real)
    out = trade.interval(better, "x", rng)
    assert out["diff"] == pytest.approx(1) and out["lo"] == pytest.approx(1) and out["n"] == 40


def test_longer_timeframes_keep_the_volume(tmp_path):
    ts = pd.date_range("2026-01-01", periods=8, freq="h", tz="UTC").strftime("%Y-%m-%dT%H:%M:%SZ")
    pd.DataFrame({"ts": ts, "Open": 1.0, "High": range(8), "Low": 0.0, "Close": 1.0, "Volume": 2.0}).to_csv(tmp_path / "AAA-USDT_1h.csv.gz", index=False)
    d = trade.study.load(tmp_path, "AAA", "4h")
    assert list(d.Volume) == [8.0, 8.0] and list(d.High) == [3, 7]
