"""A child corrects its parent's most common mistake (operator: learn from the losses)."""
import random

import pandas as pd

from agents.T04_Survival_Arena.core.arena import Arena
from agents.T04_Survival_Arena.core.evolve import breed, lesson
from agents.T04_Survival_Arena.core.store import Store
from agents.T04_Survival_Arena.core.strategies import REGISTRY, build_population
from agents.T04_Survival_Arena.core.wallet import Wallet

FEES, FELL, WON = "price rose but less than fees", "price fell", "price rose more than fees"
PARAMS = {"n": 20, "threshold": 0.001, "min_move": 0.004, "p": 0.05, "seed": 1, "herd": 0}


def test_losing_to_fees_teaches_to_wait_for_bigger_moves():
    p, note = lesson(PARAMS, {FEES: 6, FELL: 3, WON: 1})
    assert p["min_move"] == 0.006 and p["threshold"] == 0.001 and "fee" in note


def test_buying_into_falls_teaches_to_ask_for_a_stronger_signal():
    p, note = lesson(PARAMS, {FELL: 8, FEES: 1, WON: 1})
    assert p["threshold"] == 0.0013 and p["min_move"] == 0.004 and "fall" in note


def test_no_clear_mistake_means_no_lesson():
    assert lesson(PARAMS, {FELL: 4, FEES: 2, WON: 4}) == (PARAMS, None)
    assert lesson(PARAMS, {}) == (PARAMS, None)


def test_every_bot_has_its_own_minimum_move_and_obeys_it():
    pop = build_population(40, seed=2)
    assert len({b["params"]["min_move"] for b in pop}) > 30
    view = pd.DataFrame({"close": [100 + i * 0.01 for i in range(50)]})   # range about 0.5 %
    assert REGISTRY["trend"](view, {}, Wallet(), {"threshold": 0.0, "min_move": 0.003}) == "buy"
    assert REGISTRY["trend"](view, {}, Wallet(), {"threshold": 0.0, "min_move": 0.02}) == "hold"


def test_children_note_the_lesson_and_it_can_be_switched_off():
    rows = [dict(b, equity=900.0 - i, trades=10, causes={FEES: 9, WON: 1})
            for i, b in enumerate(build_population(10, seed=1))]
    taught = [b for b in breed(rows, 10, random.Random(3)) if b["origin"].startswith("child")]
    blind = [b for b in breed(rows, 10, random.Random(3), lessons=False) if b["origin"].startswith("child")]
    assert all("lesson" in b["origin"] for b in taught) and not any("lesson" in b["origin"] for b in blind)


def test_arena_results_carry_each_bots_mistakes(csv_path, tmp_path):
    res = Arena(csv_path, Store(str(tmp_path / "a.db")), population=8).run(300)
    assert sum(sum(r["causes"].values()) for r in res["results"]) == res["trades"] > 0
