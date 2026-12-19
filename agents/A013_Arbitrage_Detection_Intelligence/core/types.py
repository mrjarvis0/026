"""Small shared records. Plain NamedTuples so they compare and print without ceremony."""
from __future__ import annotations

from typing import NamedTuple


class Route(NamedTuple):
    """Buy ``coin`` on ``buy``, sell it on ``sell``. The symbol is always ``f"{coin}/USDT"``."""
    coin: str
    buy: str
    sell: str

    @property
    def lane(self) -> tuple[str, str, str]:
        """The coin between two exchanges regardless of direction."""
        return self.coin, min(self.buy, self.sell), max(self.buy, self.sell)


class Quote(NamedTuple):
    bid: float
    ask: float
    quote_volume: float


class Lane(NamedTuple):
    coin: str
    a: str          # a < b alphabetically
    b: str
    episodes: int
    pnl_usdt: float


class EpisodeRow(NamedTuple):
    id: int
    route: Route
    opened_at: float
    signal_pnl_usdt: float
    signal_books: dict
    confirmed_at: float | None
    confirm_pnl_usdt: float | None
    confirm_books: dict | None
    closed_at: float | None
