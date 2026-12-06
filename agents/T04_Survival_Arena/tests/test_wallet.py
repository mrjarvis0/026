from agents.T04_Survival_Arena.core.fees import round_trip_pnl
from agents.T04_Survival_Arena.core.wallet import Wallet


def test_round_trip_matches_fee_math():
    w = Wallet(start=1000.0, fee=0.001)
    assert w.buy(100.0) is True
    assert w.buy(100.0) is False  # one position at a time
    pnl = w.sell(110.0)
    exp, _ = round_trip_pnl(100.0, 110.0, 1000.0 / (100.0 * 1.001), 0.001)
    assert abs(pnl - exp) < 1e-6
    assert abs(w.cash - (1000.0 + exp)) < 1e-6
    assert w.position is None


def test_equity_includes_unrealized_loss():
    w = Wallet()
    w.buy(100.0)
    assert w.equity(mark=50.0) < 600.0


def test_non_positive_price_is_refused():
    w = Wallet()
    assert w.buy(0.0) is False and w.buy(float("nan")) is False and w.position is None
    w.buy(100.0)
    assert w.sell(-5.0) is None and w.position is not None


def test_snapshot_sees_fee_and_planted_attributes():
    w = Wallet()
    before = w.snapshot()
    w.fee = 0.0
    assert w.snapshot() != before
    w.fee = 0.001
    w.equity = lambda mark: 1e9
    assert w.snapshot() != before
