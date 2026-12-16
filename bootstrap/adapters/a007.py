"""A007 Public-Record Intelligence — message-bus adapter.

Thin, read-only adapter over A007's own store: it runs A007's muted detectors over what the
store holds and returns findings. Registering it puts A007 on the shared kernel — routed under
the sentinel gate + budget, writing the shared brain only inside A007's manifest-declared
namespaces (`public_record`, AGENTS.md §5/§7).

Honest by construction:
  * a missing store returns ``count: 0`` and claims nothing;
  * a store with no observed window returns ``coverage: "cannot_be_determined"`` rather than a
    clean zero, because an unobserved dataset is not an empty one;
  * nothing is written to the shared brain when nothing was found, since another agent would
    read a stored "no findings" as an observed quiet window;
  * every finding keeps ``alert_allowed: False`` and ``confidence: "withheld"`` until a
    backtest validates its detector.
"""
from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import yaml

from agents.A007_Public_Record_Intelligence.ingestion.dumps import DATASETS
from agents.A007_Public_Record_Intelligence.intelligence.cluster import run_all
from agents.A007_Public_Record_Intelligence.store.db import DEFAULT_DB, Store
from brain.access import AgentBrainView
from brain.store import Brain
from orchestrator.event_bus.message import Message

AGENT_ID = "A007"
BRAIN_NAMESPACE = "public_record"
_MANIFEST_PATH = (Path(__file__).resolve().parents[2] / "agents"
                  / "A007_Public_Record_Intelligence" / "agent.yaml")

Reader = Callable[[dict], dict]


def load_manifest(path: Path | str = _MANIFEST_PATH) -> dict:
    return yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}


def _open(payload: dict) -> Store | None:
    """The store, or None when there is no file to read (never an invented one)."""
    db = Path(payload.get("db_path") or DEFAULT_DB)
    if str(db) != ":memory:" and not db.exists():
        return None
    return Store(db)


def _unusable(coverage: list[dict]) -> dict:
    """What the observed windows contained that no detector could use. Reported beside every
    answer: if almost every row carries no symbol, a quiet result means almost nothing."""
    return {
        "rows_fetched": sum(c["rows_fetched"] or 0 for c in coverage),
        "rows_without_ticker": sum(c["rows_without_ticker"] or 0 for c in coverage),
        "rows_without_side": sum(c["rows_without_side"] or 0 for c in coverage),
        "rows_needing_review": sum(c["rows_needing_review"] or 0 for c in coverage),
    }


def _read_latest_findings(payload: dict) -> dict:
    """Real read over A007's store. Missing/unobserved store -> no claim (never fabricated)."""
    store = _open(payload)
    if store is None:
        return {"count": 0, "findings": [], "coverage": "cannot_be_determined",
                "observed_datasets": [], "note": "no store on disk"}
    try:
        coverage = store.coverage()
        observed = sorted({c["dataset"] for c in coverage})
        if set(observed) != set(DATASETS):
            return {"count": 0, "findings": [], "coverage": "cannot_be_determined",
                    "observed_datasets": observed,
                    "missing_datasets": sorted(set(DATASETS) - set(observed)),
                    "note": "an unobserved dataset is not an empty one"}
        ticker = payload.get("ticker")
        findings = run_all(store.congress(ticker=ticker), store.insiders(ticker=ticker))
        limit = int(payload.get("limit", 20))
        out: dict = {"count": len(findings), "findings": findings[-limit:],
                     "coverage": "observed", "observed_datasets": observed,
                     "unusable": _unusable(coverage),
                     "last_observed_at": max(c["fetched_at"] for c in coverage)}
        if findings:
            out["finding"] = {
                "key": "latest_records",
                "value": {"n": len(findings),
                          "tickers": sorted({f["ticker"] for f in findings})[:50],
                          "known_at": max((f["known_at"] for f in findings if f["known_at"]), default=None),
                          "alert_allowed": False, "confidence": "withheld"}}
        return out
    finally:
        store.close()


def _read_coverage(payload: dict) -> dict:
    """What windows this store has actually observed — what licenses or denies an absence."""
    store = _open(payload)
    if store is None:
        return {"observed_datasets": [], "coverage": "cannot_be_determined", "note": "no store on disk"}
    try:
        coverage = store.coverage()
        return {"observed_datasets": sorted({c["dataset"] for c in coverage}),
                "windows": len(coverage),
                "coverage": "observed" if coverage else "cannot_be_determined",
                "unusable": _unusable(coverage),
                "counts": store.counts(),
                "last_observed_at": max((c["fetched_at"] for c in coverage), default=None)}
    finally:
        store.close()


_INTENTS: dict[str, Reader] = {
    "latest_findings": _read_latest_findings,
    "coverage": _read_coverage,
}


def build_handler(brain_view: AgentBrainView | None = None,
                  intents: dict[str, Reader] | None = None) -> Callable[[Message], dict]:
    table = intents if intents is not None else _INTENTS

    def handle(message: Message) -> dict:
        payload = message.payload or {}
        intent = payload.get("intent") or "latest_findings"
        reader = table.get(intent)
        if reader is None:
            return {"agent": AGENT_ID, "intent": intent, "error": "unknown intent"}
        result = reader(payload)
        finding = result.get("finding")
        if brain_view is not None and finding is not None:
            brain_view.write(BRAIN_NAMESPACE, finding["key"], finding["value"])
        return {"agent": AGENT_ID, "intent": intent, **result}

    return handle


def register(bus, brain: Brain | None = None, manifest: dict | None = None,
             intents: dict[str, Reader] | None = None) -> None:
    manifest = manifest if manifest is not None else load_manifest()
    brain_view = AgentBrainView(brain, AGENT_ID, manifest) if brain is not None else None
    bus.register(AGENT_ID, build_handler(brain_view, intents), manifest)
