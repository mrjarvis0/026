"""Two processes write the same status file (the market poll and the fast announcement check)."""
import threading

from agents.A015_Exchange_Listing_Delisting_Intelligence.core import filelock, poll_status


def result(n):
    return {"ok": True, "error": None, "baseline": False, "observed_at": "2026-12-06T00:00:00+00:00", "spot_markets": n}


def test_concurrent_writers_never_lose_each_others_entries(tmp_path):
    path = tmp_path / "poll_status.json"

    def writer(prefix):
        for i in range(40):
            poll_status.write_poll_status({f"{prefix}{i}": result(i)}, path=path)

    threads = [threading.Thread(target=writer, args=(p,)) for p in ("a", "b", "c")]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert len(poll_status.read_poll_status(path)) == 120


def test_a_busy_lock_times_out_instead_of_hanging(tmp_path, monkeypatch):
    monkeypatch.setattr(filelock, "WAIT_S", 0.2)
    target = tmp_path / "x.json"
    with filelock.locked(target) as got:
        assert got is True
        with filelock.locked(target) as second:
            assert second is False
    with filelock.locked(target) as again:
        assert again is True            # released after the first holder left


def test_denied_while_the_old_lock_is_being_deleted_means_wait(tmp_path, monkeypatch):
    """Regression (seen 2026-12-26 under load): Windows answers "permission denied" for a file in deletion; the writer crashed and its entry was lost."""
    real, said = filelock.os.open, []

    def denied_twice(*a, **k):
        said.append(1)
        if len(said) <= 2:
            raise PermissionError(13, "Permission denied")
        return real(*a, **k)
    monkeypatch.setattr(filelock.os, "open", denied_twice)
    with filelock.locked(tmp_path / "x.json", 2) as got:
        assert got is True and len(said) == 3


def test_a_folder_that_never_allows_it_ends_at_the_deadline(tmp_path, monkeypatch):
    def denied(*a, **k):
        raise PermissionError(13, "Permission denied")
    monkeypatch.setattr(filelock.os, "open", denied)
    assert filelock.acquire(tmp_path / "x.json", 0.1) is False


def test_a_stale_lock_from_a_crash_is_taken_over(tmp_path, monkeypatch):
    import os
    import time
    target = tmp_path / "x.json"
    lock = target.with_suffix(".json.lock")
    lock.write_text("crashed")
    old = time.time() - filelock.STALE_S - 5
    os.utime(lock, (old, old))
    with filelock.locked(target) as got:
        assert got is True
