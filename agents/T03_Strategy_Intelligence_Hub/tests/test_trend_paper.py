"""Local paper tracker for the two pre-registered daily trend rules (research/trend). No orders, no keys."""
import importlib.util
import json
from pathlib import Path

import pytest

_SPEC = importlib.util.spec_from_file_location(
    "trend_paper", Path(__file__).resolve().parent.parent / "scripts" / "trend_paper.py")
tp = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(tp)

UP = [100.0 + i for i in range(60)]
DOWN = [200.0 - i for i in range(60)]


def test_first_day_follows_each_rule_and_pays_costs():
    state, events = tp.step({}, UP, 160.0, "2026-12-09")
    assert {e["rule"] for e in events} == {"SMA50", "MOM28", "HOLD"} and all(e["action"] == "buy" for e in events)
    assert all(e["asset"] == "BTC" for e in events)
    assert tp.equity(state["BTC:SMA50"], 160.0) == pytest.approx(1000.0 * (1 - tp.COST) ** 2, rel=1e-3)
    state, events = tp.step({}, DOWN, 141.0, "2026-12-09")
    assert [e["rule"] for e in events] == ["HOLD"] and state["BTC:SMA50"]["qty"] == 0


def test_one_decision_per_day():
    state, _ = tp.step({}, UP, 160.0, "2026-12-09")
    again, events = tp.step(state, DOWN, 100.0, "2026-12-09")
    assert events == [] and again == state


def test_rule_turning_off_sells_and_records_the_result():
    state, _ = tp.step({}, UP, 160.0, "2026-12-09")
    state, events = tp.step(state, DOWN, 140.0, "2026-12-10")
    assert sorted(e["rule"] for e in events) == ["MOM28", "SMA50"] and all(e["action"] == "sell" for e in events)
    assert state["BTC:SMA50"]["qty"] == 0 and events[0]["result"] < 0 and "below" in events[0]["why"]
    assert state["BTC:HOLD"]["qty"] > 0


def test_too_little_history_does_nothing():
    assert tp.step({}, UP[:40], 140.0, "2026-12-09") == ({}, [])


def test_run_saves_state_and_diary(tmp_path):
    rows = [[i * 86_400_000, 0, 0, 0, c] for i, c in enumerate(UP + [165.0])]  # last row = still forming
    out = tp.run(tmp_path, fetch=lambda symbol: rows, symbols=("BTC",))
    assert out["BTC:SMA50"]["in_market"] and (tmp_path / "state.json").exists()
    diary = [json.loads(x) for x in (tmp_path / "diary.jsonl").read_text(encoding="utf-8").splitlines()]
    assert len(diary) == 3 and diary[0]["price"] == 165.0
    tp.run(tmp_path, fetch=lambda symbol: rows, symbols=("BTC",))
    assert len((tmp_path / "diary.jsonl").read_text(encoding="utf-8").splitlines()) == 3


def test_a_day_decided_by_the_old_code_gets_its_verdict_filled_in_without_trading():
    """Live 2026-12-10: state written before `want` existed left the orchestrator with "trend unknown"."""
    old = {name: {"cash": 1000.0, "qty": 0.0, "paid": 0.0, "day": "2026-12-09"} for name in ("SMA50", "MOM28", "HOLD")}
    state, events = tp.step(old, DOWN, 140.0, "2026-12-09")
    assert events == [] and [state[f"BTC:{n}"]["cash"] for n in ("SMA50", "MOM28", "HOLD")] == [1000.0] * 3
    assert (state["BTC:SMA50"]["want"], state["BTC:HOLD"]["want"]) == (False, True)
    assert state["BTC:SMA50"]["price"] == 140.0 and "SMA50" not in state


def test_each_coin_keeps_its_own_wallets_and_is_decided_on_its_own_prices(tmp_path):
    """Operator 2026-12-12: trade ETH or SOL, not only BTC."""
    rows = {"BTC": [[i, 0, 0, 0, c] for i, c in enumerate(UP + [165.0])],
            "ETH": [[i, 0, 0, 0, c] for i, c in enumerate(DOWN + [139.0])],
            "SOL": [[i, 0, 0, 0, c] for i, c in enumerate(UP + [166.0])]}
    out = tp.run(tmp_path, fetch=lambda symbol: rows[symbol], symbols=("BTC", "ETH", "SOL"))
    assert out["BTC:SMA50"]["in_market"] and out["SOL:SMA50"]["in_market"]
    assert not out["ETH:SMA50"]["in_market"]                     # its own price is falling
    assert out["ETH:HOLD"]["in_market"] and len(out) == 9
    diary = [json.loads(x) for x in (tmp_path / "diary.jsonl").read_text(encoding="utf-8").splitlines()]
    assert {(d["asset"], d["rule"]) for d in diary if d["action"] == "buy"} == {
        ("BTC", "SMA50"), ("BTC", "MOM28"), ("BTC", "HOLD"), ("SOL", "SMA50"), ("SOL", "MOM28"), ("SOL", "HOLD"),
        ("ETH", "HOLD")}


def test_one_coin_failing_to_fetch_does_not_stop_the_others(tmp_path):
    def fetch(symbol):
        if symbol == "ETH":
            raise OSError("no network")
        return [[i, 0, 0, 0, c] for i, c in enumerate(UP + [165.0])]

    out = tp.run(tmp_path, fetch=fetch, symbols=("BTC", "ETH"))
    assert out["BTC:SMA50"]["in_market"] and not any(k.startswith("ETH") for k in out)


def test_old_bare_rule_names_are_read_as_bitcoin(tmp_path):
    (tmp_path / "state.json").write_text(json.dumps(
        {"SMA50": {"cash": 0.0, "qty": 0.5, "paid": 1000.0, "day": "2026-12-09", "want": True, "price": 100.0}}),
        encoding="utf-8")
    out = tp.run(tmp_path, fetch=lambda s: [[i, 0, 0, 0, c] for i, c in enumerate(UP + [165.0])], symbols=("BTC",))
    assert out["BTC:SMA50"]["in_market"] and "SMA50" not in out
