"""Parser watchdog. Notices are read with patterns written for today's layouts; if a site changes its page,
every notice quietly yields no coin and the feed would look "calm". So the last results per source are kept,
and a long run of unreadable spot notices is reported as a failure of that source."""
from __future__ import annotations

import json
import os
from pathlib import Path

CANARY_FILE = Path(__file__).resolve().parents[1] / "memory" / "state" / "canary.json"
RUN = 8        # this many spot notices in a row with no coin found
KEEP = 60


def _load(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def record(source: str, found: list[bool], path: Path | None = None) -> str | None:
    """``found``: for each new spot notice read this run, whether a coin or pair came out. Returns a message
    when the last ``RUN`` notices of this source all failed to, else None."""
    target = Path(path or CANARY_FILE)
    data = _load(target)
    history = [bool(x) for x in data.get(source, [])] + [bool(x) for x in found]
    data[source] = history[-KEEP:]
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp = target.with_name(target.name + ".tmp")
        tmp.write_text(json.dumps(data), encoding="utf-8")
        os.replace(tmp, target)
    except OSError:
        pass            # the watchdog must never be the thing that breaks a read
    if len(history) >= RUN and not any(history[-RUN:]):
        return (f"parser canary: the last {RUN} spot notices from {source} yielded no coin or pair; "
                "the page layout may have changed")
    return None
