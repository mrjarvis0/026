"""python -m pytest research/rules -q"""
import importlib.util
from pathlib import Path

import numpy as np

spec = importlib.util.spec_from_file_location("rules_exam", Path(__file__).with_name("exam.py"))
e = importlib.util.module_from_spec(spec)
spec.loader.exec_module(e)


def series(bars):
    x = np.array([(100, 100.5, 99.5, 100)] * 20 + bars, float)
    return e.Series(np.c_[np.arange(len(x)) * e.HOUR, x, np.ones(len(x)), np.ones(len(x)) / 2])


def test_the_standard_trade_wins_loses_and_ends_by_time():
    up = series([(100, 105, 99.8, 104.5)] + [(104.5, 104.6, 104.4, 104.5)] * 60)
    assert e.outcomes(up, 1, 50)[19] == 2. and e.outcomes(up, -1, 50)[19] == -1.
    both = series([(100, 105, 95, 100)] + [(100, 100.1, 99.9, 100)] * 60)
    assert e.outcomes(both, 1, 50)[19] == -1.  # stop and target in one candle: the stop
    flat = e.outcomes(series([(100, 100.1, 99.9, 100)] * 60), 1, 50)
    assert flat[19] == 0. and np.isnan(flat[-1])


def test_blocks_are_the_unit_of_the_error_bar():
    n = np.full(20, 10.)
    m, lo, hi, p = e.ratio(n * .5 + np.tile([-1., 1.], 10), n)
    assert abs(m - .5) < 1e-9 and lo > .4 and p < .001
    assert e.ratio(n[:3], n[:3]) is None


def test_holm_and_the_pass_rule():
    rng = np.random.default_rng(1)

    def rule(mean):
        got = np.zeros((106, e.FIELDS))
        got[:, 0] = 50
        got[:, 1] = got[:, 2] = got[:, 3] = 50 * (mean + rng.normal(size=106) * .05)
        return got
    res, tried = e.table({"1h": {"GOOD": rule(.1), "NONE": rule(0.), "BAD": rule(-.1)}})
    assert tried == 3
    assert e.engine.passed(res["1h"]["GOOD"]) and not e.engine.passed(res["1h"]["NONE"]) and not e.engine.passed(res["1h"]["BAD"])
    weak = {**res["1h"]["GOOD"], "second": {**res["1h"]["GOOD"]["second"], "net_lo": -.01}}
    assert not e.engine.passed(weak)  # a good first year alone is not enough


def test_a_state_counts_only_when_it_changes():
    bars = [(100 + i, 101 + i, 99.5 + i, 100.8 + i) for i in range(200)]
    got = e.score(series(bars), "1h", 0)["I01"]
    assert got[:, 0].sum() == 1
