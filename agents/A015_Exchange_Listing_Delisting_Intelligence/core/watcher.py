"""The state watcher: fetch a keyed state, compare it with the saved one, log what changed.

One engine for announcements, scheduled delistings, risk tags and wallet status, with the poller's rules:
a failed, empty or truncated fetch is a failure (state kept); the first run is a baseline; reports are
written durably BEFORE the state advances, so a crash re-detects them with the same ids.
"""
from __future__ import annotations

import json
import os
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path

from . import event_log, filelock

STATE_DIR = Path(__file__).resolve().parents[1] / "memory" / "state"
MIN_KEEP_FRACTION = 0.5
LOCK_WAIT_S = 15.0       # a second process on the same source waits this long, then reports it busy
KEEP_OLD_LIMIT = 500


def _load(path: Path) -> dict | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _save(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data), encoding="utf-8")
    os.replace(tmp, path)


def run_source(name: str, exchange: str, fetch: Callable[[], dict], detect: Callable, **kwargs) -> dict:
    """Run one source under its lock; see ``_run_source`` for the arguments."""
    path = (kwargs.get("state_dir") or STATE_DIR) / f"{name}.json"
    if not filelock.acquire(path, LOCK_WAIT_S):
        return {"exchange": exchange, "ok": False, "error": "busy: another run holds this source", "baseline": False,
                "reports": [], "observed_at": datetime.now(timezone.utc).isoformat(), "spot_markets": 0}
    try:
        return _run_source(name, exchange, fetch, detect, **kwargs)
    finally:
        filelock.release(path)


def _run_source(name: str, exchange: str, fetch: Callable[[], dict], detect: Callable, *, guard: bool = True,
               keep_old: bool = False, allow_empty: bool = False, state_dir: Path | None = None,
               log_dir: Path | None = None,
               now: datetime | None = None) -> dict:
    """``detect(exchange, old | None, new, now)`` returns reports; ``old`` is None on the baseline run.
    ``keep_old`` remembers keys that left the source (a rotating announcement page), ``guard`` refuses a
    state that shrank by more than half."""
    result = {"exchange": exchange, "ok": False, "error": None, "baseline": False, "reports": [],
              "observed_at": (now or datetime.now(timezone.utc)).isoformat(), "spot_markets": 0}
    path = (state_dir or STATE_DIR) / f"{name}.json"
    try:
        new = fetch()
        now = now or datetime.now(timezone.utc)     # when it was read, which for a slow source is not when we began
        result["observed_at"] = now.isoformat()
        if not new and not allow_empty:     # for maintenance, "none planned" is a real answer
            raise ValueError("source returned nothing")
        saved = _load(path)
        old = saved["state"] if saved else None
        if guard and old and len(new) < MIN_KEEP_FRACTION * len(old):
            raise ValueError(f"state shrank {len(old)} -> {len(new)}; treated as a failed fetch")
        reports = detect(exchange, old, new, now)
        if reports:
            previous_at = saved["at"] if saved else None
            for report in reports:
                report.setdefault("id_basis", f"{name}|{previous_at}")
                report.update(observed_at=now.isoformat(), old_snapshot_at=previous_at, source_name=name)
            event_log.append_events(exchange, reports, f"{name}|{previous_at}", log_dir=log_dir)
        state = new
        if keep_old and old:
            state = dict(list({**old, **new}.items())[-KEEP_OLD_LIMIT:])
        _save(path, {"at": now.isoformat(), "state": state})
    except Exception as exc:  # noqa: BLE001 - one bad source must not stop the others
        result["error"] = f"{type(exc).__name__}: {exc}"
        return result
    result.update(ok=True, baseline=old is None, reports=reports, spot_markets=len(new))
    return result
