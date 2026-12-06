"""A015 event beside A002 titles: split provenance, and silence is only claimed when A002 was looking."""
import json
import sqlite3
from datetime import datetime, timezone

from bootstrap import crosscheck

NOW = datetime(2026, 12, 4, 12, tzinfo=timezone.utc)


def setup(tmp_path, items):
    log = tmp_path / "log"
    log.mkdir()
    (log / "a.json").write_text(json.dumps([
        {"event_type": "DELISTING_ANNOUNCED", "exchange": "binance", "symbol": "EPIC", "base": "EPIC",
         "announced_at": "2026-12-04T08:00:00+00:00"},
        {"event_type": "WALLET_STATUS_CHANGED", "exchange": "gate", "symbol": "SEI",
         "observed_at": "2026-12-04T08:00:00+00:00"}]))
    db = tmp_path / "a002.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE items (title TEXT, url TEXT, source TEXT, fetched_at TEXT)")
    con.executemany("INSERT INTO items VALUES (?,?,?,?)", items)
    con.commit()
    con.close()
    return log, db


def test_only_whole_word_mentions_before_the_event(tmp_path):
    log, db = setup(tmp_path, [
        ("EPIC chain faces trouble", "u1", "s", "2026-12-03T00:00:00+00:00"),
        ("An epic rally", "u2", "s", "2026-12-03T00:00:00+00:00"),
        ("EPICENTER news", "u3", "s", "2026-12-03T00:00:00+00:00"),
        ("EPIC after the fact", "u4", "s", "2026-12-04T09:00:00+00:00")])
    [finding] = crosscheck.correlate(log_dir=log, db=db, now=NOW)
    assert [m["url"] for m in finding["mentions"]] == ["u1"] and finding["observed"] is True


def test_an_empty_window_or_missing_database_is_not_observed(tmp_path):
    log, db = setup(tmp_path, [])
    assert crosscheck.correlate(log_dir=log, db=db, now=NOW)[0]["observed"] is False
    assert crosscheck.correlate(log_dir=log, db=tmp_path / "none.db", now=NOW)[0]["observed"] is False


def a001(tmp_path, block_hours, transfers=()):
    db = tmp_path / "a001.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE blocks (key TEXT, chain TEXT, timestamp TEXT, canonical INT)")
    con.execute("CREATE TABLE token_transfers (block_key TEXT, chain TEXT, token TEXT, from_address TEXT, to_address TEXT)")
    con.execute("CREATE TABLE labels (address TEXT, category TEXT)")
    from datetime import timedelta
    for hour in block_hours:                       # one hour of 12 s blocks
        for n in range(300):
            at = NOW - timedelta(hours=hour) + timedelta(seconds=12 * n)
            con.execute("INSERT INTO blocks VALUES (?,?,?,1)", (f"b{hour}-{n}", "ethereum", at.isoformat()))
    con.executemany("INSERT INTO token_transfers VALUES (?, 'ethereum', ?, ?, ?)", transfers)
    con.execute("INSERT INTO labels VALUES ('0xex', 'exchange')")
    con.commit()
    con.close()
    return db


def event_at(base="FOO"):
    return {"base": base, "at": NOW, "event_type": "DELISTING_ANNOUNCED", "exchange": "binance"}


def test_sparse_a001_coverage_is_never_a_claim(tmp_path):
    db = a001(tmp_path, [1], [("b1-0", "0xtok", "0xa", "0xex")])
    result = crosscheck.onchain(event_at(), db=db, contracts={"FOO": "0xTOK"}, hours=24)
    assert result["observed"] is False and result["coverage"] < 0.1 and "to_exchange" not in result


def test_covered_window_counts_exchange_transfers_only(tmp_path):
    db = a001(tmp_path, range(1, 5), [
        ("b1-0", "0xtok", "0xa", "0xex"), ("b2-0", "0xtok", "0xex", "0xb"), ("b3-0", "0xtok", "0xa", "0xb"),
        ("b3-1", "0xother", "0xa", "0xex")])
    result = crosscheck.onchain(event_at(), db=db, contracts={"FOO": "0xTOK"}, hours=4)
    assert (result["observed"], result["to_exchange"], result["from_exchange"]) == (True, 1, 1)
    assert result["coverage"] > 0.9


def test_unknown_contract_or_missing_database_says_why(tmp_path):
    db = a001(tmp_path, [1])
    assert crosscheck.onchain(event_at("BAR"), db=db, contracts={}, hours=4)["why"] == "no Ethereum contract known"
    assert "database" in crosscheck.onchain(event_at(), db=tmp_path / "no.db", contracts={"FOO": "0x1"},
                                            hours=4)["why"]
