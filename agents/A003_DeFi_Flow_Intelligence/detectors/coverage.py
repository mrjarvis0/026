"""Coverage / staleness (layer: intelligence). 'No snapshot, no claim': a stale source yields no claim."""
from __future__ import annotations

from agents.A003_DeFi_Flow_Intelligence.store.db import Store

DEFAULT_MAX_AGE_S = 2 * 86400     # daily-resolution sources: older than 2 days is stale


def stale_sources(store: Store, now: int, max_age_s: int = DEFAULT_MAX_AGE_S) -> list[dict]:
    """Every (source, subject) ever observed whose last observation is older than max_age_s."""
    out = []
    for source, subject, ts in store.db.execute("SELECT source, subject, ts FROM observed"):
        if now - ts > max_age_s:
            out.append({"source": source, "subject": subject, "age_s": now - ts, "event": "system.source.stale"})
    return out
