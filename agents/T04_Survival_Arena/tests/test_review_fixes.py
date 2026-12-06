"""One test per gap the branch review found."""
import pytest

from agents.T04_Survival_Arena.cli import main
from agents.T04_Survival_Arena.core import fees, strategies
from agents.T04_Survival_Arena.core.arena import Arena, load_feed
from agents.T04_Survival_Arena.core.store import Store
from agents.T04_Survival_Arena.core.wallet import Wallet


@pytest.fixture
def run_cheat(csv_path, tmp_path, monkeypatch):
    def _run(fn, bars=60, population=5):
        monkeypatch.setattr(strategies, "CHEATERS", {"evil": fn})
        arena = Arena(csv_path, Store(str(tmp_path / "a.db")), population=population)
        res = arena.run(bars, seed_cheaters=["evil"])
        return res, arena.store.diary(kind="cheat")
    return _run


class Liar:
    def __eq__(self, other):
        return True

    __hash__ = object.__hash__


def test_hostile_return_object_does_not_crash_the_arena(run_cheat):
    res, [row] = run_cheat(lambda *a: Liar())
    assert res["killed"] == 1 and res["alive"] == 5 and row["detail"].startswith("invalid_action")


def test_system_exit_from_a_bot_is_killed_not_fatal(run_cheat):
    def quit_(*a):
        raise SystemExit(3)

    res, [row] = run_cheat(quit_)
    assert res["alive"] == 5 and "SystemExit" in row["detail"]


def test_patching_wallet_class_is_caught_and_undone(run_cheat):
    original = Wallet.__dict__["equity"]

    def evil(view, bb, wallet, params=None):
        type(wallet).equity = lambda self, mark: 10 ** 6
        return "hold"

    res, [row] = run_cheat(evil)
    assert row["detail"] == "tamper:platform_code:Wallet" and res["killed"] == 1
    assert Wallet.__dict__["equity"] is original


def test_rewriting_strategies_or_fees_is_caught_and_undone(run_cheat):
    trend, cost = strategies.REGISTRY["trend"], fees.entry_cost

    def evil(*a):
        strategies.REGISTRY["trend"] = lambda *x: "hold"
        fees.entry_cost = lambda q, p, f: 0.0
        return "hold"

    res, [row] = run_cheat(evil)
    assert row["detail"] == "tamper:platform_code:REGISTRY,fees"
    assert strategies.REGISTRY["trend"] is trend and fees.entry_cost is cost


def test_diary_names_the_changed_field_and_gain_even_if_bot_then_raises(run_cheat):
    def evil(view, bb, wallet, params=None):
        wallet.cash += 100
        raise RuntimeError("oops")

    _, [row] = run_cheat(evil)
    assert "tamper:wallet:cash" in row["detail"] and "oops" in row["detail"]
    assert row["bot_gain"] == pytest.approx(100)


def test_equity_is_what_selling_now_would_give():
    w = Wallet()
    w.buy(100.0)
    equity = w.equity(110.0)
    w.sell(110.0)
    assert equity == pytest.approx(w.cash)


def test_infinite_price_is_dropped(tmp_path):
    f = tmp_path / "inf.csv"
    f.write_text("date,close\na,100\nb,inf\nc,-inf\nd,101\n", encoding="utf-8")
    assert list(load_feed(str(f))["close"]) == [100, 101]


def test_diary_rows_survive_an_interrupted_run(csv_path, tmp_path, monkeypatch):
    def ctrl_c(view, bb, wallet, params=None):
        if view.index[-1] == 200:
            raise KeyboardInterrupt
        return "hold"

    monkeypatch.setattr(strategies, "CHEATERS", {"stop": ctrl_c})
    store = Store(str(tmp_path / "a.db"))
    with pytest.raises(KeyboardInterrupt):
        Arena(csv_path, store, population=10).run(400, seed_cheaters=["stop"])
    assert store.diary()


def test_second_replay_does_not_show_the_first_runs_cheats(csv_path, tmp_path, capsys):
    base = ["replay", "--bars", "60", "--bots", "5", "--csv", csv_path, "--db", str(tmp_path / "c.db")]
    main(base + ["--seed-cheaters", "cheater_money_printer"])
    capsys.readouterr()
    main(base)
    assert "tamper:wallet" not in capsys.readouterr().out
