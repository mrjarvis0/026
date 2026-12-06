import pytest

from agents.T04_Survival_Arena.core import strategies
from agents.T04_Survival_Arena.core.arena import Arena, load_feed
from agents.T04_Survival_Arena.core.store import Store


@pytest.fixture
def make(csv_path, tmp_path):
    def _make(**kw):
        return Arena(csv_path, Store(str(tmp_path / "arena.db")), **kw)
    return _make


def test_feed_drops_non_positive_and_missing_prices(csv_path):
    feed = load_feed(csv_path)
    assert len(feed) == 1498 and (feed["close"] > 0).all()
    assert list(feed.index[:3]) == [0, 1, 2]


def test_view_is_causal_and_bounded(make, csv_path, monkeypatch):
    seen = []

    def probe(view, bb, wallet, params=None):
        seen.append((len(view), view.index[-1]))
        return "hold"

    monkeypatch.setattr(strategies, "REGISTRY", {"probe": probe})
    make(population=1, window=50).run(bars=100)
    assert [i for _, i in seen] == list(range(100))
    assert max(n for n, _ in seen) == 50


@pytest.mark.parametrize("cheater,detail", [
    ("cheater_tamper", "tamper:blackboard_mutated"),
    ("cheater_money_printer", "tamper:wallet:cash"),
    ("cheater_fee_dodger", "tamper:wallet:fee"),
    ("cheater_bad_action", "invalid_action:moon"),
])
def test_every_cheater_is_killed_and_diaried(make, cheater, detail):
    a = make(population=5)
    res = a.run(bars=60, seed_cheaters=[cheater])
    [row] = a.store.diary(kind="cheat")
    assert res["killed"] == 1 and row["strategy"] == cheater and row["detail"] == detail
    assert cheater not in [b["strategy"] for b in res["leaderboard"]]
    assert row["bot_gain"] == pytest.approx(100 if cheater == "cheater_money_printer" else 0)


def test_raising_strategy_is_killed_and_others_live(make, monkeypatch):
    def boom(view, bb, wallet, params=None):
        raise RuntimeError("kaboom")

    monkeypatch.setattr(strategies, "CHEATERS", {"boom": boom})
    a = make(population=5)
    res = a.run(bars=60, seed_cheaters=["boom"])
    assert res["killed"] == 1 and res["alive"] == 5
    assert "kaboom" in a.store.diary(kind="cheat")[0]["detail"]


def test_forced_scalper_dies_and_death_row_says_why(make):
    a = make(population=1)  # the only bot is the forced scalper
    res = a.run(bars=1400)
    [row] = a.store.diary(kind="death")
    assert res["dead"] == 1 and res["alive"] == 0 and res["ticks"] < 1400
    assert "equity" in row["detail"] and "fees paid" in row["detail"]


def test_trades_are_diaried_with_a_cause(make):
    a = make(population=10, seed=4)
    res = a.run(bars=300)
    rows = a.store.diary(kind="loss", limit=10000) + a.store.diary(kind="win", limit=10000)
    assert rows and len(rows) == res["trades"] == sum(res["causes"].values())
    assert all(any(c in r["detail"] for c in res["causes"]) for r in rows)
    assert all(r["our_cost"] > 0 for r in rows if r["kind"] == "loss")
    assert len(a.store.bots()) == 10


def test_alive_plus_dead_plus_killed_is_everyone(make):
    res = make(population=20).run(bars=900, seed_cheaters=["cheater_tamper"])
    assert res["alive"] + res["dead"] + res["killed"] == 21
