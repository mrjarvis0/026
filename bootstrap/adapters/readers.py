"""Message-bus adapters for A005, T01 and T03: read-only answers from each agent's own files.

Missing or unreadable data is answered with an ``error`` (the bus reports it as failed), never with a guess.
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from orchestrator.event_bus.message import Message

_ROOT = Path(__file__).resolve().parents[2]
A005_SNAPSHOT = _ROOT / "data" / "market" / "live.json"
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


a005_handler = _handler("A005", "snapshot", _snapshot)
t01_handler = _handler("T01", "status", _status)
t03_handler = _handler("T03", "trend", _trend)
