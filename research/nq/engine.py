"""Backtest engine: signal on bar t close -> fill at bar t+1 open, costs on every fill,
position flattened at every contract roll so a roll price gap can never become P&L."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import numpy as np
import pandas as pd

from .costs import NQ, CostModel

# Strategy: bars (open, high, low, close, instrument_id; UTC DatetimeIndex) -> signed int target
# contracts per bar. target[t] may use bars <= t only (the engine cannot enforce this; test it).
Strategy = Callable[[pd.DataFrame], np.ndarray]

TRADE_COLS = ["entry_ts", "exit_ts", "side", "contracts", "entry_px", "exit_px",
              "gross", "fees", "slippage", "net"]


@dataclass
class Result:
    trades: pd.DataFrame   # one row per flat-to-flat round trip
    equity: pd.Series      # cumulative net USD per bar, marked to market at close
    gross: float           # P&L at raw prices, before costs
    fees: float
    slippage: float
    net: float             # gross - fees - slippage


class _Book:
    """Average-price position accounting; every fill is costed, a flip is a close leg + an open leg."""

    def __init__(self, costs: CostModel):
        self.c, self.pos, self.avg, self.realised = costs, 0, 0.0, 0.0
        self.rows: list[dict] = []
        self.t: dict | None = None

    def fill(self, qty: int, price: float, ts) -> None:
        side, left = (1 if qty > 0 else -1), abs(qty)
        if self.pos != 0 and np.sign(self.pos) != side:
            closing = min(left, abs(self.pos))
            self._leg(side, closing, price, ts, closing=True)
            left -= closing
        if left:
            self._leg(side, left, price, ts, closing=False)

    def _leg(self, side: int, q: int, price: float, ts, closing: bool) -> None:
        c = self.c
        fee, slip = c.fee(q), q * c.slippage_ticks * c.tick * c.point_value
        self.realised -= fee + slip
        if closing:
            gross = np.sign(self.pos) * (price - self.avg) * q * c.point_value
            self.realised += gross
            self.t["gross"] += gross
            self.t["fees"] += fee
            self.t["slippage"] += slip
            self.pos += side * q
            if self.pos == 0:
                t = self.t
                t.update(exit_ts=ts, exit_px=price, entry_px=self.avg,
                         net=t["gross"] - t["fees"] - t["slippage"])
                self.rows.append(t)
                self.t, self.avg = None, 0.0
            return
        if self.pos == 0:
            self.t = dict(entry_ts=ts, side=side, contracts=0, gross=0.0, fees=0.0, slippage=0.0)
            self.avg = price
        else:
            self.avg = (self.avg * abs(self.pos) + price * q) / (abs(self.pos) + q)
        self.pos += side * q
        self.t["fees"] += fee
        self.t["slippage"] += slip
        self.t["contracts"] = max(self.t["contracts"], abs(self.pos))


def run(bars: pd.DataFrame, strategy: Strategy, costs: CostModel = NQ) -> Result:
    n = len(bars)
    if n == 0:
        return Result(pd.DataFrame(columns=TRADE_COLS), pd.Series(dtype=float), 0.0, 0.0, 0.0, 0.0)

    target = np.asarray(strategy(bars), dtype=float)
    if target.shape != (n,):
        raise ValueError(f"strategy returned shape {target.shape}, expected ({n},)")
    if not np.all(np.isfinite(target)) or not np.all(target == np.round(target)):
        raise ValueError("strategy targets must be finite whole numbers of contracts")
    target = target.astype(np.int64).tolist()

    o, c = bars["open"].tolist(), bars["close"].tolist()
    inst, ts = bars["instrument_id"].tolist(), bars.index
    pv, book, equity = costs.point_value, _Book(costs), np.empty(n)

    for i in range(n):
        if i > 0 and target[i - 1] != book.pos:
            book.fill(target[i - 1] - book.pos, o[i], ts[i])
        if book.pos != 0 and (i == n - 1 or inst[i + 1] != inst[i]):   # roll or end of data
            book.fill(-book.pos, c[i], ts[i])
        equity[i] = book.realised + book.pos * (c[i] - book.avg) * pv

    trades = pd.DataFrame(book.rows, columns=TRADE_COLS)
    gross, fees, slip = (float(trades[k].sum()) for k in ("gross", "fees", "slippage"))
    return Result(trades, pd.Series(equity, index=ts, name="equity"), gross, fees, slip, gross - fees - slip)
