"""A001 -> event bus relay: hourly exchange deposit/withdrawal flows, read READ-ONLY from its store.

Records only. A001's detectors are not validated, and this is Ethereum, not Bitcoin. Health is judged on
the age of the BLOCKS, not of the file: A001 once kept writing months-old blocks and looked alive.
"""
from __future__ import annotations

import sqlite3
from datetime import timedelta
from pathlib import Path

from bootstrap.relays.a015 import RelayResult
from orchestrator.event_bus.envelope import ContractError, EnvelopeError, make_event_id
from orchestrator.event_bus.store import EventStore

_ROOT = Path(__file__).resolve().parents[2]
DB_PATH = _ROOT / "agents" / "A001_Blockchain_Intelligence" / "data" / "a001.db"
TYPE = "a001.chain.exchange_flow"
MIN_TRANSFERS = 20               # quiet operators are noise on the bus
FRESH = timedelta(hours=3)


def to_envelope(row: dict, retrieved_at: str) -> dict:
    net = (int(row["inflow_value"] or 0) - int(row["outflow_value"] or 0)) / 10 ** 18
    event_id = make_event_id("a001", row["chain"], row["entity"], row["hour_start"], str(row["inflow_count"]),
                             str(row["outflow_count"]))
    return {
        "event_id": event_id, "type": TYPE, "schema_version": 1, "source": "A001",
        "subject": f"chain:{row['chain']}:{row['entity']}", "event_time": None, "event_window": None,
        "observed_at": row["hour_start"], "known_at": None, "trace_id": "trc_" + event_id[4:], "causation_id": None,
        "detector": None, "confidence": None,
        "coverage": {"complete": bool(row["blocks"]) and row["complete_blocks"] == row["blocks"],
                     "as_of": row["hour_start"], "lag_s": None,
                     "note": "only captured blocks; totals are floors; address labels from a public list"},
        "evidence": [{"source": "A001.store", "locator": f"exchange_flow_hourly:{row['hour_start']}:{row['entity']}",
                      "retrieved_at": retrieved_at}],
        "untrusted": True,
        "data": {"chain": row["chain"], "entity": row["entity"], "hour_start": row["hour_start"],
                 "inflow_count": row["inflow_count"], "outflow_count": row["outflow_count"],
                 "net_native": round(net, 4), "blocks": row["blocks"], "complete_blocks": row["complete_blocks"]},
    }


def relay_once(store: EventStore, *, db_path: Path | None = None) -> RelayResult:
    result, db = RelayResult(), Path(db_path or DB_PATH)
    if not db.exists():
        return result
    now = store.now()
    cursor = store.get_state("a001", "last_rolled", "") or ""
    con = sqlite3.connect(f"{db.resolve().as_uri()}?mode=ro", uri=True, timeout=5)
    try:
        con.row_factory = sqlite3.Row
        rows = [dict(r) for r in con.execute(
            "SELECT * FROM exchange_flow_hourly WHERE rolled_at > ? AND inflow_count + outflow_count >= ?"
            " ORDER BY rolled_at", (cursor, MIN_TRANSFERS))]
        newest = con.execute("SELECT MAX(hour_start) FROM exchange_flow_hourly").fetchone()[0] or ""
    finally:
        con.close()
    store.record_health("A001:chain", ok=newest >= (now - FRESH).isoformat(),
                        detail=f"newest block hour {newest}", at=now)
    result.health_updated += 1
    envelopes = []
    for row in rows:
        try:
            envelope = to_envelope(row, now.isoformat())
            store.validate(envelope)
            envelopes.append(envelope)
        except (ContractError, EnvelopeError, ValueError, TypeError) as exc:
            result.rejected.append(f"{row.get('entity')}/{row.get('hour_start')}: {exc}")
    for _, duplicate in store.publish_many(envelopes):
        result.duplicates += duplicate
        result.published += not duplicate
    if rows and not result.rejected:
        store.set_state("a001", "last_rolled", rows[-1]["rolled_at"])
    return result
