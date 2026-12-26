"""The whole loop: agents' facts on the bus -> one assessment file, every built agent answering."""
import json
import sqlite3
from datetime import timedelta

import pytest

from bootstrap import orchestrate
from bootstrap.adapters import readers
from bootstrap.relays import t03_trend
from bootstrap.wire import build_bus, build_store
from orchestrator.event_bus import MessageBus
from orchestrator.event_bus.message import Message


def ask(handler, intent):
    return handler(Message(to="x", type="task.query", payload={"intent": intent}))


def trend_state(tmp_path, day, long):
    path = tmp_path / "state.json"
    wallets = {r: {"cash": 1000.0, "qty": 0.0, "day": day, "want": long, "price": 48000.0} for r in ("SMA50", "MOM28")}
    path.write_text(json.dumps(wallets), encoding="utf-8")
    return path


@pytest.fixture
def store(tmp_path):
    return build_store(tmp_path / "bus.db")


def fake_bus():
    bus = MessageBus()
    for agent in orchestrate.ROLL_CALL:
        bus.register(agent, lambda m, a=agent: {"agent": a, "ok": True})
    return bus


def yesterday(store):
    return (store.now() - timedelta(days=1)).date().isoformat()


def run(store, tmp_path, bus=None):
    return orchestrate.run_once(store, bus or fake_bus(), out_path=tmp_path / "assessment.json",
                                flags_path=tmp_path / "flags.json")


def fused_events(store):
    con = sqlite3.connect(store.db_path)
    rows = [json.loads(r[0])["data"] for r in
            con.execute("SELECT envelope FROM events WHERE type='system.fusion.assessment' ORDER BY seq")]
    con.close()
    return rows


def test_the_cycle_writes_one_assessment_per_asset_and_calls_every_agent(store, tmp_path):
    uptrend(store, tmp_path)
    doc = run(store, tmp_path)
    saved = json.loads((tmp_path / "assessment.json").read_text(encoding="utf-8"))
    assert saved == doc and set(doc["assets"]) == set(orchestrate.ASSETS) >= {"BTC", "ETH", "SOL"}
    assert (doc["assets"]["BTC"]["regime"], doc["assets"]["BTC"]["new_entries"]) == ("up", "allow")
    assert doc["assets"]["ETH"]["new_entries"] == "hold"                        # no trend rule for ETH
    assert set(doc["roll_call"]) == set(orchestrate.ROLL_CALL) and all(a["ok"] for a in doc["roll_call"].values())


def test_a_decision_is_published_once_and_again_only_when_it_changes(store, tmp_path):
    uptrend(store, tmp_path)
    run(store, tmp_path)
    run(store, tmp_path)
    first = [(d["asset"], d["new_entries"]) for d in fused_events(store)]
    assert first == [("BTC", "allow")] + [(a, "hold") for a in orchestrate.ASSETS if a != "BTC"]
    t03_trend.relay_once(store, state_path=trend_state(tmp_path, store.now().date().isoformat(), False))
    run(store, tmp_path)
    assert [(d["asset"], d["new_entries"]) for d in fused_events(store)][len(first):] == [("BTC", "hold")]


def test_a_pause_flag_reaches_the_assessment(store, tmp_path):
    t03_trend.relay_once(store, state_path=trend_state(tmp_path, yesterday(store), True))
    flag = {"reason": "delisted", "event_id": "evt_1", "expires_at": None}
    (tmp_path / "flags.json").write_text(json.dumps({"version": 1, "flags": {"market:binance:BTC/USDT": flag}}),
                                         encoding="utf-8")
    assert run(store, tmp_path)["assets"]["BTC"]["new_entries"] == "hold"


def test_the_real_bus_has_every_agent_that_is_asked():
    # T02 joined 2026-12-16 as a labelled simulation (see test_t02_reader): asked, but never a decision input. A006 (2026-12-26) likewise: a calendar, not a fact about a coin
    assert set(orchestrate.ROLL_CALL) <= set(build_bus().agents())
    assert set(orchestrate.ROLL_CALL) == {"A001", "A002", "A003", "A005", "A006", "A015", "T01", "T02", "T03"}


def test_a005_answers_from_its_live_snapshot(tmp_path, monkeypatch):
    live = tmp_path / "live.json"
    live.write_text(json.dumps({"schema": 1, "as_of": "2026-12-10T10:00:00+00:00",
                                "symbols": {"BTC/USDT": {"price": 49620.16}, "ETH/USDT": {"price": 2000.0}}}),
                    encoding="utf-8")
    monkeypatch.setattr(readers, "A005_SNAPSHOT", live)
    out = ask(readers.a005_handler, "snapshot")
    assert out["prices"] == {"BTC/USDT": 49620.16, "ETH/USDT": 2000.0} and out["as_of"].startswith("2026-12-10")


def test_t01_answers_with_its_paper_position_and_result(tmp_path, monkeypatch):
    db = tmp_path / "trades.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE trades (id INTEGER, mode, symbol, status, pnl, exit_reason, opened_at, closed_at)")
    con.execute("INSERT INTO trades VALUES (1,'paper','BTC/USDT','closed',-2.5,'stop_loss','a','b')")
    con.execute("INSERT INTO trades VALUES (2,'paper','BTC/USDT','open',NULL,NULL,'c',NULL)")
    con.execute("INSERT INTO trades VALUES (3,'paper','BTC/USDT','closed',0,'reset','d','e')")
    con.commit()
    con.close()
    monkeypatch.setattr(readers, "T01_DB", db)
    out = ask(readers.t01_handler, "status")
    assert (out["open_positions"], out["closed_trades"], out["paper_pnl"]) == (["BTC/USDT"], 1, -2.5)


def test_t03_answers_with_todays_trend_verdicts(tmp_path, monkeypatch):
    monkeypatch.setattr(readers, "T03_STATE", trend_state(tmp_path, "2026-12-09", False))
    assert ask(readers.t03_handler, "trend")["rules"]["SMA50"] == {"long": False, "day": "2026-12-09"}


@pytest.mark.parametrize("handler,attr,intent", [(readers.a005_handler, "A005_SNAPSHOT", "snapshot"),
                                                 (readers.t01_handler, "T01_DB", "status"),
                                                 (readers.t03_handler, "T03_STATE", "trend")])
def test_missing_data_is_an_honest_error_not_an_invented_answer(tmp_path, monkeypatch, handler, attr, intent):
    monkeypatch.setattr(readers, attr, tmp_path / "nope")
    assert "error" in ask(handler, intent)
    assert "error" in ask(handler, "make_me_rich")


def uptrend(store, tmp_path):
    t03_trend.relay_once(store, state_path=trend_state(tmp_path, yesterday(store), True))
    for source in ("A015:binance", "A002:news"):
        store.record_health(source, ok=True, detail="test")


def test_a_broken_flags_file_is_not_read_as_no_vetoes(store, tmp_path):
    uptrend(store, tmp_path)
    assert run(store, tmp_path)["assets"]["BTC"]["new_entries"] == "allow"
    (tmp_path / "flags.json").write_text('{"version": 1, "flags": {"market:binance:BTC/USDT": {},}}', encoding="utf-8")
    assert "pause flags" in run(store, tmp_path)["assets"]["BTC"]["reasons"][0]


def test_when_the_bus_consumer_failed_the_vetoes_cannot_be_trusted(store, tmp_path):
    uptrend(store, tmp_path)
    doc = orchestrate.run_once(store, fake_bus(), out_path=tmp_path / "a.json", flags_path=tmp_path / "flags.json",
                               vetoes_unverified=True)
    assert doc["assets"]["BTC"]["new_entries"] == "hold"


def test_one_asset_failing_to_fuse_holds_it_and_the_cycle_still_finishes(store, tmp_path, monkeypatch):
    uptrend(store, tmp_path)
    real = orchestrate.fuse

    def boom(asset, *a):
        if asset == "ETH":
            raise RuntimeError("bad data")
        return real(asset, *a)

    monkeypatch.setattr(orchestrate, "fuse", boom)
    doc = run(store, tmp_path)
    assert doc["assets"]["ETH"]["new_entries"] == "hold" and "bad data" in doc["assets"]["ETH"]["reasons"][0]
    assert doc["assets"]["BTC"]["new_entries"] == "allow"


def test_old_message_traces_are_pruned_with_old_events(store, tmp_path):
    old = (store.now() - timedelta(days=200)).isoformat()
    store.record_trace({"at": old, "kind": "send", "id": "m1", "trace_id": "t1", "from": "orchestrator", "to": "A002", "type": "task.query"})
    store.record_trace({"at": store.now().isoformat(), "kind": "send", "id": "m2", "trace_id": "t2", "from": "orchestrator", "to": "A002", "type": "task.query"})
    store.prune(store.now() - timedelta(days=90), tmp_path / "archive.jsonl")
    assert store.trace_for("t1") == [] and len(store.trace_for("t2")) == 1


def test_the_roll_call_asks_a003_something_cheap(monkeypatch):
    """Live and in tests A003's `latest_findings` ran every detector and blew the 60 s bus limit."""
    from bootstrap.adapters import a003
    from orchestrator.event_bus.message import Message

    monkeypatch.setattr(a003, "_read_latest_findings", lambda payload: pytest.fail("ran the detectors"))
    out = a003.build_handler()(Message(to="A003", type="task.query",
                                       payload={"intent": orchestrate.ROLL_CALL["A003"]}))
    assert out["agent"] == "A003" and "error" not in out and isinstance(out["protocols"], int)


def test_every_asset_is_held_when_the_flags_file_is_broken(store, tmp_path):
    uptrend(store, tmp_path)
    (tmp_path / "flags.json").write_text('{"version": 1, "flags": {"market:binance:BTC/USDT": {},}}', encoding="utf-8")
    doc = run(store, tmp_path)
    assert set(a["new_entries"] for a in doc["assets"].values()) == {"hold"} and len(doc["assets"]) >= 2
