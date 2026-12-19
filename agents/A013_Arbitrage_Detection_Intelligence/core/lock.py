"""Single-instance guard: an exclusive OS lock held for the process lifetime."""
from __future__ import annotations

import os
from pathlib import Path
from typing import IO

from agents.A013_Arbitrage_Detection_Intelligence.core import config


def acquire_lock(path: Path | None = None) -> IO | None:
    """Same technique as A005's lock (reimplemented: agents never import each other). The OS releases the
    lock on exit or crash, so there is no stale-PID cleanup. Returns the open file (keep it referenced), or
    None if another process already holds the lock. ``None`` for ``path`` means ``config.LOCK_PATH``."""
    path = Path(path if path is not None else config.LOCK_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    fh = os.fdopen(os.open(path, os.O_RDWR | os.O_CREAT), "r+")   # never written to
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
