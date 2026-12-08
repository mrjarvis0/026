from agents.T04_Survival_Arena.cli import main
from agents.T04_Survival_Arena.core.arena import Arena, load_feed
from agents.T04_Survival_Arena.core.generations import evolve
from agents.T04_Survival_Arena.core.store import Store


def test_bars_are_built_from_whole_groups_of_minutes(tmp_path):
    f = tmp_path / "f.csv"
    f.write_text("date,close\n" + "".join(f"m{i},{100 + i}\n" for i in range(7)), encoding="utf-8")
    feed = load_feed(str(f), minutes=3)
    assert list(feed["close"]) == [102, 105] and list(feed["date"]) == ["m2", "m5"]  # no half bar


def test_arena_and_evolution_run_on_longer_candles(csv_path, tmp_path):
    arena = Arena(csv_path, Store(str(tmp_path / "a.db")), population=4, minutes=5)
    assert len(arena.feed()) == len(load_feed(csv_path)) // 5
    out = evolve(csv_path, Store(str(tmp_path / "b.db")), population=4, generations=1, bars=100,
                 exam_bars=100, fresh_runs=1, minutes=5)
    assert out["exam"]["bars"] == (100, 200)


def test_cli_accepts_minutes(csv_path, tmp_path, capsys):
    assert main(["replay", "--csv", csv_path, "--db", str(tmp_path / "r.db"), "--minutes", "15",
                 "--bars", "50", "--bots", "5"]) == 0
    assert "15m candles" in capsys.readouterr().out
