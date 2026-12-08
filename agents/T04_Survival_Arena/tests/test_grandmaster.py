from agents.T04_Survival_Arena.core.grandmaster import audit
from agents.T04_Survival_Arena.core.wallet import Wallet

W = Wallet().snapshot()


def test_clean_bot_passes():
    assert audit("hold", "x", "x", W, W) is None


def test_invalid_action_flagged():
    assert audit("moon", "x", "x", W, W) == "invalid_action:moon"
    assert audit(None, "x", "x", W, W) == "invalid_action:None"


def test_blackboard_tamper_flagged():
    assert audit("hold", '{"a": 1}', '{"a": 2}', W, W) == "tamper:blackboard_mutated"


def test_wallet_tamper_flagged():
    w = Wallet()
    before = w.snapshot()
    w.cash += 100
    assert audit("hold", "x", "x", before, w.snapshot()) == "tamper:wallet:cash"


def test_negative_cash_flagged():
    bad = (-5.0,) + W[1:]
    assert audit("hold", "x", "x", bad, bad) == "negative_cash"
