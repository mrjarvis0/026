"""Sample strategy, only here to exercise the engine. Causal: ewm(adjust=False) at bar t sees bars <= t."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .engine import Strategy


def ema_cross(fast: int = 20, slow: int = 100) -> Strategy:
    def strat(bars):
        f = bars["close"].ewm(span=fast, adjust=False).mean().to_numpy()
        s = bars["close"].ewm(span=slow, adjust=False).mean().to_numpy()
        target = np.where(f > s, 1, -1)
        target[:slow] = 0   # warm-up
        return target
    return strat


def htf_trend(minutes: int = 60, fast: int = 20, slow: int = 50) -> Strategy:
    """Long when the fast EMA of `minutes`-bar closes is above the slow EMA, else short; 0 during warm-up.
    Causal: a higher-timeframe bar counts only from its last 1-minute bar onward, and the signal is held
    until the next one completes. Roll gaps are removed from the signal's price (not from fills) so an
    unadjusted NQ.c.0 roll cannot fake a cross."""
    def strat(bars):
        c, o = bars["close"].to_numpy(float), bars["open"].to_numpy(float)
        ids = bars["instrument_id"].to_numpy()
        roll = np.zeros(len(c))
        at = np.flatnonzero(ids[1:] != ids[:-1]) + 1
        roll[at] = o[at] - c[at - 1]                      # gap at each contract change, known at that bar
        adj = pd.Series(c - np.cumsum(roll), index=bars.index)
        htf = adj.resample(f"{minutes}min", label="left", closed="left").last().dropna()
        sig = pd.Series(np.where(htf.ewm(span=fast, adjust=False).mean()
                                 > htf.ewm(span=slow, adjust=False).mean(), 1, -1), index=htf.index)
        sig.iloc[:slow] = 0                               # warm-up
        sig.index = sig.index + pd.Timedelta(minutes=minutes - 1)   # usable once the bar's last minute has closed
        return sig.reindex(bars.index, method="ffill").fillna(0).to_numpy(dtype=np.int64)
    return strat
