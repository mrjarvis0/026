"""Cost-aware, long-only backtest engine for fixed boolean positions.

Separate from ``core.backtest.runner``: that one takes a StrategySpec and a flat
commission; this one takes a finished position series and charges fee+slippage per
side on turnover. The position known at bar t is applied on bar t+1 (shift(1)).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class CostModel:
    fee: float = 0.001
    slippage: float = 0.0005

    @property
    def per_side(self) -> float:
        return self.fee + self.slippage


def backtest(position: pd.Series, close: pd.Series, cost: CostModel) -> pd.Series:
    """Per-bar NET strategy returns, indexed like ``close``. Inputs are not mutated."""
    if close.isna().any():
        raise ValueError(f"close contains NaN; first at index {close.index[close.isna().to_numpy().argmax()]}")
    if not position.index.equals(close.index):
        raise ValueError("position index must equal close index")
    applied = position.astype(bool).shift(1).fillna(False).astype(float)
    gross = applied * close.pct_change().fillna(0.0)
    turnover = applied.diff().abs().fillna(applied.abs())
    return gross - cost.per_side * turnover


def trade_returns(position: pd.Series, net: pd.Series) -> list[float]:
    """Net compounded return per long trade.

    A trade is a contiguous run of bars where the applied position (position shifted
    one bar) is 1. Its return is ``prod(1 + net) - 1`` over the run PLUS the exit-cost
    bar (the first bar after the run, where applied is already 0 but the exit cost
    lands); entry cost is already on the first bar of the run. A trade still open at
    the last bar is closed there: no exit-cost bar exists, so no exit cost is charged.
    """
    applied = position.astype(bool).shift(1).fillna(False).to_numpy()
    n = len(applied)
    vals = net.to_numpy(dtype=float)
    out: list[float] = []
    i = 0
    while i < n:
        if not applied[i]:
            i += 1
            continue
        j = i
        while j < n and applied[j]:
            j += 1
        end = min(j + 1, n)  # include the exit-cost bar when it exists
        out.append(float(np.prod(1.0 + vals[i:end]) - 1.0))
        i = j
    return out


def summarize(net: pd.Series, trades: list[float], bars_per_year: int) -> dict:
    """Headline numbers. Undefined metrics are None, never 0.

    ``bars_per_year`` is accepted for later annualisation helpers; ``sharpe_bar`` is
    per-bar (mean/std of net).
    """
    vals = net.to_numpy(dtype=float)
    n = len(vals)
    std = float(np.std(vals, ddof=1)) if n >= 2 else 0.0
    sharpe = float(np.mean(vals)) / std if std > 0 else None
    equity = np.cumprod(1.0 + vals)
    peak = np.maximum.accumulate(np.concatenate(([1.0], equity)))[1:]
    return {
        "bars": n,
        "net_return": float(equity[-1] - 1.0) if n else 0.0,
        "sharpe_bar": sharpe,
        "n_trades": len(trades),
        "hit_rate": sum(t > 0 for t in trades) / len(trades) if trades else None,
        "max_drawdown": float((equity / peak - 1.0).min()) if n else 0.0,
    }
