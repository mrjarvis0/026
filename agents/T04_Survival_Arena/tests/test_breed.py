import random

from agents.T04_Survival_Arena.core.evolve import breed
from agents.T04_Survival_Arena.core.strategies import build_population


def results(bots, equity, trades=10):
    return [{"bot_id": b["bot_id"], "strategy": b["strategy"], "params": b["params"],
             "equity": equity(i), "trades": trades} for i, b in enumerate(bots)]


def split(born):
    kids = [b for b in born if b["origin"].startswith("child")]
    fresh = [b for b in born if b["origin"] == "fresh"]
    return kids, fresh


def test_nobody_in_profit_gives_half_children_half_fresh():
    old = build_population(50, seed=1)
    born = breed(results(old, lambda i: 900 - i), 50, random.Random(2))
    kids, fresh = split(born)
    assert len(born) == 50 and len({b["bot_id"] for b in born}) == 50
    assert sum(b["strategy"] == "scalper_forced" for b in born) == 1
    assert len(kids) == 24 and len(fresh) == 25  # 49 slots beside the control bot


def test_children_come_from_the_least_losing_active_bots():
    old = build_population(20, seed=1)
    rows = results(old, lambda i: 990 - i)
    best = rows[1]  # rows[0] is the forced scalper
    born = breed(rows, 20, random.Random(2))
    kids, _ = split(born)
    parent_ids = {k["origin"].split()[2] for k in kids}
    assert best["bot_id"] in parent_ids
    assert rows[0]["bot_id"] not in parent_ids              # the control bot never breeds
    assert parent_ids <= {r["bot_id"] for r in rows[1:5]}   # top fifth only
    kid = next(k for k in kids if best["bot_id"] in k["origin"])
    assert kid["strategy"] == best["strategy"] and kid["params"] != best["params"]


def test_a_bot_that_never_trades_cannot_be_a_parent():
    old = build_population(20, seed=1)
    rows = results(old, lambda i: 900 - i)
    rows[3].update(equity=1000.0, trades=0)   # "best" only because it hid
    born = breed(rows, 20, random.Random(2))
    assert all(rows[3]["bot_id"] not in b["origin"] and b["bot_id"] != rows[3]["bot_id"] for b in born)


def test_a_profitable_active_bot_survives_unchanged():
    old = build_population(20, seed=1)
    rows = results(old, lambda i: 900 - i)
    rows[7]["equity"] = 1050.0
    born = breed(rows, 20, random.Random(2))
    [kept] = [b for b in born if b["origin"] == "survived"]
    assert (kept["bot_id"], kept["params"]) == (rows[7]["bot_id"], rows[7]["params"])
    kids, fresh = split(born)
    assert len(born) == 20 and abs(len(kids) - len(fresh)) <= 1


def test_no_active_bot_at_all_gives_all_fresh():
    old = build_population(10, seed=1)
    born = breed(results(old, lambda i: 1000.0, trades=0), 10, random.Random(2))
    kids, fresh = split(born)
    assert not kids and len(fresh) == 9 and len(born) == 10
