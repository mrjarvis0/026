import pytest

from agents.T04_Survival_Arena.cli import main
from agents.T04_Survival_Arena.core.arena import Arena, load_feed
from agents.T04_Survival_Arena.core.generations import evolve
from agents.T04_Survival_Arena.core.store import Store
from agents.T04_Survival_Arena.core.strategies import build_population
from agents.T04_Survival_Arena.core.wallet import Wallet


def test_run_can_start_mid_feed_with_given_bots(csv_path, tmp_path):
    bots = build_population(4, seed=9)
    arena = Arena(csv_path, Store(str(tmp_path / "a.db")))
    res = arena.run(100, bots=bots, start_bar=500)
    assert res["ticks"] == 100
    assert {r["bot_id"] for r in res["results"]} == {b["bot_id"] for b in bots}
    assert res["results"][1]["params"] == bots[1]["params"]
    stamps = [int(r["ts"][1:]) for r in arena.store.diary(limit=1000)]
    feed_stamps = load_feed(csv_path)["date"].iloc[500:600]
    assert stamps and set(stamps) <= {int(s[1:]) for s in feed_stamps}


def test_results_include_the_dead_and_exclude_cheaters(csv_path, tmp_path):
    arena = Arena(csv_path, Store(str(tmp_path / "a.db")), population=1)
    res = arena.run(1400, seed_cheaters=["cheater_tamper"])
    [row] = res["results"]
    assert row["strategy"] == "scalper_forced" and row["equity"] < 500


def test_each_generation_uses_new_data_and_exam_compares_with_fresh(csv_path, tmp_path):
    store = Store(str(tmp_path / "a.db"))
    out = evolve(csv_path, store, population=12, generations=3, bars=300, exam_bars=400, seed=1)
    assert [g["bars"] for g in out["generations"]] == [(0, 300), (300, 600), (600, 900)]
    assert out["exam"]["bars"] == (900, 1300)
    for side in ("evolved", "fresh"):
        s = out["exam"][side]
        assert s["bots"] == 11 and 0 < s["avg_equity"] <= 2000 and s["avg_trades"] >= 0
    w, closes = Wallet(), load_feed(csv_path)["close"]
    w.buy(float(closes.iat[0]))
    assert out["generations"][0]["buy_and_hold"] == pytest.approx(w.equity(float(closes.iat[299])), abs=0.01)
    births = store.diary(kind="birth", limit=1000)
    assert any(r["detail"].startswith("child of bot_") for r in births)
    assert any(r["detail"] == "fresh" for r in births)


def test_too_little_data_is_refused(csv_path, tmp_path):
    with pytest.raises(ValueError, match="needs 5000 bars"):
        evolve(csv_path, Store(str(tmp_path / "a.db")), generations=4, bars=1000, exam_bars=1000)


def test_cli_evolve_reports_honestly(csv_path, tmp_path, capsys):
    args = ["evolve", "--csv", csv_path, "--db", str(tmp_path / "c.db"), "--bots", "12",
            "--generations", "2", "--bars", "20", "--exam-bars", "40"]   # the feed holds 100 15m candles
    assert main(args) == 0
    out = capsys.readouterr().out
    assert "Exam on unseen data" in out and "do nothing" in out and "buy and hold" in out
    assert main(args[:-4] + ["--bars", "5000"]) == 1
