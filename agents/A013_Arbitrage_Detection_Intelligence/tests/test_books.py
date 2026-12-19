import pytest

from agents.A013_Arbitrage_Detection_Intelligence.core import books

ASKS = [(100, 1), (101, 10)]
BIDS = [(102, 1), (101, 10)]


def test_walk_buy_spends_usdt_across_levels():
    qty, cost = books.walk_buy(ASKS, 150)
    assert qty == pytest.approx(1.4950495, abs=1e-6)
    assert cost == pytest.approx(150.0)


def test_walk_sell_returns_proceeds():
    assert books.walk_sell(BIDS, 1.4950495) == pytest.approx(152.0, abs=1e-6)


def test_pnl_usdt_after_both_fees():
    assert books.pnl_usdt(ASKS, BIDS, 150, 0.001, 0.001) == pytest.approx(1.698, abs=1e-3)


def test_net_pct_after_both_fees():
    assert books.net_pct(ASKS, BIDS, 150, 0.001, 0.001) == pytest.approx(1.1309, abs=1e-4)


def test_screen_net_pct():
    assert books.screen_net_pct(100, 101, 0.001, 0.001) == pytest.approx(0.7982, abs=1e-4)


def test_thin_or_empty_books_return_none():
    assert books.walk_buy([(100, 0.1)], 50) is None
    assert books.walk_sell([(102, 1)], 2) is None
    assert books.walk_buy(ASKS, 0) is None
    assert books.walk_buy([], 50) is None
    assert books.net_pct([(100, 0.1)], BIDS, 50, 0.001, 0.001) is None      # buy side too thin
    assert books.net_pct(ASKS, [(102, 0.1)], 150, 0.001, 0.001) is None     # sell side too thin
    assert books.pnl_usdt([(100, 0.1)], BIDS, 50, 0.001, 0.001) is None
    assert books.pnl_usdt(ASKS, [(102, 0.1)], 150, 0.001, 0.001) is None
