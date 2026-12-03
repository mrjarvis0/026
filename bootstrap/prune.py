"""Retention.   python -m bootstrap.prune --once   (the supervisor runs it weekly)

Archives (JSONL, by month) then deletes events older than ``retention_days`` (config/bus.json, 90) —
but never past a consumer's cursor, so nothing a consumer has not seen is ever removed.
The same pass deletes A005's event files older than ``a005_event_log_days`` that its relay has
already put on the bus.
"""
from __future__ import annotations

import argparse
from datetime import UTC, datetime, timedelta
from pathlib import Path

from bootstrap.relays import a005 as relay_a005
from bootstrap.wire import build_store, load_bus_config
from orchestrator.event_bus.store import DEFAULT_DB, StoreBusy

DEFAULT_ARCHIVE_DIR = DEFAULT_DB.parent / "archive"


def prune_event_files(log_dir: Path, relayed_up_to: str, older_than: datetime) -> int:
    """Delete `<UTC stamp>-NNN-a005.json` files older than `older_than` that the relay has passed
    (name <= its cursor). Anything not yet on the bus is kept however old it is."""
    cutoff = f"{older_than:%Y%m%dT%H%M%S}"
    removed = 0
    for path in Path(log_dir).glob("*-a005.json"):
        if path.name <= relayed_up_to and path.name[:15] < cutoff:
            path.unlink(missing_ok=True)
            removed += 1
    return removed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="bootstrap.prune")
    parser.add_argument("--once", action="store_true", help="run one retention pass and exit")
    parser.add_argument("--db", default=None, help="bus database path (default data/bus/bus.db)")
    parser.add_argument("--archive-dir", default=None, help="where the JSONL archives go")
    parser.add_argument("--days", type=int, default=None, help="override retention_days from config/bus.json")
    args = parser.parse_args(argv)
    days = args.days if args.days is not None else int(load_bus_config()["retention_days"])
    now = datetime.now(UTC)
    archive = Path(args.archive_dir or DEFAULT_ARCHIVE_DIR) / f"events-{now:%Y%m}.jsonl"
    try:
        store = build_store(args.db)
        removed = store.prune(now - timedelta(days=days), archive)
        keep_days = int(load_bus_config()["a005_event_log_days"])
        files = prune_event_files(relay_a005.EVENT_LOG_DIR, store.get_state("a005", "last_file", "") or "",
                                  now - timedelta(days=keep_days))
    except StoreBusy as exc:
        print(f"[prune] bus database busy: {exc}")
        return 1
    print(f"[prune] retention {days} days: archived and removed {removed} event(s); "
          f"removed {files} relayed A005 event file(s) older than {keep_days} days")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
