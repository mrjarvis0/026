"""A006 -> event bus: one look at the calendar's sources, then every result that is out becomes one event.  python -m bootstrap.relays.a006

A006 itself never imports the platform; this wrapper (platform side) joins them. An event repeats an official figure next to the forecast
that was known before it. It names no side: research/macro found nothing left to follow after the first half hour."""
from __future__ import annotations

import ctypes
import sys
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path

from agents.A006_Macro_Econ_Intelligence import agenda, context
from bootstrap import wake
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
    said = "; ".join(f"{n} {f['actual']}, forecast {f.get('forecast') or 'unknown'}{' (' + f['forecast_from'] + ')' if f.get('forecast') and f.get('forecast_from') else ''}, before {f.get('previous') or 'unknown'}"
                     for n, f in out.items())
    return {
        "event_id": event_id, "type": TYPE, "schema_version": 1, "source": "A006", "subject": f"macro:{e['group']}",
        "event_time": e["at"], "event_window": None, "observed_at": read, "known_at": e["at"], "trace_id": "trc_" + event_id[4:], "causation_id": None,
        "detector": {"id": DET, "maturity": "implemented", "ceiling": None}, "confidence": None,
        "coverage": {"complete": True, "as_of": read, "lag_s": None, "note": "official result; forecasts: Forex Factory (unofficial), Kalshi (traded) or the Cleveland Fed, as named"},
        "evidence": [{"source": "A006", "locator": u, "retrieved_at": read} for u in sorted({f["result_from"] for f in out.values()})],
        "untrusted": True, "data": {"group": e["group"], "title": e["title"], "day": e["day"], "finding": f"{e['title']}: {said}", "figures": out,
                                    **({"quiet": e["quiet"]} if e["quiet"] else {}), **({"moves": e["moves"]} if e.get("moves") else {})}}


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


@contextmanager
def awake():
    """The laptop does not fall asleep while this process waits for a release (Windows only; ends with the process)."""
    kernel = ctypes.windll.kernel32 if sys.platform == "win32" else None
    if kernel:
        kernel.SetThreadExecutionState(0x80000000 | 0x00000001)     # ES_CONTINUOUS | ES_SYSTEM_REQUIRED
    try:
        yield
    finally:
        if kernel:
            kernel.SetThreadExecutionState(0x80000000)


def say(text: str) -> None:
    print(text.encode("ascii", "replace").decode(), flush=True)


def main() -> int:
    """One look and its events. Close to a release it stays, up to 20 minutes after it, and publishes the result the moment it is read."""
    from bootstrap.wire import build_store
    with agenda.alone() as free:
        if not free:
            say("[A006] macro: another look is running")
            return 0
        store, bad, looks = build_store(), False, 0
        with awake():
            for looked in agenda.follow():
                looks += 1
                r = relay_once(store)
                for x in looked["failed"]:
                    say(f"[A006] FAILED {x}")
                if looked["changes"] or looked["failed"] or looks == 1:
                    say(f"[A006] macro: {len(looked['changes'])} change(s), {len(looked['failed'])} failure(s); published {r.published}, duplicates {r.duplicates}, rejected {len(r.rejected)}")
                for c in looked["changes"]:
                    if c["kind"] == "result":
                        say(f"[A006] RESULT {c['id']} {min(f['seconds_after'] for f in c['figures'].values())} s after the release: "
                            + "; ".join(f"{n} {f['actual']} (expected {f.get('forecast') or 'unknown'})" for n, f in c["figures"].items()))
                # one dead list is bad health on the bus, not a failed job: a backoff would delay the results of the others
                bad = bad or bool(r.rejected) or not looked["alive"]
        for x in context.refresh():
            say(f"[A006] FAILED {x}")
        if (done := wake.renew(agenda.load(agenda.FILE)["events"])):
            say(f"[A006] {done}")
    return int(bad)


if __name__ == "__main__":
    raise SystemExit(main())
