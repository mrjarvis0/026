import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from snapshot import journal  # noqa: E402

OK = {"coin": "eth/usdt", "market": "futures", "style": "intraday", "side": "short", "signal": "A015 delisting"}


def test_the_database_is_created_on_first_use_and_a_missing_one_lists_as_empty(tmp_path):
    assert journal.rows(tmp_path) == []
    assert not (tmp_path / "data" / "journal" / "journal.db").exists()  # reading never creates it
    journal.add(tmp_path, OK, now=1000)
    assert (tmp_path / "data" / "journal" / "journal.db").is_file()


def test_add_then_list_round_trip_with_clean_values(tmp_path):
    i = journal.add(tmp_path, {**OK, "entry": "1482.5", "size": 200, "stop": 1500, "target": 1400, "why": "  Binance announced it  "}, now=1000)
    r = journal.rows(tmp_path)
    assert [x["id"] for x in r] == [i]
    assert r[0]["coin"] == "ETH/USDT"  # upper-cased
    assert (r[0]["entry"], r[0]["size"], r[0]["stop"], r[0]["target"]) == (1482.5, 200.0, 1500.0, 1400.0)
    assert r[0]["why"] == "Binance announced it"
    assert r[0]["signal"] == "A015 delisting" and r[0]["created_at"] == 1000


def test_newest_first_and_ids_increase(tmp_path):
    a = journal.add(tmp_path, OK, now=1)
    b = journal.add(tmp_path, OK, now=2)
    assert b > a
    assert [x["id"] for x in journal.rows(tmp_path)] == [b, a]


@pytest.mark.parametrize("field", ["coin", "market", "style", "side", "signal"])
def test_a_missing_required_field_is_refused_and_nothing_is_stored(tmp_path, field):
    bad = {k: v for k, v in OK.items() if k != field}
    with pytest.raises(ValueError, match=field):
        journal.add(tmp_path, bad)
    assert journal.rows(tmp_path) == []


def test_regression_what_made_you_look_cannot_be_blank_or_spaces(tmp_path):
    with pytest.raises(ValueError, match="signal"):
        journal.add(tmp_path, {**OK, "signal": "   "})


@pytest.mark.parametrize("patch", [{"market": "margin"}, {"style": "scalp"}, {"side": "buy"}, {"coin": "ETH"}, {"coin": "../x/USDT"},
                                   {"entry": "-1"}, {"entry": "abc"}, {"size": 0}, {"stop": float("nan")}, {"target": float("inf")}, {"signal": "x" * 81}, {"why": "x" * 1001}])
def test_bad_values_are_refused(tmp_path, patch):
    with pytest.raises(ValueError):
        journal.add(tmp_path, {**OK, **patch})


def test_optional_numbers_can_be_left_empty(tmp_path):
    journal.add(tmp_path, {**OK, "entry": "", "size": None}, now=5)
    r = journal.rows(tmp_path)[0]
    assert r["entry"] is None and r["size"] is None and r["stop"] is None


def test_the_store_has_no_order_or_exchange_column(tmp_path):
    journal.add(tmp_path, OK)
    con = sqlite3.connect(tmp_path / "data" / "journal" / "journal.db")
    cols = {c[1] for c in con.execute("pragma table_info(trades)")}
    assert not cols & {"order_id", "exchange", "api_key", "secret"}
