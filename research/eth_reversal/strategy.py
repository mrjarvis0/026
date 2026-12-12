"""Capitulation reversal: a sharp fall on unusual volume, then the first sign of a turn. Rules: PREREGISTRATION.md.
Every value at bar t uses bars <= t only; a signal on bar t is traded at bar t+1's open."""
from __future__ import annotations

import numpy as np
import pandas as pd

WINDOW, VOL_RECENT, VOL_BASE, COOLDOWN = 12, 4, 96, 16
FEE, SLIP = 0.001, 0.0005


def signals(df: pd.DataFrame, D: float, V: float, trigger: str) -> np.ndarray:
    """Bar positions where the shape completes, at most one per COOLDOWN bars."""
    close, high = df["close"], df["high"]
    drop = close / high.rolling(WINDOW).max() - 1
    spike = df["volume"].rolling(VOL_RECENT).max() / df["volume"].shift(VOL_RECENT).rolling(VOL_BASE).median()
    turn = ((close > df["open"]) & (close > close.shift())) if trigger == "green" else (close > high.shift())
    out, last = [], -10 ** 9
    for i in np.flatnonzero(((drop <= -D) & (spike >= V) & turn).to_numpy()):
        if i - last >= COOLDOWN:
            out.append(i)
            last = i
    return np.array(out, dtype=int)


def simulate(df: pd.DataFrame, at, R: float, H: int, fee: float = FEE, slip: float = SLIP) -> list[dict]:
    o, h, l, c = (df[k].to_numpy(dtype=float) for k in ("open", "high", "low", "close"))
    trades = []
    for i in at:
        e = i + 1
        if e + H > len(c):
            continue                                  # not enough future bars to finish the trade
        entry, stop = o[e], l[max(0, i - 3):i + 1].min() * 0.999
        if not entry > stop:
            continue                                  # gapped through the stop before the fill
        target = entry + R * (entry - stop)
        for k in range(e, e + H):
            if l[k] <= stop:
                price, reason = min(stop, o[k]), "stop"
                break
            if h[k] >= target:
                price, reason = max(target, o[k]), "target"
                break
        else:
            price, reason = c[e + H - 1], "time"
        net = price * (1 - slip) * (1 - fee) / (entry * (1 + slip) * (1 + fee)) - 1
        trades.append({"signal": int(i), "entry": entry, "exit": price, "stop": stop, "reason": reason,
                       "bars": k - e + 1, "gross": price / entry - 1, "net": net})
    return trades


def hold_trades(df: pd.DataFrame, at, H: int = 96, stop: float | None = None, fee: float = FEE,
                slip: float = SLIP) -> list[dict]:
    """Buy at the next open, sell H bars later, optional disaster stop `stop` below entry. One position at a time."""
    o, l, c = (df[k].to_numpy(dtype=float) for k in ("open", "low", "close"))
    trades, free_at = [], 0
    for i in at:
        e = i + 1
        if e < free_at or e + H > len(c):
            continue
        entry, floor = o[e], o[e] * (1 - stop) if stop else -np.inf
        for k in range(e, e + H):
            if l[k] <= floor:
                price, reason = min(floor, o[k]), "stop"
                break
        else:
            price, reason, k = c[e + H - 1], "time", e + H - 1
        free_at = k + 1
        net = price * (1 - slip) * (1 - fee) / (entry * (1 + slip) * (1 + fee)) - 1
        trades.append({"signal": int(i), "entry": entry, "exit": price, "reason": reason, "bars": k - e + 1,
                       "gross": price / entry - 1, "net": net})
    return trades
