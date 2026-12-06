"""One bot's paper wallet: free cash plus at most one long position."""
from . import fees


class Wallet:
    def __init__(self, start: float = 1000.0, fee: float = 0.001):
        self.cash = start
        self.fee = fee
        self.position = None  # {"qty", "entry"}

    def buy(self, price: float) -> bool:
        if self.position or not price > 0:  # `not >` also rejects NaN
            return False
        qty = self.cash / (price * (1 + self.fee))
        self.cash -= fees.entry_cost(qty, price, self.fee)
        self.position = {"qty": qty, "entry": price}
        return True

    def sell(self, price: float) -> float | None:
        if not self.position or not price > 0:
            return None
        qty, entry = self.position["qty"], self.position["entry"]
        pnl, _ = fees.round_trip_pnl(entry, price, qty, self.fee)
        self.cash += fees.exit_proceeds(qty, price, self.fee)
        self.position = None
        return pnl

    def equity(self, mark: float) -> float:
        """Cash plus what selling the position now would pay (exit fee included)."""
        if not self.position:
            return self.cash
        price = mark if mark > 0 else self.position["entry"]
        return self.cash + fees.exit_proceeds(self.position["qty"], price, self.fee)

    def snapshot(self) -> tuple:
        """(cash, qty, entry, fee, planted attributes) - any difference means tampering."""
        p = self.position or {"qty": 0.0, "entry": 0.0}
        extra = tuple(sorted(set(vars(self)) - {"cash", "fee", "position"}))
        return (self.cash, p["qty"], p["entry"], self.fee, extra)
