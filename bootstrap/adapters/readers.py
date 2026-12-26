"""Message-bus adapters for A005, A006, T01, T02 and T03: read-only answers from each agent's own files.

Missing or unreadable data is answered with an ``error`` (the bus reports it as failed), never with a guess.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

from orchestrator.event_bus.message import Message

_ROOT = Path(__file__).resolve().parents[2]
A005_SNAPSHOT = _ROOT / "data" / "market" / "live.json"
A006_CALENDAR = _ROOT / "data" / "macro" / "calendar.json"
T01_DB = _ROOT / "agents" / "T01_Smart_Binance_Intelligence" / "data" / "trades.db"
T03_STATE = _ROOT / "agents" / "T03_Strategy_Intelligence_Hub" / "data" / "trend_paper" / "state.json"


def _handler(agent: str, intent: str, read):
    def handle(message: Message) -> dict:
        asked = (message.payload or {}).get("intent", intent)
        if asked != intent:
            return {"agent": agent, "intent": asked, "error": "unknown intent"}
        try:
            return {"agent": agent, "intent": intent, **read()}
        except (OSError, ValueError, KeyError, TypeError, AttributeError, sqlite3.Error) as exc:
            return {"agent": agent, "intent": intent, "error": f"no data: {type(exc).__name__}: {exc}"}

    return handle


def _snapshot() -> dict:
    data = json.loads(Path(A005_SNAPSHOT).read_text(encoding="utf-8"))
    return {"as_of": data["as_of"], "prices": {s: v.get("price") for s, v in data["symbols"].items()}}


def _releases() -> dict:
    """A006: the next releases, and whether a quiet time runs now. Older than a day: no answer, a date may have moved."""
    data, now = json.loads(Path(A006_CALENDAR).read_text(encoding="utf-8")), datetime.now(timezone.utc)
    if now - datetime.fromisoformat(data["as_of"]) > timedelta(days=1):
        raise ValueError(f"A006's calendar is from {data['as_of']}")
    ahead = [e for e in data["events"] if datetime.fromisoformat(e["at"]) > now]
    pick = lambda e: {k: e[k] for k in ("id", "title", "at", "timed", "quiet", "moves", "note")}  # noqa: E731
    return {"as_of": data["as_of"], "next": [pick(e) for e in ahead[:5]], "next_that_moves_prices": next((pick(e) for e in ahead if e["quiet"]), None),
            "quiet_now": next((pick(e) for e in data["events"] if e["quiet"] and datetime.fromisoformat(e["quiet"][0]) <= now < datetime.fromisoformat(e["quiet"][1])), None)}


def _status() -> dict:
    con = sqlite3.connect(f"{Path(T01_DB).resolve().as_uri()}?mode=ro", uri=True, timeout=5)
    try:
        opened = [r[0] for r in con.execute("SELECT symbol FROM trades WHERE mode='paper' AND status='open'")]
        n, pnl = con.execute("SELECT COUNT(*), COALESCE(SUM(pnl), 0) FROM trades WHERE mode='paper'"
                             " AND status='closed' AND COALESCE(exit_reason,'') != 'reset'").fetchone()
    finally:
        con.close()
    return {"open_positions": opened, "closed_trades": n, "paper_pnl": round(pnl, 2)}


def _trend() -> dict:
    state = json.loads(Path(T03_STATE).read_text(encoding="utf-8"))
    return {"rules": {name: {"long": w["want"], "day": w["day"]} for name, w in state.items() if "want" in w}}


def _swarm() -> dict:
    """T02: what 1000 rule-following bots would do at A005's BTC price and 24 h move.

    A SIMULATION: the swarm applies its own rules to this one input and observes nothing, so the answer
    carries ``evidence: none`` and the orchestrator's fusion does not read it (FACTS has no t02). A fresh
    temp database per call: a persistent one would grow by 1000 reaction rows every roll call."""
    import tempfile

    from agents.T02_Swarm_Trading_Intelligence.skills.simulate import init_and_simulate

    snap = json.loads(Path(A005_SNAPSHOT).read_text(encoding="utf-8"))
    price, change = snap["symbols"]["BTC/USDT"]["price"], snap["light"]["BTC/USDT"]["change_24h_pct"]
    if price is None or change is None:  # A005 just started, or the network is down: unknown, not zero
        raise ValueError(f"A005 has no BTC price right now (as of {snap.get('as_of')})")
    price, change = float(price), float(change) / 100
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        out = init_and_simulate(str(Path(tmp) / "swarm.db"), price, change)
    return {"kind": "simulation", "evidence": "none: the swarm applies its own rules, it observes nothing",
            "scenario": {"symbol": "BTC/USDT", "price": price, "change_24h": round(change, 4), "as_of": snap["as_of"]},
            "swarm": out["summary"]}


a005_handler = _handler("A005", "snapshot", _snapshot)
a006_handler = _handler("A006", "next_release", _releases)
t02_handler = _handler("T02", "swarm", _swarm)
t01_handler = _handler("T01", "status", _status)
t03_handler = _handler("T03", "trend", _trend)
