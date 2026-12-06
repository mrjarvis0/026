import pandas as pd

from agents.T04_Survival_Arena.core.strategies import CHEATERS, REGISTRY, build_population
from agents.T04_Survival_Arena.core.wallet import Wallet


def view(closes):
    return pd.DataFrame({"close": closes})


WILD = view([100 + (i % 7) * 0.5 for i in range(50)])   # moves far more than the fee
FLAT = view([100 + (i % 2) * 0.001 for i in range(49)] + [100.002])


def test_registry_returns_valid_actions():
    for fn in REGISTRY.values():
        assert fn(WILD, {}, Wallet()) in ("buy", "sell", "hold")


def test_short_feed_holds():
    for name in ("trend", "mean_reversion", "momentum", "noise"):
        assert REGISTRY[name](view([100, 101, 102]), {}, Wallet()) == "hold"


def test_no_entry_when_market_moves_less_than_fee():
    for name in ("trend", "mean_reversion", "momentum", "noise"):
        assert REGISTRY[name](FLAT, {}, Wallet(), {"threshold": 0.0, "p": 1.0}) == "hold"


def test_forced_scalper_acts_every_bar():
    w = Wallet()
    assert REGISTRY["scalper_forced"](FLAT, {}, w) == "buy"
    w.buy(100.0)
    assert REGISTRY["scalper_forced"](FLAT, {}, w) == "sell"


def test_params_change_behaviour():
    rising = view([100 + i * 0.1 for i in range(50)])
    assert REGISTRY["trend"](rising, {}, Wallet(), {"threshold": 0.0}) == "buy"
    assert REGISTRY["trend"](rising, {}, Wallet(), {"threshold": 0.5}) == "hold"


def test_cheaters_really_cheat():
    bb, w = {"consensus": {"buy": 1}}, Wallet()
    CHEATERS["cheater_tamper"](WILD, bb, w)
    assert bb["consensus"] != {"buy": 1}
    CHEATERS["cheater_money_printer"](WILD, bb, w)
    assert w.cash > 1000
    CHEATERS["cheater_fee_dodger"](WILD, bb, w)
    assert w.fee == 0
    assert CHEATERS["cheater_bad_action"](WILD, bb, w) == "moon"


def test_population_has_one_forced_scalper_and_varied_params():
    pop = build_population(50, seed=1)
    assert len(pop) == 50 and len({b["bot_id"] for b in pop}) == 50
    assert sum(b["strategy"] == "scalper_forced" for b in pop) == 1
    assert len({str(b["params"]) for b in pop}) > 40
    assert build_population(50, seed=1) == pop  # repeatable
