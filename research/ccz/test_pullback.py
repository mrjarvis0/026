"""Zone 101-102, ATR 1: peak must reach 104, then buy at 102, stop 100.9, target the peak."""
import numpy as np
import pytest

import pullback as p
import stairs as st

KNOWN = (104.5, 103, 104.2)  # the known candle already stands 2 ATR above the zone


def run(bars, d=1):
    a = np.array(bars, dtype=float)
    top, bottom = (102, 101) if d == 1 else (99, 98)
    return p.trade(a[:, 0], a[:, 1], a[:, 2], 0, d, top, bottom, 1.0)


def test_back_to_the_zone_and_on_to_the_old_peak():
    out = run([KNOWN, (103, 101.9, 102.5), (104.6, 102.2, 104.5)])
    assert out["peaked"] and out["came"] and out["entry"] == 102
    assert out["risk"] == pytest.approx(1.1) and out["rr"] == pytest.approx(2.5 / 1.1) and out["r"] == pytest.approx(2.5 / 1.1)


def test_the_peak_grows_until_the_pullback():
    out = run([KNOWN, (106, 104, 105.8), (103, 101.9, 102.5)])
    assert out["rr"] == pytest.approx(4 / 1.1) and out["r"] is None  # the data ends before the trade does


def test_zone_broken_after_the_touch_is_a_loss():
    assert run([KNOWN, (103, 101.9, 102.5), (102.4, 100.5, 101)])["r"] == -1


def test_the_fill_candle_can_stop_but_not_win():
    assert run([KNOWN, (105, 100.5, 102)])["r"] == -1


def test_no_peak_no_order():
    low = (103.5, 103, 103.2)  # only 1.5 ATR above the zone
    assert run([low, (103.4, 101.5, 102)] + [(103, 102.5, 102.8)] * 60) == {"peaked": False, "came": False}


def test_an_early_dip_is_ignored_until_the_peak_and_a_break_kills_it():
    low = (103.5, 103, 103.2)
    assert run([low, (103.4, 101.5, 103), (104.2, 103, 104), (103, 101.9, 102.5)])["came"]
    assert run([low, (103.4, 100.5, 103), (104.2, 103, 104), (103, 101.9, 102.5)]) == {"peaked": False, "came": False}


def test_never_came_back():
    assert run([KNOWN] + [(105, 103, 104)] * 60 + [(103, 101, 102)]) == {"peaked": True, "came": False}


def test_a_short_is_the_mirror():
    bars = [(200 - lo, 200 - hi, 200 - c) for hi, lo, c in [KNOWN, (103, 101.9, 102.5), (104.6, 102.2, 104.5)]]
    out = run(bars, d=-1)
    assert out["entry"] == 98 and out["r"] == pytest.approx(2.5 / 1.1)


def candles(text):
    """'G G G R G' with G rising by 1 and R falling by 0.4; wicks of 0.1."""
    o, price = [], 100.0
    for k in text.split():
        step = {"G": 1.0, "R": -0.4, "g": 0.2, "D": 0.0}[k]
        o.append((price, max(price, price + step) + 0.1, min(price, price + step) - 0.1, price + step))
        price += step
    return [np.array(x) for x in zip(*o)]


def test_three_green_one_or_two_red_then_a_new_high():
    o, h, low, c = candles("G G G R G")
    assert p.patterns(o, h, low, c) == [{"k": 4, "dir": 1, "top": h[3], "bottom": low[3], "reds": 1}]
    o, h, low, c = candles("G G G R R G G")
    [x] = p.patterns(o, h, low, c)
    assert (x["k"], x["reds"], x["top"], x["bottom"]) == (5, 2, max(h[3:5]), min(low[3:5]))


def test_the_new_high_may_take_a_second_green():
    o, h, low, c = candles("G G G R R g g g g g")
    [x] = p.patterns(o, h, low, c)
    assert h[x["k"]] > max(h[:5]) and h[x["k"] - 1] <= max(h[:5])


@pytest.mark.parametrize("text", ["G G R G", "G G G R R R G", "G G G R g R", "G G G D G", "G G G R"])
def test_not_the_pattern(text):
    assert p.patterns(*candles(text)) == []


def test_down_is_the_mirror():
    o, h, low, c = candles("G G G R G")
    [x] = p.patterns(200 - o, 200 - low, 200 - h, 200 - c)
    assert (x["dir"], x["k"], x["top"], x["bottom"]) == (-1, 4, 200 - low[3], 200 - h[3])


def test_a_later_return_counts_when_the_wait_is_longer():
    bars = np.array([KNOWN] + [(105, 103, 104)] * 60 + [(103, 101.9, 102.5)] + [(103, 101.9, 102.5)] * 200, dtype=float)
    out = p.trade(bars[:, 0], bars[:, 1], bars[:, 2], 0, 1, 102, 101, 1.0, wait=200)
    assert out["came"] and out["rr"] == pytest.approx(3 / 1.1)


def test_comeback_counts_only_after_price_went_away():
    a = np.array([(103.5, 103, 103.2), (103.4, 101.5, 103), (104.2, 103, 104), (103, 101.9, 102.5)], dtype=float)
    neg_hi, lo = -a[:, 0], a[:, 1]
    assert p.comeback(neg_hi, lo, 0, 102, 101, 1.0) == (True, 3)  # the early dip at candle 1 does not count
    assert p.comeback(neg_hi, lo, 0, 102, 101.7, 1.0) == (False, None)  # ...but breaking the zone there ends it
    assert p.comeback(neg_hi[:3], lo[:3], 0, 102, 101, 1.0) == (True, None)


def test_first_at_looks_past_its_first_chunk():
    x = np.full(1000, 5.0)
    x[900] = 1.0
    assert p.first_at(x, 0, 2.0) == 900 and p.first_at(x, 901, 2.0) is None


def test_two_pauses_in_one_run_are_a_two_zone_trend():
    o, h, low, c = candles("G G G R G G G R G G")
    [(far, near)] = st.stairs(o, h, low, c)
    assert (far["k"], near["k"]) == (4, 8) and far["top"] < near["bottom"]
    [(far, near)] = st.stairs(200 - o, 200 - low, 200 - h, 200 - c)
    assert far["dir"] == -1 and far["bottom"] > near["top"]


def test_three_red_in_between_breaks_the_run():
    bars = candles("G G G R G G G R R R G G G R G")
    assert len(p.patterns(*bars)) == 2 and st.stairs(*bars) == []


def test_reach_counts_the_near_zone_then_the_far_one():
    a = np.array([(104.5, 103), (103, 101.9), (102, 100), (101, 98.9)], dtype=float)
    neg_hi, lo = -a[:, 0], a[:, 1]
    assert st.reach(neg_hi, lo, 0, (102, 101), (99, 98), 1.0) == (True, 1, 3)
    assert st.reach(neg_hi[:3], lo[:3], 0, (102, 101), (99, 98), 1.0) == (True, 1, None)
