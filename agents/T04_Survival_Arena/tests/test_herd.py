import random

import pandas as pd

from agents.T04_Survival_Arena.core.evolve import _mutate
from agents.T04_Survival_Arena.core.strategies import REGISTRY, build_population
from agents.T04_Survival_Arena.core.wallet import Wallet

RISING = pd.DataFrame({"close": [100 + i * 0.1 for i in range(50)]})


def act(herd, consensus):
    return REGISTRY["trend"](RISING, {"consensus": consensus}, Wallet(), {"threshold": 0.0, "herd": herd})


def test_follower_enters_only_with_the_crowd():
    assert act(1, {"buy": 5, "sell": 1}) == "buy"
    assert act(1, {"buy": 1, "sell": 5}) == "hold"


def test_contrarian_enters_only_against_the_crowd():
    assert act(-1, {"buy": 1, "sell": 5}) == "buy"
    assert act(-1, {"buy": 5, "sell": 1}) == "hold"


def test_loner_ignores_the_crowd():
    assert act(0, {"buy": 0, "sell": 9}) == "buy"


def test_herd_never_blocks_an_exit():
    w = Wallet()
    w.buy(100.0)
    falling = pd.DataFrame({"close": [100 - i * 0.1 for i in range(50)]})
    board = {"consensus": {"buy": 9, "sell": 0}}
    assert REGISTRY["trend"](falling, board, w, {"herd": 1}) == "sell"


def test_population_and_children_carry_all_three_herd_kinds():
    pop = build_population(60, seed=3)
    assert {b["params"]["herd"] for b in pop} == {-1, 0, 1}
    rng = random.Random(1)
    kids = [_mutate(pop[1], rng)["params"]["herd"] for _ in range(200)]
    assert set(kids) == {-1, 0, 1} and kids.count(pop[1]["params"]["herd"]) > 150
