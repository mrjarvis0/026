"""A001 resumed from its checkpoint and was months behind the chain (August blocks fetched in December)."""
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import supervisor as sup  # noqa: E402


def test_ingest_takes_the_newest_blocks_then_rolls_up_the_last_hour(tmp_path, monkeypatch):
    db = tmp_path / "data" / "a001.db"
    db.parent.mkdir()
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE blocks (chain, number, canonical)")
    con.execute("INSERT INTO blocks VALUES ('ethereum', 1000, 1)")
    con.commit()
    con.close()
    calls = []
    monkeypatch.setattr(sup, "A001_DIR", tmp_path)
    monkeypatch.setattr(sup, "run", lambda args, label, **kw: calls.append(args) or True)
    monkeypatch.setattr(sup, "refresh_onchain_cache", lambda: None)
    assert sup.a001_ingest() is True
    ingest, flows = calls
    assert "--backfill" in ingest and "--start" not in ingest        # newest window, not the checkpoint
    assert flows[1] == "flows" and "--rollup" in flows and flows[flows.index("--from-height") + 1] == "701"


def test_a_failed_ingest_still_counts_as_failed_and_no_database_means_no_rollup(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(sup, "A001_DIR", tmp_path)
    monkeypatch.setattr(sup, "run", lambda args, label, **kw: calls.append(args) or False)
    monkeypatch.setattr(sup, "refresh_onchain_cache", lambda: None)
    assert sup.a001_ingest() is False and len(calls) == 1


def test_flows_are_rolled_up_even_when_the_ingest_ran_out_of_time(tmp_path, monkeypatch):
    """60 blocks can take longer than the 15 minute job limit; whatever was stored must still be rolled up."""
    db = tmp_path / "data" / "a001.db"
    db.parent.mkdir()
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE blocks (chain, number, canonical)")
    con.execute("INSERT INTO blocks VALUES ('ethereum', 1000, 1)")
    con.commit()
    con.close()
    calls = []
    monkeypatch.setattr(sup, "A001_DIR", tmp_path)
    monkeypatch.setattr(sup, "run", lambda args, label, **kw: calls.append(args) or False)
    monkeypatch.setattr(sup, "refresh_onchain_cache", lambda: None)
    assert sup.a001_ingest() is False                       # still reported as failed (retried with backoff)
    assert [a[1] for a in calls] == ["ingest", "flows"]


def test_a_batch_fits_inside_the_job_limit():
    assert sup.A001_BLOCKS <= 40      # about 13 s per block on the free RPC tier; 900 s limit
