"""A003 -> event bus relay. A003 stays bus-unaware; this reads its SQLite store, runs its (muted) detectors and
publishes only ``deviation`` findings as validated envelopes. Idempotent by event_id (detector + subject + day).

Honest by construction: confidence is always None (unmeasured), maturity is copied from the finding, a
"none_observed"/"cannot_be_determined" result is never published as an event, and stale sources become bus health
(coverage proof), not a platform-only ``system.source.stale`` event.
"""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from bootstrap.relays.a015 import RelayResult
from orchestrator.event_bus.envelope import ContractError, EnvelopeError, make_event_id
from orchestrator.event_bus.store import EventStore

INCIDENTS_FRESH_S = 3 * 3600     # the lists are read every half hour
TYPES = {"DET-DEFI-FLOW-01": "a003.flow.deviation", "DET-DEFI-DRAIN-02": "a003.pool.drain",
         "DET-DEFI-STABLE-05": "a003.stable.peg_deviation", "DET-DEFI-INCIDENT-06": "a003.incident.reported"}
__all__ = ["TYPES", "RelayResult", "to_envelope", "relay_once", "relay_incidents"]


def to_envelope(f: dict, now: datetime) -> dict:
    """Pure mapping of one finding dict (dataclasses.asdict of Finding). Raises EnvelopeError unless it is a deviation, or a
    hack report of the incident lists."""
    wanted = "reported" if f.get("detector") == "DET-DEFI-INCIDENT-06" else "deviation"
    if f.get("status") != wanted or f.get("detector") not in TYPES:
        raise EnvelopeError("only deviation findings and incident reports of known detectors are relayed")
    provs = f.get("provenance") or []
    observed = max((p["fetched_at"] for p in provs), default=now.isoformat())
    if wanted == "reported":     # one event per hack, however often it is read again: its subject holds the day of the hack
        observed, day = datetime.fromtimestamp(f["metrics"]["first_seen"], timezone.utc).isoformat(), "once"
    else:
        day = observed[:10]
    event_id = make_event_id("a003", f["detector"], f["subject"], day)
    return {
        "event_id": event_id, "type": TYPES[f["detector"]], "schema_version": 1, "source": "A003",
        "subject": f"defi:{f['subject']}", "event_time": None, "event_window": None, "observed_at": observed,
        "known_at": None, "trace_id": "trc_" + event_id[4:], "causation_id": None,
        "detector": {"id": f["detector"], "maturity": f.get("maturity", "implemented"), "ceiling": None},
        "confidence": None,
        "coverage": {"complete": bool(f.get("coverage")), "as_of": observed, "lag_s": None,
                     "note": "A003 poll; INTERNAL USE: DeFiLlama ToS bars redistribution and commercial use without consent"},
        "evidence": [{"source": p["source_id"], "locator": p["endpoint"], "retrieved_at": p["fetched_at"]} for p in provs]
                    or [{"source": "A003.store", "locator": f["subject"], "retrieved_at": now.isoformat()}],
        "untrusted": True,                                  # protocol / token names come from external APIs
        "data": {"subject": f["subject"], "finding": f["text"], "metrics": f.get("metrics") or {},
                 **({"alternatives": f["alternatives"]} if f.get("alternatives") else {})},
    }


def relay_once(store: EventStore, *, db_path=None) -> RelayResult:
    import dataclasses

    from agents.A003_DeFi_Flow_Intelligence.detectors import run_all
    from agents.A003_DeFi_Flow_Intelligence.detectors.coverage import stale_sources
    from agents.A003_DeFi_Flow_Intelligence.store.db import DEFAULT_DB, Store

    result = RelayResult()
    db = Path(db_path or DEFAULT_DB)
    if str(db) != ":memory:" and not db.exists():
        store.record_health("A003:store", ok=False, detail="no a003 store yet")
        result.health_updated += 1
        return result
    a003 = Store(db)
    now = store.now()
    stale = stale_sources(a003, int(now.timestamp()))
    store.record_health("A003:store", ok=not stale,
                        detail=f"{len(stale)} stale source(s)" if stale else "all observed sources fresh", at=now)
    result.health_updated += 1
    envelopes = []
    for f in map(dataclasses.asdict, run_all(a003)):
        if f["status"] != "deviation":
            continue
        try:
            e = to_envelope(f, now)
            store.validate(e)
        except (ContractError, EnvelopeError) as exc:
            result.rejected.append(f"{f.get('detector')}/{f.get('subject')}: {exc}")
            continue
        envelopes.append(e)
    for _, dup in store.publish_many(envelopes):
        result.duplicates += dup
        result.published += not dup
    return result


def relay_incidents(store: EventStore, *, db_path=None) -> RelayResult:
    """Only the hack reports: a read of one small table, so it can follow each half-hourly look at the lists. The other
    detectors take a minute over the whole store and stay with the hourly poll."""
    import dataclasses

    from agents.A003_DeFi_Flow_Intelligence.detectors import incident
    from agents.A003_DeFi_Flow_Intelligence.store.db import DEFAULT_DB, Store

    result, now, a003 = RelayResult(), store.now(), Store(db_path or DEFAULT_DB)
    seen = [a003.last_observed(s, "incidents") for s in ("D146", "D007")]
    fresh = [t is not None and now.timestamp() - t <= INCIDENTS_FRESH_S for t in seen]
    store.record_health("A003:incidents", ok=all(fresh), detail=f"SlowMist {'read' if fresh[0] else 'not read'}, "
                        f"DefiLlama {'read' if fresh[1] else 'not read'} in the last {INCIDENTS_FRESH_S // 3600} h", at=now)
    result.health_updated += 1
    envelopes = []
    for f in map(dataclasses.asdict, incident.run(a003, int(now.timestamp()))):
        try:
            e = to_envelope(f, now)
            store.validate(e)
        except (ContractError, EnvelopeError) as exc:
            result.rejected.append(f"{f.get('detector')}/{f.get('subject')}: {exc}")
            continue
        envelopes.append(e)
    for _, dup in store.publish_many(envelopes):
        result.duplicates += dup
        result.published += not dup
    return result


def main(argv: list[str] | None = None) -> int:
    """`python -m bootstrap.relays.a003 --every 3600`: A003's scheduled poll, then publish deviations to the bus each cycle.
    The agent itself never imports the platform; this wrapper (platform side) joins them."""
    import argparse

    from agents.A003_DeFi_Flow_Intelligence import cli
    from bootstrap.wire import build_store

    ap = argparse.ArgumentParser(prog="a003-relay")
    ap.add_argument("--every", type=int, default=3600)
    ap.add_argument("--cycles", type=int, default=None)
    ap.add_argument("--pools", type=int, default=0)
    ap.add_argument("--incidents", action="store_true", help="only the hack lists: read them once, then publish what is new")
    a = ap.parse_args(argv)
    if a.incidents:
        from agents.A003_DeFi_Flow_Intelligence import incidents
        from agents.A003_DeFi_Flow_Intelligence.store.db import Store
        code = incidents.poll(Store())
        r = relay_incidents(build_store())
        print(f"[A003] incidents relay: published {r.published}, duplicates {r.duplicates}, rejected {len(r.rejected)}")
        return code or int(bool(r.rejected))
    protos = cli.cfg.protocols_cfg().get("protocols", {}).get("phase_1_seed") or []

    def poll_and_relay(p, n):
        rc = cli.poll(p, n)
        r = relay_once(build_store())
        print(f"[A003] relay: published {r.published}, duplicates {r.duplicates}, rejected {len(r.rejected)}")
        return rc
    return cli.watch(protos, a.pools, a.every, a.cycles, poll_fn=poll_and_relay)


if __name__ == "__main__":
    raise SystemExit(main())
