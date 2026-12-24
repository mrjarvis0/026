"""T02 on the bus: a labelled simulation, never evidence, never left behind as a growing database.

Run:  python -m pytest bootstrap/tests/test_t02_reader.py -q
"""
import json

from bootstrap import orchestrate
from bootstrap.adapters import readers
from bootstrap.wire import build_bus
from orchestrator.core.conductor import Conductor


def _snapshot(tmp_path, monkeypatch):
    path = tmp_path / "live.json"
    path.write_text(json.dumps({"as_of": "2026-12-16T00:00:00+00:00",
                                "symbols": {"BTC/USDT": {"price": 44000.0}},
                                "light": {"BTC/USDT": {"change_24h_pct": -3.9}}}))
    monkeypatch.setattr(readers, "A005_SNAPSHOT", path)


def test_t02_answers_through_the_bus_as_a_labelled_simulation(tmp_path, monkeypatch):
    _snapshot(tmp_path, monkeypatch)
    r = Conductor(build_bus()).roll_call({"T02": "swarm"})["T02"]
    assert r["ok"], r
    assert "simulation" in r["answer"] and "evidence" in r["answer"]


def test_t02_reports_all_one_thousand_bots_and_an_unwritten_database(tmp_path, monkeypatch):
    _snapshot(tmp_path, monkeypatch)
    out = readers._swarm()
    assert out["kind"] == "simulation" and out["evidence"].startswith("none")
    assert sum(out["swarm"].values()) == 1000
    assert out["scenario"]["change_24h"] == -0.039
    assert list(tmp_path.glob("*.db")) == []                      # nothing persisted: the file lived in a temp dir


def test_t02_names_the_missing_price_while_a005_is_reconnecting(tmp_path, monkeypatch):
    path = tmp_path / "live.json"
    path.write_text(json.dumps({"as_of": "2026-12-23T14:30:00+00:00", "symbols": {"BTC/USDT": {"price": None}}, "light": {"BTC/USDT": {"change_24h_pct": None}}}))
    monkeypatch.setattr(readers, "A005_SNAPSHOT", path)
    r = Conductor(build_bus()).roll_call({"T02": "swarm"})["T02"]
    assert "A005 has no BTC price" in json.dumps(r, default=str)


def test_t02_without_market_data_says_so_instead_of_guessing(tmp_path, monkeypatch):
    monkeypatch.setattr(readers, "A005_SNAPSHOT", tmp_path / "missing.json")
    r = Conductor(build_bus()).roll_call({"T02": "swarm"})["T02"]
    assert not r["ok"] or "error" in r["answer"]


def test_the_orchestrators_decision_inputs_do_not_include_the_simulation():
    assert "T02" in orchestrate.ROLL_CALL
    assert not any(f.startswith("t02") for f in orchestrate.FACTS)
