"""Every rule of the engine at once: none looks ahead, none depends on the price's size, all mirror up and down."""
import warnings

import numpy as np
import pytest

from agents.A009_Technical_Pattern_Intelligence.rulebook import rules_math, rules_price, series  # noqa: F401  (they fill RULES)

warnings.simplefilter("ignore", RuntimeWarning)
DAY, HOUR = 86_400_000, 3_600_000
MONDAY = 20_000 // 7 * 7 * DAY + 4 * DAY


def market(n=3000, step=HOUR, seed=4, scale=1.0):
    """A random walk with calm and wild spells, volume, taker buying, BTC beside it and funding."""
    rng = np.random.default_rng(seed)
    vol, x = np.empty(n), 0.
    for i, z in enumerate(rng.normal(size=n)):
        x = .97 * x + .2 * z
        vol[i] = .006 * np.exp(x)
    steps = rng.normal(size=(n, 40)) * vol[:, None] / 40 ** .5
    path = 100 * np.exp(np.cumsum(steps.ravel())).reshape(n, 40)
    c = path[:, -1]
    o = np.r_[100., c[:-1]]
    v = rng.lognormal(size=n) * (1 + 3 * (vol > np.quantile(vol, .9)))
    rows = np.c_[MONDAY + np.arange(n) * step, o * scale, np.maximum(path.max(1), o) * scale, np.minimum(path.min(1), o) * scale, c * scale, v, v * rng.uniform(.2, .8, n)]
    btc = 1000 * np.exp(np.cumsum(.6 * np.diff(np.log(np.r_[100., c])) + rng.normal(size=n) * .002))
    return rows, btc, np.where(rng.random(n) < .02, .001, np.where(rng.random(n) < .02, -.001, .0001))


def build(data, n=None):
    rows, btc, fund = data
    return series.Series(rows[:n], btc=btc[:n], funding=fund[:n])


def usable(s): return [r for r in series.RULES.values() if all(s.has(k) for k in r.needs)]


@pytest.mark.parametrize("step", [HOUR, 4 * HOUR, DAY])
def test_no_rule_looks_ahead(step):
    data = market(step=step)
    full = build(data)
    said = {r.id: r.fn(full) for r in usable(full)}
    assert len(said) > 200
    wrong = set()
    for n in (900, 1501, 2222, 2755):
        cut = build(data, n)
        wrong |= {rid for rid, a in said.items() if not np.array_equal(series.RULES[rid].fn(cut), a[:n])}
    assert not wrong


def test_every_rule_speaks_somewhere_and_only_in_its_own_words():
    said = {}
    for step in (HOUR, DAY):
        for seed in range(4):
            s = build(market(6000, step, seed))
            for r in usable(s):
                a = r.fn(s)
                assert a.dtype == np.int8 and len(a) == s.n, r.id
                assert set(np.unique(a)) <= ({0, 1} if r.kind == "note" else {-1, 0, 1}), r.id
                said[r.id] = said.get(r.id, 0) + int((a != 0).sum())
    assert set(said) == set(series.RULES)
    assert {rid for rid, n in said.items() if n == 0} <= {"Z16", "P14", "P16", "P26", "C24", "C27", "H03"}  # gaps and rare shapes a random walk hardly makes (the Bat is tested below)


def test_a_price_a_thousand_times_smaller_changes_nothing():
    a, b = build(market(seed=8)), build(market(seed=8, scale=.001))
    wrong = {r.id for r in usable(a) if (r.fn(a) != r.fn(b)).mean() > .002}
    assert wrong <= {"X01", "X02"}  # their steps are counted from a round number


def test_hand_made_harmonic_and_elliott_moves_are_found():
    def zigzag(points, per=12):
        path = np.concatenate([np.linspace(a, b, per, endpoint=False) for a, b in zip(points, points[1:])] + [np.linspace(points[-1], points[-1] + .3 * (points[-2] - points[-1]), 8)])
        o = np.r_[path[0], path[:-1]]
        return series.Series(np.c_[MONDAY + np.arange(len(path)) * HOUR, o, np.maximum(o, path) + .05, np.minimum(o, path) - .05, path, np.ones(len(path)), np.ones(len(path)) / 2])

    # X 100, A 120, B gives back 0.618 of XA, C 0.6 of AB, D 0.786 of XA
    gartley = zigzag([110, 100, 120, 107.64, 115, 104.28])
    assert (series.RULES["H02"].fn(gartley) == 1).sum() == 1
    assert not series.RULES["H03"].fn(gartley).any() and not series.RULES["H05"].fn(gartley).any()
    bat = zigzag([110, 100, 120, 111, 116.4, 102.28])  # B 0.45, D 0.886 of XA
    assert (series.RULES["H03"].fn(bat) == 1).sum() == 1 and not series.RULES["H02"].fn(bat).any()
    five = zigzag([108, 100, 110, 104, 122, 114, 126])
    assert (series.RULES["E01"].fn(five) == -1).sum() == 1
    overlap = zigzag([108, 100, 110, 104, 122, 109, 126])  # wave 4 enters wave 1: no impulse
    assert not series.RULES["E01"].fn(overlap).any()
