"""A006 -> event bus: one look at the calendar's sources, then every result that is out becomes one event.  python -m bootstrap.relays.a006

A006 itself never imports the platform; this wrapper (platform side) joins them. An event repeats an official figure next to the forecast
that was known before it. It names no side: research/macro found nothing left to follow after the first half hour."""
from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path

from agents.A006_Macro_Econ_Intelligence import agenda
from bootstrap.relays.a015 import RelayResult
from orchestrator.event_bus.envelope import ContractError, EnvelopeError, make_event_id
from orchestrator.event_bus.store import EventStore

DET, TYPE = "DET-MACRO-RELEASE-01", "a006.macro.release"
DAYS = 7     # older results are history, not news


def to_envelope(e: dict) -> dict:
    out = {n: f for n, f in e["figures"].items() if f.get("actual")}
    if not out:
        raise EnvelopeError("a release without a result is not an event")
    read = min(f["read_at"] for f in out.values())
    event_id = make_event_id("a006", DET, e["id"], "once")
    said = "; ".join(f"{n} {f['actual']}, forecast {f.get('forecast') or 'unknown'}, before {f.get('previous') or 'unknown'}" for n, f in out.items())
    return {
        "event_id": event_id, "type": TYPE, "schema_version": 1, "source": "A006", "subject": f"macro:{e['group']}",
        "event_time": e["at"], "event_window": None, "observed_at": read, "known_at": e["at"], "trace_id": "trc_" + event_id[4:], "causation_id": None,
        "detector": {"id": DET, "maturity": "implemented", "ceiling": None}, "confidence": None,
        "coverage": {"complete": True, "as_of": read, "lag_s": None, "note": "official result; the forecast is from an unofficial weekly list (Forex Factory)"},
        "evidence": [{"source": "A006", "locator": u, "retrieved_at": read} for u in sorted({f["result_from"] for f in out.values()})],
        "untrusted": True, "data": {"group": e["group"], "title": e["title"], "day": e["day"], "finding": f"{e['title']}: {said}", "figures": out,
                                    **({"quiet": e["quiet"]} if e["quiet"] else {})}}


def relay_once(store: EventStore, path: Path | None = None) -> RelayResult:
    result, now, state = RelayResult(), store.now(), agenda.load(path or agenda.FILE)
    bad = [k for k, v in state["sources"].items() if v.get("error")]
    fresh = bool(state.get("as_of")) and now - datetime.fromisoformat(state["as_of"]) < timedelta(hours=2)
    store.record_health("A006:calendar", ok=fresh and not bad, at=now,
                        detail="no calendar yet" if not state.get("as_of") else f"not read: {', '.join(bad)}" if bad else "all sources read" if fresh else f"last look {state['as_of']}")
    result.health_updated += 1
    ready = []
    for e in state["events"]:
        if not (now - timedelta(days=DAYS) <= datetime.fromisoformat(e["at"]) <= now) or not any(f.get("actual") for f in e["figures"].values()):
            continue
        try:
            env = to_envelope(e)
            store.validate(env)
        except (ContractError, EnvelopeError, KeyError) as exc:
            result.rejected.append(f"{e.get('id')}: {exc}")
            continue
        ready.append(env)
    for _, dup in store.publish_many(ready):
        result.duplicates += dup
        result.published += not dup
    return result


def main() -> int:
    from bootstrap.wire import build_store
    looked = agenda.poll()
    for x in looked["failed"]:
        print(f"[A006] FAILED {x}".encode("ascii", "replace").decode())
    r = relay_once(build_store())
    print(f"[A006] macro: {len(looked['changes'])} change(s), {len(looked['failed'])} failure(s); published {r.published}, duplicates {r.duplicates}, rejected {len(r.rejected)}")
    return int(bool(r.rejected) or not looked["alive"])     # one dead list is bad health on the bus, not a failed job: a backoff would delay the results of the others


if __name__ == "__main__":
    raise SystemExit(main())
