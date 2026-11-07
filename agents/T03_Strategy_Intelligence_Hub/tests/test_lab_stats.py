"""Idea Lab Task 4: splits, embargo, deflated Sharpe."""
from __future__ import annotations

import sys
from pathlib import Path

T03_ROOT = Path(__file__).resolve().parent.parent
if str(T03_ROOT) not in sys.path:
    sys.path.insert(0, str(T03_ROOT))

import numpy as np
import pandas as pd
import pytest

from core.lab.stats import deflated_sharpe, expected_max_sharpe, moments, split_with_embargo, subfolds, wilson_upper


def test_segments_do_not_overlap_and_respect_embargo():
    seg = split_with_embargo(1000, 20)
    assert seg["train"][0] == 0
    assert seg["validation"][0] - seg["train"][1] == 20
    assert seg["holdout"][0] - seg["validation"][1] == 20
    assert seg["holdout"][1] == 1000  # uses every bar to the end
    # 60/20/20 of the 960 usable bars
    assert seg["train"][1] - seg["train"][0] == 576
    assert seg["validation"][1] - seg["validation"][0] == 192


def test_too_short_series_raises_with_reason():
    with pytest.raises(ValueError, match="holdout.*50"):
        split_with_embargo(200, 20)


def test_holdout_is_the_last_segment():
    seg = split_with_embargo(5000, 0)
    assert seg["holdout"][1] == 5000
    assert seg["holdout"][0] >= seg["validation"][1] >= seg["train"][1]
    folds = subfolds(seg["validation"], 3)
    assert folds[0][0] == seg["validation"][0] and folds[-1][1] == seg["validation"][1]
    assert all(a[1] == b[0] for a, b in zip(folds, folds[1:]))


def test_deflated_sharpe_worked_example():
    # Bailey & Lopez de Prado (2014), "The Deflated Sharpe Ratio", eq. for SR0 and the DSR.
    # The paper's own numeric table was not available offline, so the check is anchored on the
    # published closed form: with V=1 and N=100 independent trials the expected maximum Sharpe is
    #   (1-g)*Phi^-1(1-1/N) + g*Phi^-1(1-1/(N*e)) = 0.4228*2.3263 + 0.5772*2.6804 = 2.5305
    # and a Sharpe exactly at that benchmark has DSR 0.5 whatever the moments are.
    sr0 = expected_max_sharpe(100, 1.0)
    assert sr0 == pytest.approx(2.5305, abs=2e-3)
    assert deflated_sharpe(sr0, 100, 1250, -3.0, 10.0, 1.0) == pytest.approx(0.5, abs=1e-9)
    # hand calc, normal returns: sr=0.2, sr0=0 (var 0), T=101 -> z = 0.2*sqrt(100)/sqrt(1+0.5*0.04) = 1.9803; Phi = 0.9762
    assert deflated_sharpe(0.2, 5, 101, 0.0, 3.0, 0.0) == pytest.approx(0.97614, abs=2e-4)


def test_more_trials_lower_the_probability():
    few = deflated_sharpe(0.1, 10, 1000, 0.0, 3.0, 0.0004)
    many = deflated_sharpe(0.1, 5000, 1000, 0.0, 3.0, 0.0004)
    assert many < few


def test_dsr_is_between_0_and_1_and_handles_zero_variance():
    for n in (1, 2, 50, 100000):
        for sr in (-0.5, 0.0, 0.3, 5.0):
            p = deflated_sharpe(sr, n, 500, 0.5, 4.0, 0.0)
            assert 0.0 <= p <= 1.0
    # synthetic returns, only to exercise moments()
    x = pd.Series(np.random.default_rng(0).normal(size=5000))
    s, k = moments(x)
    assert abs(s) < 0.15 and k == pytest.approx(3.0, abs=0.3)
    assert all(np.isnan(v) for v in moments(pd.Series([0.0, 0.0, 0.0])))


def test_wilson_upper_bound_against_a_hand_value():
    # hand calc, k=0 of n=20, z=1.96: (z^2/2n + z*sqrt(z^2/4n^2)) / (1 + z^2/n) = 0.16114
    assert wilson_upper(0, 20) == pytest.approx(0.16114, abs=1e-4)
    assert wilson_upper(0, 0) == 1.0 and wilson_upper(20, 20) == pytest.approx(1.0)
    assert wilson_upper(0, 400) < 0.01
