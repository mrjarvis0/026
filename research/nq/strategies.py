"""Sample strategy, only here to exercise the engine. Causal: ewm(adjust=False) at bar t sees bars <= t."""
from __future__ import annotations

import numpy as np

from .engine import Strategy


def ema_cross(fast: int = 20, slow: int = 100) -> Strategy:
    def strat(bars):
        f = bars["close"].ewm(span=fast, adjust=False).mean().to_numpy()
        s = bars["close"].ewm(span=slow, adjust=False).mean().to_numpy()
        target = np.where(f > s, 1, -1)
        target[:slow] = 0   # warm-up
        return target
    return strat
