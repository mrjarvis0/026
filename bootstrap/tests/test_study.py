"""Fleet study scoreboard: honest verdicts, read-only, one diary line a day.

Run:  python -m pytest bootstrap/tests/test_study.py -q
"""
import json
import sqlite3
from datetime import datetime, timezone

from bootstrap import study


def _db(tmp_path, rows, state=None):
    path = tmp_path / "trades.db"
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE trades (id INTEGER PRIMARY KEY, mode, side, pnl, pnl_pct, exit_reason, entry_regime, "
                "entry_factor, status)")
    con.execute("CREATE TABLE state (key TEXT PRIMARY KEY, value TEXT)")
    for mode, side, pct, why in rows:
        con.execute("INSERT INTO trades (mode, side, pnl, pnl_pct, exit_reason, entry_regime, entry_factor, status) "
                    "VALUES (?,?,?,?,?,?,?, 'closed')", (mode, side, pct, pct, why, "trend", "macd"))
    for k, v in (state or {}).items():
        con.execute("INSERT INTO state VALUES (?,?)", (k, v))
    con.commit()
    con.close()
    return path


def test_few_trades_get_no_verdict_however_bad(tmp_path):
    board = study.build(_db(tmp_path, [("paper", "buy", -1.0, "stop_loss")] * 29))
    assert board["books"]["paper"]["verdict"].startswith("too few")


def test_a_clear_loser_is_called_a_loser_and_a_clear_winner_a_winner(tmp_path):
    lose = [("paper", "buy", -0.5 - (i % 3) * 0.1, "stop_loss") for i in range(40)]
    win = [("paper_futures", "sell", 0.5 + (i % 3) * 0.1, "take_profit") for i in range(40)]
    board = study.build(_db(tmp_path, lose + win))
    assert board["books"]["paper"]["verdict"] == "LOSING, with evidence"
    assert board["books"]["paper_futures"]["verdict"].startswith("winning with evidence")
    assert board["books"]["paper_futures"]["buckets"]["side=sell"]["n"] == 40


def test_noise_is_not_an_edge(tmp_path):
    rows = [("paper", "buy", 1.0 if i % 2 else -1.0, "x") for i in range(40)]
    assert study.build(_db(tmp_path, rows))["books"]["paper"]["verdict"] == "no clear edge either way"


def test_reset_and_app_closed_trades_are_not_graded(tmp_path):
    rows = [("paper", "buy", -5.0, "reset")] * 40 + [("paper", "buy", -5.0, "app_closed")] * 40
    assert study.build(_db(tmp_path, rows))["books"]["paper"]["n"] == 0


def test_blocked_buckets_and_the_not_graded_list_are_shown(tmp_path):
    state = {"fut_blocked": json.dumps({"sell|regime=chop": {"until": "2999", "n": 30}})}
    board = study.build(_db(tmp_path, [], state))
    assert "sell|regime=chop" in board["futures_blocked_buckets"] and board["not_graded_yet"]


def test_run_writes_the_scoreboard_and_one_diary_line_per_day(tmp_path):
    db, out = _db(tmp_path, [("paper", "buy", 1.0, "take_profit")]), tmp_path / "study"
    day1 = datetime(2026, 12, 16, 10, tzinfo=timezone.utc)
    study.run(db, out, day1)
    study.run(db, out, day1.replace(hour=15))
    study.run(db, out, day1.replace(day=17))
    lines = (out / "diary.jsonl").read_text().strip().splitlines()
    assert [json.loads(l)["date"] for l in lines] == ["2026-12-16", "2026-12-17"]
    assert json.loads((out / "scoreboard.json").read_text())["books"]["paper"]["n"] == 1


def test_it_never_writes_to_the_trades_database(tmp_path):
    db = _db(tmp_path, [("paper", "buy", 1.0, "take_profit")])
    before = db.read_bytes()
    study.run(db, tmp_path / "study")
    assert db.read_bytes() == before
