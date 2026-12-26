"""One orchestrator cycle:  python -m bootstrap.orchestrate            (run)
                             python -m bootstrap.orchestrate status     (show the last result)

Reads what every agent published, fuses it per asset (orchestrator/core/fusion.py), asks every agent one
question (conductor roll call), writes data/orchestrator/assessment.json and publishes a
``system.fusion.assessment`` event when a decision changes. It can only restrict; it places no order.
"""
from __future__ import annotations

import argparse
import json
import os
from datetime import timezone
from pathlib import Path

from bootstrap import risk_flags
from bootstrap.wire import build_bus, build_store
from orchestrator.core.conductor import Conductor
from orchestrator.core.fusion import HEALTH, fuse
from orchestrator.event_bus.envelope import make_event_id
from orchestrator.event_bus.store import EventStore

_ROOT = Path(__file__).resolve().parents[1]
OUT = _ROOT / "data" / "orchestrator" / "assessment.json"
ASSETS = ("BTC", "ETH", "SOL")
FACTS = ["a001.*", "a002.*", "a003.*", "a005.*", "a015.*", "t03.*"]
# a liveness probe must be cheap: A003's `latest_findings` runs every detector and timed out live (2026-12-12)
ROLL_CALL = {"A001": "detectors", "A002": "stats", "A003": "store_stats", "A005": "snapshot", "A006": "next_release",
             "A015": "latest_events", "T01": "status", "T02": "swarm", "T03": "trend"}


def _publish_if_changed(store: EventStore, a: dict) -> bool:
    shape = json.dumps([a["new_entries"], a["regime"], a["reasons"]])
    if store.get_state("orchestrator", a["asset"]) == shape:
        return False
    at = store.now().astimezone(timezone.utc).isoformat()
    event_id = make_event_id("fusion", a["asset"], shape, at)
    store.publish({
        "event_id": event_id, "type": "system.fusion.assessment", "schema_version": 1, "source": "SYS",
        "subject": f"asset:{a['asset']}", "event_time": None, "event_window": None, "observed_at": at,
        "known_at": None, "trace_id": "trc_" + event_id[4:], "causation_id": None, "detector": None,
        "confidence": None,
        "coverage": {"complete": not a["gaps"], "as_of": at, "lag_s": None, "note": f"{len(a['gaps'])} gap(s)"},
        "evidence": [{"source": s["type"], "locator": s["event_id"], "retrieved_at": at}
                     for items in a["says"].values() for s in items],
        "untrusted": False,
        "data": {"asset": a["asset"], "new_entries": a["new_entries"], "regime": a["regime"], "reasons": a["reasons"],
                 "conflicts": a["conflicts"], "gaps": a["gaps"]},
    })
    store.set_state("orchestrator", a["asset"], shape)
    return True


def _read_flags(path: Path | None, now) -> dict | None:
    """Active pause flags. {} only when there is no file; None when there is one we cannot read."""
    path = Path(path or risk_flags.FLAGS_FILE)
    if not path.exists():
        return {}
    try:
        flags = json.loads(path.read_text(encoding="utf-8"))["flags"]
        return risk_flags.active_flags(flags, now)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def _fuse_or_hold(asset: str, events: list, flags: dict | None, health: dict, now) -> dict:
    try:
        return fuse(asset, events, flags, health, now)
    except Exception as exc:     # one asset's bad data must not stop the cycle, and must not mean "allow"
        return {"asset": asset, "as_of": now.isoformat(), "regime": "unknown", "new_entries": "hold",
                "reasons": [f"fusion failed: {type(exc).__name__}: {exc}"], "vetoes": [], "conflicts": [],
                "says": {}, "gaps": [], "confidence": None}


def run_once(store: EventStore, bus, *, out_path: Path | None = None, flags_path: Path | None = None,
             vetoes_unverified: bool = False) -> dict:
    now = store.now()
    # ponytail: reads every retained event each cycle (pruned at 90 days); add a time index if it gets slow
    events = store.read(0, limit=10 ** 6, types=FACTS)
    flags = None if vetoes_unverified else _read_flags(flags_path, now)
    health = {source: row for source in HEALTH.values() if (row := store.health(source))}
    assets = {asset: _fuse_or_hold(asset, events, flags, health, now) for asset in ASSETS}
    doc = {"version": 1, "as_of": now.isoformat(), "assets": assets,
           "roll_call": Conductor(bus).roll_call(ROLL_CALL)}
    path = Path(out_path or OUT)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(doc, indent=1), encoding="utf-8")
    os.replace(tmp, path)
    for a in assets.values():
        _publish_if_changed(store, a)
    return doc


def describe(doc: dict) -> str:
    lines = [f"Orchestrator at {doc['as_of'][:19]}"]
    for name, a in doc["assets"].items():
        lines.append(f"\n{name}: new entries {a['new_entries'].upper()} | trend {a['regime']} | {'; '.join(a['reasons'])}")
        for agent, items in a["says"].items():
            lines.append(f"  {agent} says: {items[0]['summary'][:110]}" + (f"  (+{len(items) - 1} more)" if len(items) > 1 else ""))
        lines += [f"  CONFLICT: {c['detail']}" for c in a["conflicts"]]
        lines += [f"  gap: {g}" for g in a["gaps"]]
    lines.append("\nRoll call (every agent asked through the orchestrator)")
    for agent, r in doc["roll_call"].items():
        lines.append(f"  {agent:<5} {'answered' if r['ok'] else 'NO ANSWER'}: {r['answer'][:100]}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="bootstrap.orchestrate")
    parser.add_argument("command", nargs="?", default="run", choices=("run", "status"))
    parser.add_argument("--vetoes-unverified", action="store_true",
                        help="the bus consumer failed, so new pause flags may be missing: hold everything")
    args = parser.parse_args(argv)
    if args.command == "status":
        if not OUT.exists():
            print("no assessment yet: run `python -m bootstrap.orchestrate`")
            return 1
        print(describe(json.loads(OUT.read_text(encoding="utf-8"))).encode("ascii", "replace").decode())
        return 0
    store = build_store()
    doc = run_once(store, build_bus(store=store), vetoes_unverified=args.vetoes_unverified)
    answered = sum(r["ok"] for r in doc["roll_call"].values())
    print("[orchestrate] " + ", ".join(f"{n} {a['new_entries']} ({a['regime']})" for n, a in doc["assets"].items())
          + f" | {answered}/{len(doc['roll_call'])} agents answered")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
