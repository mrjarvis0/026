"""The study must see exactly what the live code would have shown at that moment, and nothing later."""
import sys
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[2])]
import study  # noqa: E402

from agents.A005_Market_Data_Intelligence.core import crowding as live  # noqa: E402

H2 = 7_200_000
WORD = {"high": 1, "low": -1, "usual": 0}


def test_the_study_and_the_live_code_give_the_same_state():
    rng = np.random.default_rng(1)
    t = np.arange(900, dtype=np.int64) * H2 + 1_700_000_000_000
    v = np.round(np.cumsum(rng.normal(size=900)) / 5, 1)  # rounded: many equal values
    got = study.states(t, v, live.STATS_DAYS, live.MIN_STATS_DAYS)
    for i in range(0, 900, 7):
        one = live.read_long_short(list(zip(t.tolist(), v.tolist())), int(t[i]))
        assert got[i] == (9 if one is None else WORD[one["state"]]), i
    assert {1, -1, 0, 9} == set(got.tolist())


def test_a_state_does_not_change_when_the_future_does():
    rng = np.random.default_rng(2)
    t = np.arange(600, dtype=np.int64) * H2
    v = rng.normal(size=600)
    w = np.r_[v[:400], rng.normal(50, 9, 200)]
    assert (study.states(t, v, 30, 20)[:400] == study.states(t, w, 30, 20)[:400]).all()


def test_the_outcome_starts_an_hour_after_the_stamp_and_uses_only_the_past_for_its_yardstick():
    clock = np.arange(study.START, study.START + 100 * study.DAY, study.HOUR)
    rng = np.random.default_rng(3)
    price = 100 * np.exp(np.cumsum(rng.normal(0, .01, len(clock))))
    x = np.c_[clock, price, price * 1.001, price * .999, price, price, price]
    coin = study.Coin(x, clock)
    i = 1500
    row = study.outcomes(np.array([clock[i - 1]]), coin, np.zeros(len(clock)), clock)[0]
    assert row[0] == clock[i] and np.isclose(row[3], (price[i + 24] / price[i] - 1) * 100)
    past = [abs(price[k] / price[k - 24] - 1) * 100 for k in range(i - 719, i + 1)]
    assert np.isclose(row[2], abs(row[3]) / np.mean(past))


def test_a_planted_effect_is_found_and_noise_is_not():
    rng = np.random.default_rng(4)
    t = np.sort(rng.integers(study.START, study.START + 729 * study.DAY, 3000)).astype(float)
    noise = rng.normal(0, 3, 3000)
    rows = np.c_[t, noise / 3, np.ones(3000), noise, noise > 0]
    assert not study.judge(rows, rng)["side"]["proven"]
    rows[:, 3] += 0.6
    assert study.judge(rows, rng)["side"]["proven"]
