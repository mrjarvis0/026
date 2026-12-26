"""One writer at a time on a shared file, across processes (the supervisor runs several A015 jobs at once).

A lock is a file created exclusively next to the target. One left by a crashed process is taken over after
``STALE_S``. Waiting is bounded: on timeout the caller learns it did not get the lock and decides what to do.
"""
from __future__ import annotations

import os
import time
from contextlib import contextmanager
from pathlib import Path

WAIT_S = 15.0
STALE_S = 180.0


def _lock_path(target: Path) -> Path:
    return target.with_name(target.name + ".lock")


def acquire(target: Path, wait_s: float | None = None) -> bool:
    lock = _lock_path(Path(target))
    lock.parent.mkdir(parents=True, exist_ok=True)
    deadline = time.monotonic() + (WAIT_S if wait_s is None else wait_s)
    while True:
        try:
            os.close(os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
            return True
        except (FileExistsError, PermissionError):   # Windows says "denied", not "exists", in the moment the last holder's file is being deleted
            try:
                if time.time() - lock.stat().st_mtime > STALE_S:
                    lock.unlink()
                    continue
            except OSError:
                pass        # gone meanwhile: try again below, but never past the deadline
        if time.monotonic() >= deadline:
            return False
        time.sleep(0.02)


def release(target: Path) -> None:
    try:
        _lock_path(Path(target)).unlink()
    except OSError:
        pass


@contextmanager
def locked(target: Path, wait_s: float | None = None):
    """``with locked(path) as got:`` — ``got`` is False when the lock could not be had in time."""
    got = acquire(target, wait_s)
    try:
        yield got
    finally:
        if got:
            release(target)
