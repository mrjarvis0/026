"""T03 daily trend tracker -> event bus: one `t03.trend.regime` per rule per day (long or cash), read from the
tracker's state file READ-ONLY. A shared record of what the rules that passed research/trend say; nothing here acts."""
from __future__ import annotations

import json
from datetime import timedelta
from pathlib import Path

from bootstrap.relays.a015 import RelayResult
from orchestrator.event_bus.envelope import ContractError, EnvelopeError, make_event_id
from orchestrator.event_bus.store import EventStore

_ROOT = Path(__file__).resolve().parents[2]
STATE_PATH = _ROOT / "agents" / "T03_Strategy_Intelligence_Hub" / "data" / "trend_paper" / "state.json"
TYPE = "t03.trend.regime"
FRESH = timedelta(days=2)    # the tracker decides once per closed day


def to_envelope(rule: str, wallet: dict, retrieved_at: str) -> dict:
    event_id = make_event_id("t03", "trend", rule, wallet["day"], str(bool(wallet["want"])))
    return {
        "event_id": event_id, "type": TYPE, "schema_version": 1, "source": "T03", "subject": f"rule:{rule}",
        "event_time": None, "event_window": None, "observed_at": retrieved_at, "known_at": None,
        "trace_id": "trc_" + event_id[4:], "causation_id": None,
        "detector": {"id": f"trend-{rule.lower()}", "maturity": "implemented", "ceiling": None}, "confidence": None,
        "coverage": {"complete": True, "as_of": wallet["day"], "lag_s": None,
                     "note": "daily closes; passed a pre-registered backtest on BTC and ETH, not proof of future profit"},
        "evidence": [{"source": "T03.trend_paper", "locator": f"state:{rule}:{wallet['day']}", "retrieved_at": retrieved_at}],
        "untrusted": False,
        "data": {"rule": rule, "day": wallet["day"], "long": bool(wallet["want"]), "price": float(wallet["price"])},
    }


def relay_once(store: EventStore, *, state_path: Path | None = None) -> RelayResult:
    result, path = RelayResult(), Path(state_path or STATE_PATH)
    if not path.exists():
        return result
    now = store.now()
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        result.rejected.append(f"trend state unreadable: {exc}")
        return result
    newest = max((w.get("day", "") for w in state.values() if isinstance(w, dict)), default="")
    store.record_health("T03:trend", ok=bool(newest) and newest >= (now - FRESH).date().isoformat(),
                        detail=f"last decision day {newest or 'none'}", at=now)
    result.health_updated += 1
    envelopes = []
    for rule, wallet in state.items():
        if not isinstance(wallet, dict) or "want" not in wallet or "price" not in wallet:
            continue    # written before the regime was recorded
        try:
            envelope = to_envelope(rule, wallet, now.isoformat())
            store.validate(envelope)
            envelopes.append(envelope)
        except (ContractError, EnvelopeError, ValueError, TypeError) as exc:
            result.rejected.append(f"{rule}: {exc}")
    for _, duplicate in store.publish_many(envelopes):
        result.duplicates += duplicate
        result.published += not duplicate
    return result
