"""python -m pytest research/liquidity -q"""
import importlib.util
from pathlib import Path

import numpy as np

spec = importlib.util.spec_from_file_location("liquidity_study", Path(__file__).with_name("study.py"))
g = importlib.util.module_from_spec(spec)
spec.loader.exec_module(g)


def arrays(rows, tail=130):
    x = np.array(rows + [(100.0, 100.0, 100.0)] * tail, float)  # (high, low, close)
    return x[:, 0], x[:, 1], x[:, 2]


def test_a_trade_entered_at_the_close_wins_loses_or_ends_by_time():
    up = arrays([(100, 99, 100), (101.5, 99.5, 101), (103, 100, 102)])
    assert g.play(*up, 0, 1, 100, 98.5, (1, 2, None))[:2] == [1.0, 2.0]
    assert np.isnan(g.play(*up, 0, 1, 100, 98.5, (1, 2, None))[2])
    assert g.play(*arrays([(100, 99, 100), (103, 98, 100)]), 0, 1, 100, 98.5, (1,)) == [-1.0]  # stop and target in one candle: the stop
    assert g.play(*arrays([(100, 99, 100)]), 0, 1, 100, 98.5, (1,)) == [0.0]


def test_a_short_is_the_mirror():
    h, l, c = arrays([(100, 99, 100), (101.5, 99.5, 101), (103, 100, 102)])
    assert g.play(200 - l, 200 - h, 200 - c, 0, -1, 100, 101.5, (1, 2)) == [1.0, 2.0]


def test_a_limit_order_must_be_reached_in_time():
    bars = arrays([(101, 100.5, 101)] * 4 + [(101, 99.9, 100.5), (103, 100.1, 102)])
    assert g.play(*bars, 0, 1, 100, 99, (2,), wait=3) is None
    assert g.play(*bars, 0, 1, 100, 99, (2,), wait=4) == [2.0]


def test_one_close_that_sweeps_three_levels_is_one_event_under_the_strongest():
    x = lambda name, at=5, d=1: {"name": name, "state": "swept", "at": at, "dir": d}  # noqa: E731
    got = g.sweeps([x("SSL"), x("PDL"), x("EQL"), x("BSL", d=-1), {"name": "PWL", "state": "broken", "at": 5, "dir": 1}])
    assert [(rank, e["name"]) for rank, e in got] == [(3, "BSL"), (1, "PDL")]


def test_the_target_is_the_nearest_level_still_untouched_then():
    level = lambda name, price, known=0, crossed=None, until=None: {"name": name, "kind": "H", "price": price, "known": known, "crossed": crossed, "until": until}  # noqa: E731
    find = g.next_level([level("PDH", 110), level("EQH", 105, crossed=4), level("BSL", 102), level("PWH", 104, known=9), level("PDH", 103, until=3)])
    assert find(5, 1, 100) == 110  # 105 was passed at 4, 104 is not known yet, 103 ran out, 102 is only a swing
    assert find(5, 1, 111) is None and find(5, -1, 100) is None
    assert g.next_level([level("BSL", 102)])(5, 1, 100) == 102


def test_both_groups_must_pass():
    good, bad = {"lo": .1, "diff_lo": .1}, {"lo": -.1, "diff_lo": .02}
    res = {tf: {"A": {c: good for c in g.MAIN.values()}, "B": {c: bad for c in g.MAIN.values()}} for tf in ("1h", "4h")}
    said = g.verdicts(res, {"sweep strong r2": {"diff": .05}})
    assert said["1h"]["sweep strong r2"] == {"money": False, "level": False}  # .02 is no more than random prices show
    assert said["1h"]["m03 strong rl"] == {"money": False, "level": True}
