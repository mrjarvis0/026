"""Fees and slippage for NQ/MNQ. fee_per_side default is an ASSUMPTION (broker rate replaces it)."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CostModel:
    fee_per_side: float = 2.10      # USD per contract per fill: commission + exchange + clearing + NFA
    slippage_ticks: float = 1.0     # ticks lost per fill, always against the trader
    tick: float = 0.25
    point_value: float = 20.0       # USD per index point

    def fill_price(self, price: float, side: int) -> float:
        """side +1 buy (fills higher), -1 sell (fills lower)."""
        return price + side * self.slippage_ticks * self.tick

    def fee(self, contracts: int) -> float:
        return abs(contracts) * self.fee_per_side


NQ = CostModel()
MNQ = CostModel(point_value=2.0)
