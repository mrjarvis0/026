import pytest

from agents.T04_Survival_Arena.cli import main


def test_doctor_ok_and_missing_feed(csv_path, capsys):
    assert main(["doctor", "--csv", csv_path]) == 0
    assert main(["doctor", "--csv", "nope.csv"]) == 1
    assert "not found" in capsys.readouterr().out


def test_replay_runs_and_reports(csv_path, tmp_path, capsys):
    db = str(tmp_path / "sub" / "cli.db")
    assert main(["replay", "--bars", "300", "--bots", "20", "--csv", csv_path, "--db", db,
                 "--seed-cheaters", "cheater_money_printer"]) == 0
    out = capsys.readouterr().out
    assert "Leaderboard" in out and "tamper:wallet" in out and "Why trades ended" in out


def test_unknown_cheater_is_rejected(csv_path, capsys):
    try:
        main(["replay", "--csv", csv_path, "--seed-cheaters", "nope"])
    except SystemExit as e:
        assert e.code == 2
    else:
        raise AssertionError("accepted an unknown cheater")


def test_cli_replays_15m_candles_by_default_and_refuses_shorter_ones(csv_path, tmp_path, capsys):
    run = ["replay", "--csv", csv_path, "--db", str(tmp_path / "r.db"), "--bars", "50", "--bots", "5"]
    assert main(run) == 0
    assert "15m candles" in capsys.readouterr().out
    for short in ("1", "5"):
        with pytest.raises(SystemExit):
            main([*run, "--minutes", short])
