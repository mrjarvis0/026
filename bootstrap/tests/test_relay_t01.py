"""T01 relay -> bus (Task 11): each test names the rule or defect it guards.

The DB is created by T01's REAL ``backend.data.database`` (imported in this test only), so a schema
drift between T01 and the relay's fixed SQL breaks here.
"""
import json
import sqlite3
import sys
from pathlib import Path

import pytest

from bootstrap import relay
from bootstrap.relays import t01 as relay_t01
from bootstrap.relays.t01 import relay_once, to_envelopes
from bootstrap.wire import build_store

T01_ROOT = Path(__file__).resolve().parents[2] / "agents" / "T01_Smart_Binance_Intelligence"
CONTEXT = {"price_source": "a005-live", "spread_bps": 1.4, "volume_burst_z": 0.3}


@pytest.fixture
def store(tmp_path):
    return build_store(tmp_path / "bus.db")


@pytest.fixture
def t01db(tmp_path, monkeypatch):
    """A real T01 trades.db: (db module, path). `backend` is a name several agents share, so the
    sys.modules entries are set aside and restored: other suites in this process keep their own."""
    saved = {n: m for n, m in sys.modules.items() if n == "backend" or n.startswith("backend.")}
    for n in saved:
        del sys.modules[n]
    monkeypatch.syspath_prepend(str(T01_ROOT))
    try:
        from backend.data import database as db
        path = tmp_path / "trades.db"
        monkeypatch.setattr(db, "DB_PATH", path)
        db.init_db()
        yield db, path
    finally:
        for n in [n for n in sys.modules if n == "backend" or n.startswith("backend.")]:
            del sys.modules[n]
        sys.modules.update(saved)


def open_trade(db, symbol="BTCUSDT", mode="paper", context=CONTEXT, opened_at="2026-11-04T10:00:00+00:00"):
    return db.insert_trade({
        "mode": mode, "symbol": symbol, "side": "buy", "entry_price": 100.0, "quantity": 0.5,
        "stop_loss": 98.0, "take_profit": 105.0, "entry_reason": "net momentum +2.4",
        "entry_factor": "trend", "entry_regime": "trend", "entry_adx": 31.5,
        "entry_context": None if context is None else json.dumps(context), "opened_at": opened_at})


def rows_of(path):
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    try:
        return {r["id"]: dict(r) for r in con.execute("select * from trades")}
    finally:
        con.close()


def types(store):
    return [(e["type"], e["data"]["trade_id"]) for e in store.read(0, 100) if e["source"] == "T01"]


def test_open_trade_gives_one_entry_closed_gives_two(t01db):
    db, path = t01db
    a, b = open_trade(db), open_trade(db, "ETHUSDT")
    db.close_trade(b, 110.0, 5.0, 10.0, "take profit")
    rows = rows_of(path)
    assert [e["type"] for e in to_envelopes(rows[a])] == ["t01.decision.entry"]
    closed = to_envelopes(rows[b])
    assert [e["type"] for e in closed] == ["t01.decision.entry", "t01.decision.exit"]
    assert closed[1]["data"]["exit_price"] == 110.0 and closed[1]["data"]["reason"] == "take profit"
    assert closed[1]["observed_at"] == rows[b]["closed_at"]


def test_envelope_validates(t01db, store):
    db, path = t01db
    tid = open_trade(db)
    db.close_trade(tid, 110.0, 5.0, 10.0, "take profit")
    result = relay_once(store, db_path=path)           # relay validates through the real store
    assert result.published == 2 and not result.rejected
    for ev in store.read(0, 10):
        assert ev["source"] == "T01" and ev["subject"] == "trade:BTCUSDT"
        assert ev["untrusted"] is False and ev["confidence"] is None and ev["detector"] is None
        assert ev["coverage"] == {"complete": True, "as_of": ev["observed_at"], "lag_s": None,
                                  "note": "recorded by T01 at fill time"}
        assert ev["evidence"][0]["source"] == "T01.trades.db" and ev["evidence"][0]["locator"] == f"trade:{tid}"
        assert not {"action", "command", "tool"} & set(ev["data"])


def test_rerun_is_idempotent(t01db, store):
    db, path = t01db
    tid = open_trade(db)
    db.close_trade(tid, 110.0, 5.0, 10.0, "take profit")
    relay_once(store, db_path=path)
    again = relay_once(store, db_path=path)
    assert again.published == 0 and len(store.read(0, 100)) == 2
    open_trade(db, "SOLUSDT", opened_at="2026-11-04T11:00:00+00:00")          # a new fact still flows
    assert relay_once(store, db_path=path).published == 1


def test_event_ids_are_stable_so_a_lost_cursor_only_makes_duplicates(t01db, store):
    db, path = t01db
    open_trade(db)
    relay_once(store, db_path=path)
    store.set_state("t01", "last_opened", "")                     # simulate a lost cursor
    again = relay_once(store, db_path=path)
    assert (again.published, again.duplicates) == (0, 1)


def test_trade_closed_after_entry_published_gives_only_the_exit(t01db, store):
    db, path = t01db
    tid = open_trade(db)
    relay_once(store, db_path=path)
    db.close_trade(tid, 99.0, -0.5, -1.0, "stop loss")
    r = relay_once(store, db_path=path)
    assert r.published == 1 and r.duplicates == 0
    assert types(store) == [("t01.decision.entry", tid), ("t01.decision.exit", tid)]


def test_context_json_included(t01db, store):
    db, path = t01db
    open_trade(db)
    relay_once(store, db_path=path)
    data = store.read(0, 10)[0]["data"]
    assert data["context"] == CONTEXT
    assert data["price"] == 100.0 and data["side"] == "buy" and data["reason"] == "net momentum +2.4"
    assert data["factor"] == "trend" and data["regime"] == "trend" and data["adx"] == 31.5


def test_old_row_without_entry_context_ok(t01db, store):
    db, path = t01db
    open_trade(db, context=None)
    r = relay_once(store, db_path=path)
    assert r.published == 1 and not r.rejected
    assert "context" not in store.read(0, 10)[0]["data"]


def test_unparseable_context_is_omitted_not_invented(t01db, store):
    db, path = t01db
    tid = open_trade(db)
    con = sqlite3.connect(path)
    con.execute("update trades set entry_context='{nope' where id=?", (tid,))
    con.commit()
    con.close()
    assert relay_once(store, db_path=path).published == 1
    assert "context" not in store.read(0, 10)[0]["data"]


def test_real_mode_trades_are_recorded_with_their_mode(t01db, store):
    db, path = t01db
    open_trade(db, mode="real", context=None)
    relay_once(store, db_path=path)
    assert store.read(0, 10)[0]["data"]["mode"] == "real"


def test_db_busy_returns_empty_and_keeps_cursor(t01db, store, monkeypatch):
    db, path = t01db
    open_trade(db)
    relay_once(store, db_path=path)
    cursor = store.get_state("t01", "last_opened")
    assert cursor

    def locked(*a, **k):
        raise sqlite3.OperationalError("database is locked")
    monkeypatch.setattr(relay_t01.sqlite3, "connect", locked)
    r = relay_once(store, db_path=path)
    assert (r.published, r.duplicates, r.rejected) == (0, 0, [])
    assert store.get_state("t01", "last_opened") == cursor


def cursors(store):
    return store.get_state("t01", "last_opened"), store.get_state("t01", "last_closed")


def test_schema_drift_missing_column_is_a_rejection_not_silence(t01db, store):
    """regression: 'no such column' was treated like 'locked' -> trade records vanished silently."""
    db, path = t01db
    open_trade(db)
    con = sqlite3.connect(path)
    con.execute("alter table trades drop column entry_adx")           # T01 renames/drops a selected column
    con.commit()
    con.close()
    r = relay_once(store, db_path=path)
    assert r.published == 0 and len(r.rejected) == 1
    assert r.rejected[0].startswith("t01 trades.db unreadable:") and "entry_adx" in r.rejected[0]
    assert cursors(store) == (None, None)


def test_tableless_db_is_a_rejection(store, tmp_path):
    path = tmp_path / "empty.db"
    sqlite3.connect(path).close()
    r = relay_once(store, db_path=path)
    assert r.published == 0 and len(r.rejected) == 1 and "no such table" in r.rejected[0]


def test_real_lock_is_quiet_and_keeps_cursor(t01db, store, monkeypatch):
    db, path = t01db
    open_trade(db)
    relay_once(store, db_path=path)
    cursor = cursors(store)
    open_trade(db, "ETHUSDT", opened_at="2026-11-04T11:00:00+00:00")
    real_connect = sqlite3.connect
    monkeypatch.setattr(relay_t01.sqlite3, "connect", lambda *a, **k: real_connect(*a, **{**k, "timeout": 0.05}))
    blocker = real_connect(path, isolation_level=None)
    blocker.execute("PRAGMA journal_mode=DELETE")          # rollback journal: an EXCLUSIVE lock blocks readers
    blocker.execute("BEGIN EXCLUSIVE")
    try:
        r = relay_once(store, db_path=path)
    finally:
        blocker.execute("ROLLBACK")
        blocker.close()
    assert (r.published, r.rejected) == (0, [])
    assert cursors(store) == cursor
    assert relay_once(store, db_path=path).published == 1              # retried next run


def test_missing_db_is_empty_not_error(store, tmp_path):
    r = relay_once(store, db_path=tmp_path / "nope.db")
    assert (r.published, r.rejected) == (0, [])
    assert not (tmp_path / "nope.db").exists()          # read-only open must never create it


def test_relay_never_writes_to_the_t01_db(t01db, store):
    db, path = t01db
    tid = open_trade(db)
    relay_once(store, db_path=path)
    assert list(rows_of(path)) == [tid]
    assert rows_of(path)[tid]["status"] == "open"


def test_relay_main_runs_the_t01_relay(t01db, tmp_path, monkeypatch):
    db, path = t01db
    open_trade(db)
    monkeypatch.setattr(relay_t01, "DB_PATH", path)
    bus = tmp_path / "bus2.db"
    assert relay.main(["--once", "--db", str(bus)]) == 0
    assert ("t01.decision.entry", 1) in types(build_store(bus))


def test_recreated_trades_db_with_reused_ids_still_reaches_the_bus(t01db, store, tmp_path):
    """Defect: ids are AUTOINCREMENT per DB file, so a recreated trades.db restarted at id 1 and every new
    trade hashed to an id already on the bus -> counted as a duplicate, never published."""
    db, path1 = t01db
    assert open_trade(db, opened_at="2026-11-04T10:00:00+00:00") == 1
    assert relay_once(store, db_path=path1).published == 1
    path2 = tmp_path / "recreated.db"
    db.DB_PATH = path2                                            # the fixture restores the module on teardown
    db.init_db()
    assert open_trade(db, opened_at="2026-11-06T09:00:00+00:00") == 1       # same id, later trade
    again = relay_once(store, db_path=path2)
    assert (again.published, again.duplicates) == (1, 0)
    assert len([e for e in store.read(0, 100) if e["source"] == "T01"]) == 2


def test_event_id_pairs_entry_and_exit_by_opened_at(t01db):
    db, path = t01db
    tid = open_trade(db)
    db.close_trade(tid, 110.0, 5.0, 10.0, "take profit")
    entry, exit_ = to_envelopes(rows_of(path)[tid])
    assert entry["event_id"] != exit_["event_id"]
    assert entry["event_id"] == relay_t01.make_event_id("t01", "paper", str(tid), "2026-11-04T10:00:00+00:00", "entry")
    assert exit_["event_id"] == relay_t01.make_event_id("t01", "paper", str(tid), "2026-11-04T10:00:00+00:00", "exit")
