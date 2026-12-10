"""Read the orchestrator's assessment of Bitcoin (``data/orchestrator/assessment.json``).

Anything missing, damaged or older than 30 minutes reads as "do not enter, trend unknown": T01 never acts on
a stale opinion, and never sells because it does not know. Stdlib only; T01 imports nothing from the platform.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from backend import config


def read() -> dict:
    """{"allow": bool, "regime": "up" | "down" | "unknown", "reason": str}"""
    try:
        doc = json.loads(Path(config.ORCHESTRATOR_PATH).read_text(encoding="utf-8"))
        age = (datetime.now(timezone.utc) - datetime.fromisoformat(doc["as_of"])).total_seconds()
        btc = doc["assets"]["BTC"]
        decision, regime = btc["new_entries"], btc["regime"]
        reason = "; ".join(str(r) for r in btc.get("reasons", []))
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {"allow": False, "regime": "unknown", "reason": "no readable orchestrator assessment"}
    if age > config.ORCHESTRATOR_MAX_AGE_S:
        return {"allow": False, "regime": "unknown", "reason": f"orchestrator assessment is {age / 60:.0f} min old"}
    return {"allow": decision == "allow", "regime": regime if regime in ("up", "down") else "unknown",
            "reason": reason}
