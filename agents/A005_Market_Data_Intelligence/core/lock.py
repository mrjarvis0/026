"""Single-instance guard: an exclusive OS lock held for the process lifetime."""
from __future__ import annotations

import os
from pathlib import Path
from typing import IO

LOCK_PATH = Path(__file__).resolve().parents[3] / "data" / "market" / "a005.lock"


def acquire_lock(path: Path = LOCK_PATH) -> IO | None:
    """Same technique as live/supervisor.py acquire_lock (reimplemented: A005 never imports live/).
    The OS releases the lock on exit or crash, so there is no stale-PID cleanup. Returns the open
    file (keep it referenced), or None if another process already holds the lock."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    # create-if-missing without append mode: the lock file is never written to (architecture law)
    fh = os.fdopen(os.open(path, os.O_RDWR | os.O_CREAT), "r+")
    try:
        fh.seek(0)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        fh.close()
        return None
    return fh
