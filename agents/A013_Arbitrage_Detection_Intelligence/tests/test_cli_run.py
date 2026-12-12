from agents.A013_Arbitrage_Detection_Intelligence import cli
from agents.A013_Arbitrage_Detection_Intelligence.core import config, cycle
from agents.A013_Arbitrage_Detection_Intelligence.core.lock import acquire_lock
from agents.A013_Arbitrage_Detection_Intelligence.core.store import Store
from agents.A013_Arbitrage_Detection_Intelligence.tests.fakes import gap_market


def test_run_survives_cycle_exception(monkeypatch):
    calls = []

    def flaky(engine, now):
        calls.append(now)
        if len(calls) == 1:
            raise RuntimeError("boom")
        return cycle.CycleStats(0, 0, 0, 0, 0, [])

    monkeypatch.setattr(cycle, "run_cycle", flaky)
    monkeypatch.setattr(cli, "_make_market", gap_market)
    monkeypatch.setattr(cli, "_sleep", lambda s: None)
    assert cli.run(cycles=3) == 0
    assert len(calls) == 3


def test_run_records_coverage_every_cycle(monkeypatch):
    monkeypatch.setattr(cli, "_make_market", gap_market)
    monkeypatch.setattr(cli, "_sleep", lambda s: None)
    assert cli.run(cycles=2) == 0
    assert len(Store(config.DB_PATH).coverage_since(0)) == 2
    assert acquire_lock() is not None                  # the lock was released on exit


def test_second_recorder_is_refused(monkeypatch, capsys):
    held = acquire_lock()
    monkeypatch.setattr(cli, "_make_market", lambda: (_ for _ in ()).throw(AssertionError("must not start")))
    assert cli.run(cycles=1) == 0
    assert "already running" in capsys.readouterr().out
    held.close()


def test_main_accepts_run_cycles(monkeypatch):
    monkeypatch.setattr(cli, "_make_market", gap_market)
    monkeypatch.setattr(cli, "_sleep", lambda s: None)
    assert cli.main(["run", "--cycles", "1"]) == 0
