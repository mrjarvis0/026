"""The coins that are "mine": what T01 trades or holds (its watchlist) and what A005 follows (its feed).

Both are plain files under ``data/market/`` — the same hand-off T01 already uses with A005 — so A015 reads
them and imports nothing from either agent. A file that is missing or unreadable is named in ``notes``;
with neither file there is no list, and that is an error, never "everything".
"""
from __future__ import annotations

import json
import time
from pathlib import Path

MARKET_DIR = Path(__file__).resolve().parents[3] / "data" / "market"
STALE_FEED_S = 24 * 3600


class MineError(RuntimeError):
    pass


def _read(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _bases(symbols) -> set[str]:
    return {str(s).split("/")[0].upper() for s in symbols if isinstance(s, str) and "/" in s}


def load(market_dir: Path | None = None) -> dict:
    folder = Path(market_dir or MARKET_DIR)
    coins: set[str] = set()
    notes: list[str] = []
    found = 0
    watch = _read(folder / "watchlist.json")
    if isinstance(watch, dict) and isinstance(watch.get("symbols"), list):
        coins |= _bases(watch["symbols"])
        found += 1
    else:
        notes.append("T01 watchlist.json missing or unreadable")
    live_path = folder / "live.json"
    live = _read(live_path)
    if isinstance(live, dict) and isinstance(live.get("symbols"), dict):
        coins |= _bases(live["symbols"]) | _bases(live.get("light") or {})
        found += 1
        try:
            age = time.time() - live_path.stat().st_mtime
        except OSError:
            age = 0
        if age > STALE_FEED_S:
            notes.append(f"A005 coin list is {age / 3600:.0f} h old (A005 not running?)")
    else:
        notes.append("A005 live.json missing or unreadable")
    if not found:
        raise MineError(f"no coin list found in {folder}")
    return {"coins": coins, "notes": notes, "dir": str(folder)}
