"""Pure order-book math. Levels are (price, amount-in-base-units), best first. Percent values are in percent."""
from __future__ import annotations

Level = tuple[float, float]


def walk_buy(asks: list[Level], usdt: float) -> tuple[float, float] | None:
    """Spend ``usdt`` down the asks. Returns (qty, cost), or None if the book cannot absorb it."""
    if usdt <= 0:
        return None
    qty = cost = 0.0
    for price, amount in asks:
        take = min(amount, (usdt - cost) / price)
        qty += take
        cost += take * price
        if cost >= usdt - 1e-9:
            return qty, cost
    return None


def walk_sell(bids: list[Level], qty: float) -> float | None:
    """Sell ``qty`` into the bids. Returns the proceeds, or None if the book is too thin."""
    if qty <= 0:
        return None
    left, proceeds = qty, 0.0
    for price, amount in bids:
        take = min(amount, left)
        proceeds += take * price
        left -= take
        if left <= qty * 1e-12:
            return proceeds
    return None


def _legs(asks: list[Level], bids: list[Level], usdt: float) -> tuple[float, float] | None:
    bought = walk_buy(asks, usdt)
    if bought is None:
        return None
    proceeds = walk_sell(bids, bought[0])
    return None if proceeds is None else (bought[1], proceeds)


def pnl_usdt(asks: list[Level], bids: list[Level], usdt: float, buy_fee: float, sell_fee: float) -> float | None:
    """Gain in USDT of buying ``usdt`` on ``asks`` and selling the same quantity on ``bids``, after both taker fees."""
    legs = _legs(asks, bids, usdt)
    if legs is None:
        return None
    cost, proceeds = legs
    return proceeds * (1 - sell_fee) - cost * (1 + buy_fee)


def net_pct(asks: list[Level], bids: list[Level], usdt: float, buy_fee: float, sell_fee: float) -> float | None:
    """The same gain as a percent of what the buy leg cost including its fee."""
    legs = _legs(asks, bids, usdt)
    if legs is None:
        return None
    cost, proceeds = legs
    return (proceeds * (1 - sell_fee) / (cost * (1 + buy_fee)) - 1) * 100


def screen_net_pct(ask_buy: float, bid_sell: float, buy_fee: float, sell_fee: float) -> float:
    """Top-of-book screen from tickers: buy at the ask, sell at the bid, both fees."""
    return (bid_sell * (1 - sell_fee) / (ask_buy * (1 + buy_fee)) - 1) * 100
