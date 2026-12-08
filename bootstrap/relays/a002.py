"""A002 -> event bus relay. A002 stays bus-unaware; this reads its SQLite store READ-ONLY.

Every narrative about a crypto asset becomes one record per (asset, verdict, source count), so a story
gaining confirmations is seen again. Records, not alerts: A002's verdict is unmeasured, so the envelope
carries no confidence; A002's own score stays inside the data.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import timedelta
from pathlib import Path

from bootstrap.relays.a015 import RelayResult
from orchestrator.event_bus.envelope import ContractError, EnvelopeError, make_event_id
from orchestrator.event_bus.store import EventStore

_ROOT = Path(__file__).resolve().parents[2]
DB_PATH = _ROOT / "agents" / "A002_News_Intelligence" / "data" / "processed" / "a002.db"
TYPE = "a002.news.narrative"
LOOKBACK = timedelta(days=3)     # re-reading is free: event ids are idempotent
FRESH = timedelta(hours=6)       # A002 scans every 2 h


def to_envelope(row: dict, asset: str, retrieved_at: str) -> dict:
    event_id = make_event_id("a002", str(row["id"]), asset, str(row["epistemic_status"]), str(row["source_count"]))
    return {
        "event_id": event_id, "type": TYPE, "schema_version": 1, "source": "A002", "subject": f"asset:{asset}",
        "event_time": None, "event_window": None, "observed_at": row["last_seen"], "known_at": None,
        "trace_id": "trc_" + event_id[4:], "causation_id": None,
        "detector": {"id": "verification", "maturity": "implemented", "ceiling": None}, "confidence": None,
        "coverage": {"complete": None, "as_of": row["last_seen"], "lag_s": None,
                     "note": "A002 RSS/API scan; absence of a story is not proof nothing happened"},
        "evidence": [{"source": "A002.store", "locator": f"narrative:{row['id']}", "retrieved_at": retrieved_at}],
        "untrusted": True,                                   # headline text written by strangers
        "data": {"asset": asset, "claim": str(row["claim_text"])[:300], "category": row["category"] or "general",
                 "epistemic_status": row["epistemic_status"] or "unconfirmed",
                 "source_count": int(row["source_count"] or 0), "confidence": float(row["confidence"] or 0.0),
                 "last_seen": row["last_seen"], "coordination_score": float(row["coordination_score"] or 0.0),
                 "fomo_score": float(row["fomo_score"] or 0.0), "status": row["status"] or ""},
    }


def relay_once(store: EventStore, *, db_path: Path | None = None) -> RelayResult:
    result, db = RelayResult(), Path(db_path or DB_PATH)
    if not db.exists():
        return result
    now = store.now()
    con = sqlite3.connect(f"{db.resolve().as_uri()}?mode=ro", uri=True, timeout=5)
    try:
        con.row_factory = sqlite3.Row
        crypto = {r[0] for r in con.execute("SELECT DISTINCT symbol FROM entities WHERE entity_type='crypto'")}
        rows = [dict(r) for r in con.execute("SELECT * FROM narratives WHERE last_seen >= ?",
                                             ((now - LOOKBACK).isoformat(),))]
        newest = con.execute("SELECT MAX(last_seen) FROM narratives").fetchone()[0] or ""
    finally:
        con.close()
    store.record_health("A002:news", ok=newest >= (now - FRESH).isoformat(), detail=f"newest story {newest}", at=now)
    result.health_updated += 1
    envelopes = []
    for row in rows:
        try:
            for asset in sorted(set(json.loads(row["entities"] or "[]")) & crypto):
                envelope = to_envelope(row, asset, now.isoformat())
                store.validate(envelope)
                envelopes.append(envelope)
        except (ContractError, EnvelopeError, ValueError, TypeError) as exc:
            result.rejected.append(f"narrative:{row.get('id')}: {exc}")
    for _, duplicate in store.publish_many(envelopes):
        result.duplicates += duplicate
        result.published += not duplicate
    return result
