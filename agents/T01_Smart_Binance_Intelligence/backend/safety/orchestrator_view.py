"""Read the orchestrator's assessment of one coin (``data/orchestrator/assessment.json``).

Anything missing, damaged or older than 30 minutes reads as "do not enter, trend unknown": T01 never acts on
a stale opinion, and never sells because it does not know. Stdlib only; T01 imports nothing from the platform.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from backend import config


def read(asset: str = "BTC") -> dict:
    """{"allow": bool, "regime": "up" | "down" | "unknown", "reason": str} for one asset ("BTC", "ETH", ...).
    An asset the orchestrator does not cover reads as "no entry": T01 never trades on an opinion nobody gave."""
    try:
        doc = json.loads(Path(config.ORCHESTRATOR_PATH).read_text(encoding="utf-8"))
        age = (datetime.now(timezone.utc) - datetime.fromisoformat(doc["as_of"])).total_seconds()
        mine = doc["assets"][asset]
        decision, regime = mine["new_entries"], mine["regime"]
        reason = "; ".join(str(r) for r in mine.get("reasons", []))
    except KeyError:
        return {"allow": False, "regime": "unknown", "reason": f"the orchestrator has no assessment for {asset}"}
    except (OSError, ValueError, TypeError, AttributeError):
        return {"allow": False, "regime": "unknown", "reason": "no readable orchestrator assessment"}
    if age > config.ORCHESTRATOR_MAX_AGE_S:
        return {"allow": False, "regime": "unknown", "reason": f"orchestrator assessment is {age / 60:.0f} min old"}
    return {"allow": decision == "allow", "regime": regime if regime in ("up", "down") else "unknown",
            "reason": reason}
