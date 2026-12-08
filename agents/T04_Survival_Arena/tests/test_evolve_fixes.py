"""One test per gap the evolution review found."""
import random

import pytest

from agents.T04_Survival_Arena.cli import main
from agents.T04_Survival_Arena.core.arena import Arena
from agents.T04_Survival_Arena.core.evolve import breed
from agents.T04_Survival_Arena.core.generations import evolve
from agents.T04_Survival_Arena.core.store import Store
from agents.T04_Survival_Arena.core.strategies import build_population


def store(tmp_path, name="a.db"):
    return Store(str(tmp_path / name))


def test_a_winner_survives_even_with_one_trade_but_does_not_breed():
    rows = [dict(b, equity=900.0 - i, trades=10) for i, b in enumerate(build_population(20, seed=1))]
    rows[5].update(equity=1200.0, trades=1)
    born = breed(rows, 20, random.Random(2))
    assert [b["bot_id"] for b in born if b["origin"] == "survived"] == [rows[5]["bot_id"]]
    assert not any(rows[5]["bot_id"] in b["origin"] for b in born)


@pytest.mark.parametrize("bad", [dict(bars=0), dict(exam_bars=0), dict(start_bar=-100),
                                 dict(generations=0), dict(population=1), dict(fresh_runs=0)])
def test_nonsense_inputs_are_refused(csv_path, tmp_path, bad):
    args = dict(population=5, generations=1, bars=100, exam_bars=100)
    args.update(bad)
    with pytest.raises(ValueError):
        evolve(csv_path, store(tmp_path), **args)


def test_arena_refuses_a_negative_start(csv_path, tmp_path):
    with pytest.raises(ValueError):
        Arena(csv_path, store(tmp_path)).run(10, start_bar=-5)


def test_replay_with_zero_bars_says_so_instead_of_crashing(csv_path, tmp_path, capsys):
    assert main(["replay", "--csv", csv_path, "--db", str(tmp_path / "r.db"), "--bars", "0"]) == 1
    assert "bars" in capsys.readouterr().out


def test_exam_uses_several_fresh_populations_and_reports_the_spread(csv_path, tmp_path):
    out = evolve(csv_path, store(tmp_path), population=8, generations=1, bars=300, exam_bars=300, fresh_runs=3)
    exam = out["exam"]
    scores = exam["fresh_scores"]
    assert len(scores) == 3 and len(set(scores)) > 1
    assert exam["fresh"]["avg_equity"] == pytest.approx(sum(scores) / 3, abs=0.01)
    assert exam["beaten"] == sum(exam["evolved"]["avg_equity"] > s for s in scores)


def test_same_seed_gives_the_same_result(csv_path, tmp_path):
    args = dict(population=8, generations=2, bars=300, exam_bars=300, seed=5, fresh_runs=2)
    assert evolve(csv_path, store(tmp_path, "a.db"), **args) == evolve(csv_path, store(tmp_path, "b.db"), **args)


def test_holding_a_trade_is_not_counted_as_idle(csv_path, tmp_path, monkeypatch):
    from agents.T04_Survival_Arena.core import generations, strategies
    monkeypatch.setitem(strategies.REGISTRY, "trend", lambda v, bb, w, p=None: "hold" if w.position else "buy")
    rows = Arena(csv_path, store(tmp_path), population=6).run(50)["results"]
    summary = generations._summary(rows, 1000.0, 500.0)
    holders = sum(r["strategy"] == "trend" for r in rows)
    assert holders and summary["idle"] <= summary["bots"] - holders


def test_breeding_does_not_replay_the_first_generations_dice(csv_path, tmp_path):
    s = store(tmp_path)
    evolve(csv_path, s, population=8, generations=1, bars=10, exam_bars=10, fresh_runs=1, seed=0)
    first = {b["bot_id"] for b in build_population(8, 0)}
    born = {r["bot_id"] for r in s.diary(kind="birth")}
    assert born and not born & first
