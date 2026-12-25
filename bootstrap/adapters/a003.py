"""A003 DeFi Flow Intelligence — message-bus adapter.

Thin, read-only adapter over A003's own store: it runs A003's muted detectors over what the
store holds and returns findings. Registering it puts A003 on the shared kernel — routed
under the sentinel gate + budget, writing the shared brain only inside A003's manifest-declared
namespaces (`defi`, AGENTS.md §5/§7).

Honest by construction: an empty store returns ``count: 0``; every finding keeps
``alert_allowed: False`` and ``confidence: withheld`` until a backtest validates its detector.
"""
from __future__ import annotations

import dataclasses
import time
from collections.abc import Callable
from pathlib import Path

import yaml

from agents.A003_DeFi_Flow_Intelligence.detectors import incident, run_all
from agents.A003_DeFi_Flow_Intelligence.store.db import DEFAULT_DB, Store
from brain.access import AgentBrainView
from brain.store import Brain
from orchestrator.event_bus.message import Message

AGENT_ID = "A003"
_MANIFEST_PATH = Path(__file__).resolve().parents[2] / "agents" / "A003_DeFi_Flow_Intelligence" / "agent.yaml"

Reader = Callable[[dict], dict]


def load_manifest(path: Path | str = _MANIFEST_PATH) -> dict:
    return yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}


def _read_latest_findings(payload: dict) -> dict:
    """Real read over A003's store. Missing/empty store -> [] (never fabricated)."""
    db = Path(payload.get("db_path") or DEFAULT_DB)
    if str(db) != ":memory:" and not db.exists():
        return {"count": 0, "findings": []}
    findings = [dataclasses.asdict(f) for f in run_all(Store(db))]
    shown = [f for f in findings if f["status"] == "deviation"] if payload.get("only_deviations") else findings
    limit = int(payload.get("limit", 20))
    out: dict = {"count": len(shown), "findings": shown[-limit:]}
    deviations = [f for f in findings if f["status"] == "deviation"]
    if deviations:
        out["finding"] = {"key": "latest_deviations",
                          "value": {"n": len(deviations), "subjects": [f["subject"] for f in deviations][:50]}}
    return out


def _read_store_stats(payload: dict) -> dict:
    """Liveness without cost: row counts only. `latest_findings` runs every detector (60 s+ on the real store)."""
    db = Path(payload.get("db_path") or DEFAULT_DB)
    if str(db) != ":memory:" and not db.exists():
        return {"protocols": 0, "pools": 0, "peg_assets": 0}
    store = Store(db)
    return {"protocols": len(store.protocols()), "pools": len(store.pool_ids()), "peg_assets": len(store.peg_assets())}


def _read_incidents(payload: dict) -> dict:
    """Hack reports first seen in the last week (one small table, no detector run)."""
    db = Path(payload.get("db_path") or DEFAULT_DB)
    if str(db) != ":memory:" and not db.exists():
        return {"count": 0, "findings": []}
    found = [dataclasses.asdict(f) for f in incident.run(Store(db), int(payload.get("now") or time.time()))]
    return {"count": len(found), "findings": found[: int(payload.get("limit", 20))]}


_INTENTS: dict[str, Reader] = {"latest_findings": _read_latest_findings, "store_stats": _read_store_stats, "incidents": _read_incidents}


def build_handler(brain_view: AgentBrainView | None = None,
                  intents: dict[str, Reader] | None = None) -> Callable[[Message], dict]:
    table = intents if intents is not None else _INTENTS

    def handle(message: Message) -> dict:
        intent = (message.payload or {}).get("intent", "latest_findings")
        reader = table.get(intent)
        if reader is None:
            return {"agent": AGENT_ID, "intent": intent, "error": "unknown intent"}
        result = reader(message.payload or {})
        finding = result.get("finding")
        if brain_view is not None and finding is not None:
            brain_view.write("defi", finding["key"], finding["value"])   # manifest: writes [defi, projects.*]
        return {"agent": AGENT_ID, "intent": intent, **result}

    return handle


def register(bus, brain: Brain | None = None, manifest: dict | None = None,
             intents: dict[str, Reader] | None = None) -> None:
    manifest = manifest if manifest is not None else load_manifest()
    brain_view = AgentBrainView(brain, AGENT_ID, manifest) if brain is not None else None
    bus.register(AGENT_ID, build_handler(brain_view, intents), manifest)
