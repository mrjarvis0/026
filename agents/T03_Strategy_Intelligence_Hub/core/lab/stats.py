"""Idea Lab statistics: chronological split with embargo, sub-folds, deflated Sharpe.

v1 is ONE anchored walk-forward: train (rank) -> validation (confirm) -> final holdout, with an
embargo gap between segments, plus validation sub-folds for a stability check. A rolling
multi-fold walk-forward is a later upgrade.
"""
from __future__ import annotations

import math
from statistics import NormalDist

import numpy as np
import pandas as pd

MIN_SEGMENT = 50
_N = NormalDist()
_GAMMA = 0.5772156649015329  # Euler-Mascheroni


def split_with_embargo(n_bars: int, embargo: int, train: float = 0.6, validation: float = 0.2) -> dict[str, tuple[int, int]]:
    """Half-open bar ranges ``train / validation / holdout``; ``embargo`` bars are dropped between segments.

    The ``n_bars - 2*embargo`` usable bars are cut ``train : validation : rest`` (the holdout is the
    remainder and always ends at the last bar). Raises ValueError if any segment has < 50 bars.
    """
    if embargo < 0 or not (0 < train < 1) or not (0 < validation < 1) or train + validation >= 1:
        raise ValueError(f"invalid split: embargo={embargo} train={train} validation={validation}")
    usable = n_bars - 2 * embargo
    n_tr, n_va = int(usable * train), int(usable * validation)
    n_ho = usable - n_tr - n_va
    sizes = {"train": n_tr, "validation": n_va, "holdout": n_ho}
    short = {k: v for k, v in sizes.items() if v < MIN_SEGMENT}
    if short:
        raise ValueError(f"series too short: {n_bars} bars with embargo {embargo} leave "
                         + ", ".join(f"{k} {v}" for k, v in short.items()) + f" bars (< {MIN_SEGMENT} required)")
    a = n_tr
    b = a + embargo
    c = b + n_va
    d = c + embargo
    return {"train": (0, a), "validation": (b, c), "holdout": (d, n_bars)}


def subfolds(segment: tuple[int, int], k: int = 3) -> list[tuple[int, int]]:
    """``k`` contiguous, near-equal half-open slices of ``segment`` (the last takes the remainder)."""
    lo, hi = segment
    if k < 1 or hi - lo < k:
        raise ValueError(f"cannot cut {hi - lo} bars into {k} sub-folds")
    step = (hi - lo) // k
    cuts = [lo + i * step for i in range(k)] + [hi]
    return list(zip(cuts[:-1], cuts[1:]))


def moments(net: pd.Series) -> tuple[float, float]:
    """(skew, kurtosis) of per-bar net returns; kurtosis is NON-excess (normal = 3). NaN pair if undefined."""
    x = net.to_numpy(dtype=float)
    if len(x) < 3 or not np.isfinite(x).all():
        return (float("nan"), float("nan"))
    d = x - x.mean()
    m2 = float(np.mean(d ** 2))
    if m2 <= 0.0:
        return (float("nan"), float("nan"))
    return (float(np.mean(d ** 3) / m2 ** 1.5), float(np.mean(d ** 4) / m2 ** 2))


def expected_max_sharpe(n_trials: int, var_sr_trials: float) -> float:
    """Expected maximum Sharpe of ``n_trials`` skill-less trials (Bailey & Lopez de Prado 2014)."""
    if n_trials < 2 or var_sr_trials <= 0:
        return 0.0
    return math.sqrt(var_sr_trials) * ((1 - _GAMMA) * _N.inv_cdf(1 - 1 / n_trials)
                                       + _GAMMA * _N.inv_cdf(1 - 1 / (n_trials * math.e)))


def deflated_sharpe(sr: float, n_trials: int, n_obs: int, skew: float, kurt: float, var_sr_trials: float) -> float:
    """Probability that the true Sharpe exceeds the best-of-``n_trials`` luck benchmark, in [0, 1].

    ``sr`` is the per-bar Sharpe (same units as ``var_sr_trials``), ``n_obs`` the number of bars,
    ``kurt`` NON-excess. Zero trial variance gives a benchmark of 0 (a plain PSR against 0).
    """
    if n_obs < 2:
        raise ValueError(f"n_obs must be >= 2, got {n_obs}")
    denom = 1.0 - skew * sr + (kurt - 1.0) / 4.0 * sr ** 2
    if not denom > 0:
        raise ValueError(f"non-positive Sharpe variance term {denom} (skew={skew}, kurt={kurt}, sr={sr})")
    z = (sr - expected_max_sharpe(n_trials, var_sr_trials)) * math.sqrt(n_obs - 1) / math.sqrt(denom)
    return _N.cdf(z)


def wilson_upper(k: int, n: int, z: float = 1.96) -> float:
    """Upper bound of the Wilson score interval (default 95 %) for ``k`` successes in ``n`` trials; 1.0 if n = 0."""
    if n <= 0:
        return 1.0
    p = k / n
    d = 1.0 + z * z / n
    return min(1.0, (p + z * z / (2 * n) + z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / d)
