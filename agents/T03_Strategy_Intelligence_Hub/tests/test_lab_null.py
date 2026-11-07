"""Idea Lab Task 6: null calibration. Synthetic series appear ONLY here, to test the statistics."""
from __future__ import annotations

import sys
from pathlib import Path

T03_ROOT = Path(__file__).resolve().parent.parent
if str(T03_ROOT) not in sys.path:
    sys.path.insert(0, str(T03_ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))  # sibling helpers (planted/noise frames)

import numpy as np
import pandas as pd

from core.lab.ideas import make_idea
from core.lab.null import block_shuffle_frame, calibrate, random_entry_position
from core.lab.select import evaluate_all, load_config
from test_lab_select import noise_frame, planted_frame

CFG = load_config()
IDEAS = [make_idea("sma_cross", fast=f, slow=s) for f, s in [(3, 10), (4, 12), (5, 15), (3, 20), (5, 25), (8, 30)]]


def _runs(v):
    e = np.diff(np.concatenate(([0], np.asarray(v, dtype=np.int8), [0])))
    return np.flatnonzero(e == -1) - np.flatnonzero(e == 1)


def test_random_entries_match_trade_count_and_durations():
    # synthetic position: three trades of lengths 5, 12, 3
    like = pd.Series(False, index=pd.RangeIndex(100))
    like.iloc[10:15] = True
    like.iloc[30:42] = True
    like.iloc[60:63] = True
    for seed in range(50):
        out = random_entry_position(like, np.random.default_rng(seed))
        assert out.dtype == bool and out.index.equals(like.index)
        assert sorted(_runs(out)) == [3, 5, 12]  # adjacent trades would have merged into one run


def test_block_shuffle_preserves_return_distribution_but_destroys_order():
    df = noise_frame(n=500, seed=7)
    sh = block_shuffle_frame(df, 24, np.random.default_rng(1))
    r0, r1 = df["Close"].pct_change().dropna().to_numpy(), sh["Close"].pct_change().dropna().to_numpy()
    np.testing.assert_allclose(np.sort(r1), np.sort(r0), atol=1e-12)
    assert not np.allclose(r1, r0)
    assert (sh["High"] >= sh["Close"]).all() and (sh["Low"] <= sh["Close"]).all()
    assert sh.index.equals(df.index) and sh["Volume"].sum() == df["Volume"].sum()


def test_calibrate_is_deterministic_for_a_seed():
    frames = {"X": noise_frame(seed=3)}
    a = calibrate(IDEAS, frames, CFG, n_null=4, seed=11)
    assert a == calibrate(IDEAS, frames, CFG, n_null=4, seed=11)
    assert a["n_null"] == 4 and set(a["pass_rate_by_stage"]) == {1, 2, 3}


def test_null_pass_rate_is_low_on_noise():
    frames = {"X": noise_frame(seed=5)}
    res = calibrate(IDEAS, frames, CFG, n_null=6, seed=1)
    assert res["pass_rate_by_stage"][3] < 0.10


def test_planted_edge_beats_the_null():
    frames = {"A": planted_frame(seed=1), "B": planted_frame(seed=2)}
    real = evaluate_all(IDEAS[:3], frames, CFG)
    real_rate = sum(r.stage_reached >= 3 for r in real) / len(real)
    null = calibrate(IDEAS[:3], frames, CFG, n_null=3, seed=1)["pass_rate_by_stage"][3]
    assert real_rate >= 2 / 3 and null < real_rate - 0.3
