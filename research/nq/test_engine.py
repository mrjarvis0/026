"""Checks for costs.py, engine.py, strategies.py, run.py.  Run: python -m research.nq.test_engine"""
from __future__ import annotations

from research.nq.costs import MNQ, NQ


def test_buy_fills_higher():
    assert NQ.fill_price(100.0, +1) == 100.25


def test_sell_fills_lower():
    assert NQ.fill_price(100.0, -1) == 99.75


def test_fee_scales_with_contracts():
    assert abs(NQ.fee(3) - 6.30) < 1e-9
    assert abs(NQ.fee(-2) - 4.20) < 1e-9


def test_mnq_point_value():
    assert MNQ.point_value == 2.0


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
    print("OK")
