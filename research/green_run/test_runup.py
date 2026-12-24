"""python -m pytest research/green_run -q"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import runup as g  # noqa: E402


def series(rows):
    """rows of (open, high, low, close), after 20 quiet candles so the ATR exists."""
    quiet = [(100, 100.5, 99.5, 100 - 0.01)] * 20
    x = np.array(quiet + rows, float)
    return g.Series(np.c_[np.arange(len(x)) * g.MIN15, x])


def up(a, b):
    return (a, b + 0.1, a - 0.1, b)


def down(a, b):
    return (a, a + 0.1, b - 0.1, b)


# 4 greens, a red pause, 1 jump green that leaves a gap, 4 more greens, then two reds
RUN = [up(100, 101), up(101, 102), up(102, 103), up(103, 104), down(104, 103.6), up(103.6, 105), up(105.2, 108),
       (108, 109.6, 107.5, 109.5), up(109.5, 110), up(110, 111), down(111, 110.6), down(110.6, 110.2)]


def test_signal_at_the_second_red_only_with_enough_greens():
    p = series(RUN)
    t = 20 + len(RUN) - 1
    assert g.setups(p, 8, 2) == [(t, 20)]
    assert g.setups(p, 10, 2) == []  # only 9 greens
    assert g.setups(p, 8, 3) == []   # only 2 reds so far


def test_three_reds_end_the_run():
    p = series(RUN[:5] + [down(103.6, 103), down(103, 102.5)] + RUN)
    assert [start for _, start in g.setups(p, 8, 2)] == [27]  # the first 4 greens were cut off


def test_zones_are_the_red_pause_and_the_gap_left_untouched():
    p = series(RUN)
    (t, start, peak, zones), = list(g.signals(p, 8, 2))
    assert peak == 111.1 and start == 20
    red = [z for z in zones if z[0] == 1]
    assert red == [(1, 104.1, 103.5)]  # high and low of the red pause
    gaps = [z for z in zones if z[0] == 0]
    assert gaps and all(top < p.l[t] for _, top, _ in gaps)  # price had not come back into any of them


def test_a_signal_never_depends_on_later_candles():
    rng = np.random.default_rng(3)
    close = np.exp(np.cumsum(rng.normal(0.001, 0.006, 4000)))
    opened = np.r_[close[0], close[:-1]]
    x = np.c_[np.arange(4000) * g.MIN15, opened, np.maximum(opened, close) * 1.002, np.minimum(opened, close) * 0.998, close]
    whole = list(g.signals(g.Series(x), 6, 2))
    assert len(whole) > 5
    for t, start, peak, zones in whole:
        assert list(g.signals(g.Series(x[:t + 1]), 6, 2))[-1] == (t, start, peak, zones)


def test_trade_stop_first_target_and_unfinished():
    base = [(105, 105.5, 104.5, 105)]
    def run(after):
        x = np.array(base + after, float)
        f, net, _ = g.play(x[:, 1], x[:, 2], x[:, 3], 0, 100.0, 99.0, 1.0, 110.0)
        return f, net[0, 0, :, 0]  # wait 50, stop 0.1 ATR (at 98.9), every target, no minimum
    fee = g.COST * 100.0 / 1.1
    f, r = run([(105, 105, 99.5, 101), (101, 111, 101, 110)])
    assert f == 1 and np.allclose(r, [10 / 1.1 - fee, 1 - fee, 2 - fee, 3 - fee])
    f, r = run([(105, 105, 99.5, 101), (101, 111, 98, 110)])  # stop and target in one candle: stop
    assert np.allclose(r, -1 - fee)
    f, r = run([(105, 105, 98, 101), (101, 111, 101, 110)])   # the fill candle reaches the stop
    assert np.allclose(r, -1 - fee)
    f, r = run([(105, 105, 99.5, 101)])                       # filled, nothing decided yet
    assert f == 1 and np.isnan(r).all()
    f, r = run([(105, 106, 104, 105)])                        # never filled
    assert f is None and np.isnan(r).all()


def test_resample_drops_broken_buckets():
    x = np.c_[np.array([0, 1, 2, 3, 4, 5, 7]) * g.MIN15, np.arange(7), np.arange(7) + 10, np.arange(7) - 10, np.arange(7) + 1]
    y = g.resample(x.astype(float), 4)
    assert y.tolist() == [[0, 0, 13, -10, 4]]  # the second hour has a candle missing


def test_bot_order_goes_from_waiting_to_open_to_win():
    import bot
    book = {"his RED": (g.HIS, 1)}

    def status(after):
        p = series(RUN + after)
        (row,) = bot.orders("X", {"15m": p}, book, 0)
        return row["status"]

    assert status([]) == "waiting"
    assert status([down(110.2, 104)]) == "open"                            # filled at 104.1
    assert status([down(110.2, 104), up(104, 111.5)]) == "win"             # back to the run's high
    assert status([down(110.2, 104), down(104, 103)]) == "loss"
