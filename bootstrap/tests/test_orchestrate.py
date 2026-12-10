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
    t03_trend.relay_once(store, state_path=trend_state(tmp_path, yesterday(store), True))
    doc = run(store, tmp_path)
    saved = json.loads((tmp_path / "assessment.json").read_text(encoding="utf-8"))
    assert saved == doc and set(doc["assets"]) == {"BTC", "ETH"}
    assert (doc["assets"]["BTC"]["regime"], doc["assets"]["BTC"]["new_entries"]) == ("up", "allow")
    assert doc["assets"]["ETH"]["new_entries"] == "hold"                        # no trend rule for ETH
    assert set(doc["roll_call"]) == set(orchestrate.ROLL_CALL) and all(a["ok"] for a in doc["roll_call"].values())


def test_a_decision_is_published_once_and_again_only_when_it_changes(store, tmp_path):
    t03_trend.relay_once(store, state_path=trend_state(tmp_path, yesterday(store), True))
    run(store, tmp_path)
    run(store, tmp_path)
    assert [(d["asset"], d["new_entries"]) for d in fused_events(store)] == [("BTC", "allow"), ("ETH", "hold")]
    t03_trend.relay_once(store, state_path=trend_state(tmp_path, store.now().date().isoformat(), False))
    run(store, tmp_path)
    assert [(d["asset"], d["new_entries"]) for d in fused_events(store)][2:] == [("BTC", "hold")]


def test_a_pause_flag_reaches_the_assessment(store, tmp_path):
    t03_trend.relay_once(store, state_path=trend_state(tmp_path, yesterday(store), True))
    flag = {"reason": "delisted", "event_id": "evt_1", "expires_at": None}
    (tmp_path / "flags.json").write_text(json.dumps({"version": 1, "flags": {"market:binance:BTC/USDT": flag}}),
                                         encoding="utf-8")
    assert run(store, tmp_path)["assets"]["BTC"]["new_entries"] == "hold"


def test_the_real_bus_has_all_seven_built_agents():
    assert set(orchestrate.ROLL_CALL) <= set(build_bus().agents())
    assert set(orchestrate.ROLL_CALL) == {"A001", "A002", "A003", "A005", "A015", "T01", "T03"}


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
