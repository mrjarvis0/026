"""The bot's limits come from T01's own code, and money lost before a wallet reset stays visible."""
import sqlite3

from snapshot import t01rules


def _db(path, rows):
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE trades (mode TEXT, status TEXT, exit_reason TEXT, pnl REAL)")
    con.executemany("INSERT INTO trades VALUES (?,?,?,?)", rows)
    con.commit()
    con.close()


def test_before_reset_counts_closed_trades_and_leaves_out_the_reset_itself(tmp_path):
    _db(tmp_path / "trades-before-reset-2026-01-01.db", [("paper", "closed", None, 99.0)])
    _db(tmp_path / "trades-before-reset-2026-12-22.db", [
        ("paper", "closed", "stop_loss", -2.0), ("paper", "closed", "take_profit", 0.5),
        ("paper", "closed", "reset", 0.0), ("paper", "open", None, None), ("paper_futures", "closed", None, -1.0)])
    assert t01rules._before_reset(tmp_path) == {
        "date": "2026-12-22", "paper": {"closed": 2, "won": 1, "pnl": -1.5}, "paper_futures": {"closed": 1, "won": 0, "pnl": -1.0}}


def test_no_archive_is_none(tmp_path):
    assert t01rules._before_reset(tmp_path) is None
