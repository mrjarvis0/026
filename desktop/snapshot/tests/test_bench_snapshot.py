import json
import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from snapshot import bench  # noqa: E402

NOW = 1_800_000_000.0
T01 = "agents/T01_Smart_Binance_Intelligence/data/trades.db"
T03 = "agents/T03_Strategy_Intelligence_Hub/data/trend_paper"


def mk_trades(root: Path, rows):
    p = root / T01
    p.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(p)
    con.execute("CREATE TABLE trades (id INTEGER PRIMARY KEY, mode TEXT, symbol TEXT, side TEXT, pnl REAL, status TEXT, exit_reason TEXT, closed_at TEXT)")
    con.executemany("INSERT INTO trades (mode,symbol,side,pnl,status,exit_reason,closed_at) VALUES (?,?,?,?,?,?,?)", rows)
    con.commit(); con.close()


@pytest.fixture
def tree(tmp_path):
    fut = [("paper_futures", "EDEN/USDT", "sell", -32.86, "closed", "stop_loss", "2026-12-18T14:49:00+00:00")]
    fut += [("paper_futures", f"C{i}/USDT", "buy", -0.5, "closed", "stop_loss", f"2026-12-17T1{i}:00:00+00:00") for i in range(7)]
    fut += [("paper_futures", "AAVE/USDT", "sell", 4.55, "closed", "take_profit", "2026-12-16T15:01:00+00:00"), ("paper_futures", "ETH/USDT", "buy", 0.0, "open", None, None)]
    spot = [("paper", "BTC/USDT", "buy", -2.0, "closed", "stop_loss", "2026-12-10T10:00:00+00:00"), ("paper", "ETH/USDT", "buy", 1.0, "closed", "signal_sell", "2026-12-11T10:00:00+00:00")]
    mk_trades(tree_root := tmp_path, fut + spot)
    d = tmp_path / T03
    d.mkdir(parents=True)
    (d / "state.json").write_text(json.dumps({
        "BTC:HOLD": {"cash": 0.0, "qty": 0.02, "paid": 1000.0, "price": 45000.0}, "BTC:SMA50": {"cash": 1000.0, "qty": 0.0, "paid": 0.0, "price": 45000.0}, "BTC:MOM28": {"cash": 1000.0, "qty": 0.0, "paid": 0.0, "price": 45000.0},
        "ETH:HOLD": {"cash": 0.0, "qty": 0.7, "paid": 1000.0, "price": 1500.0}, "ETH:SMA50": {"cash": 1050.0, "qty": 0.0, "paid": 0.0, "price": 1500.0}, "ETH:MOM28": {"cash": 0.0, "qty": 0.5, "paid": 700.0, "price": 1500.0}}))
    (d / "diary.jsonl").write_text('{"day": "2026-12-07", "rule": "HOLD", "action": "buy"}\n{"day": "2026-12-11", "asset": "ETH", "rule": "HOLD", "action": "buy"}\n')
    (tmp_path / "data" / "study").mkdir(parents=True)
    (tmp_path / "data" / "study" / "scoreboard.json").write_text(json.dumps({"as_of": "x", "books": {
        "paper": {"verdict": "too few trades to judge (23/30)"}, "paper_futures": {"verdict": "no clear edge either way"}}}))
    return tmp_path


def test_t01_books_count_closed_won_open_and_total(tree):
    s = bench.snapshot(tree, NOW)
    assert s["t01Spot"] == {"closed": 2, "won": 1, "open": 0, "pnl": -1.0, "verdict": "too few trades to judge (23/30)"}
    f = s["t01Futures"]
    assert (f["closed"], f["won"], f["open"]) == (9, 1, 1)
    assert f["pnl"] == pytest.approx(-32.86 - 3.5 + 4.55)
    assert f["verdict"] == "no clear edge either way"


def test_latest_closed_futures_trades_newest_first_with_long_short_words(tree):
    t = bench.snapshot(tree, NOW)["t01Futures"]["latest"]
    assert len(t) == 9
    assert t[0]["coin"] == "EDEN" and t[0]["side"] == "short" and t[0]["exit"] == "stop_loss"  # newest closed
    assert {x["side"] for x in t} <= {"long", "short"}


def test_one_trade_explains_the_loss_is_said_only_when_true(tree):
    w = bench.snapshot(tree, NOW)["t01Futures"]["warnings"]
    assert any("EDEN" in x and "Without it" in x for x in w)
    assert any("Stop-loss ended 8 of these 9" in x for x in w)  # of the 9 latest, 8 ended on a stop
    assert any("no slippage" in x for x in w)


def test_no_one_trade_warning_when_the_loss_is_spread_out(tmp_path):
    mk_trades(tmp_path, [("paper_futures", f"C{i}/USDT", "buy", -1.0, "closed", "stop_loss", f"2026-12-1{i}T10:00:00+00:00") for i in range(5)])
    w = bench.snapshot(tmp_path, NOW)["t01Futures"]["warnings"]
    assert not any("Without it" in x for x in w)


def test_t03_rows_show_hold_value_and_rule_state(tree):
    t = bench.snapshot(tree, NOW)["t03"]
    btc, eth = t["rows"][0], t["rows"][1]
    assert btc["coin"] == "BTC" and btc["hold"] == {"value": 900.0, "pct": -10.0}
    assert btc["sma50"] == "cash, no trade yet" and btc["mom28"] == "cash, no trade yet"
    assert eth["sma50"].startswith("in cash") and eth["mom28"].startswith("holding")


def test_always_hold_btc_and_the_idle_rules_note_come_from_the_diary(tree):
    s = bench.snapshot(tree, NOW)
    assert s["holdBtc"]["since"] == "2026-12-07" and s["holdBtc"]["pct"] == -10.0
    assert "rules" in s["t03"]["note"] and "not traded once" in s["t03"]["note"]


def test_missing_stores_become_errors_per_book_not_a_crash(tmp_path):
    s = bench.snapshot(tmp_path, NOW)
    assert s["t01Spot"] is None and s["t01Futures"] is None and s["t03"] is None and s["holdBtc"] is None
    assert set(s["errors"]) == {"t01", "t03"}
