import os
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from snapshot import agents  # noqa: E402

NOW = 1_800_000_000.0
DAY = 86400


def touch(path: Path, age_s: float):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("x")
    os.utime(path, (NOW - age_s, NOW - age_s))


@pytest.fixture
def tree(tmp_path):
    reg = {
        "A001": "agents/A001_Blockchain_Intelligence",
        "A002": "agents/A002_News_Intelligence",
        "A003": "agents/A003_DeFi_Flow_Intelligence",
        "T01": "agents/T01_Smart_Binance_Intelligence",
    }
    lines = ["version: 1", "agents:"]
    for i, d in reg.items():
        lines += [f"  {i}:", f"    dir: {d}", f"    manifest: {d}/agent.yaml", f"    name: \"Name {i}\"", "    status: partial", "    trust: 2", "    enabled: true"]
    (tmp_path / "config/agents").mkdir(parents=True)
    (tmp_path / "config/agents/registry.yaml").write_text("\n".join(lines))
    a1 = tmp_path / reg["A001"]
    a1.mkdir(parents=True)
    (a1 / "agent.yaml").write_text(
        "id: A001\nrole: >\n  On-chain facts.\ntools: [rpc.call, store.read]\n"
        "memory: {reads: [global], writes: [chain]}\ninvariants: {execution_enabled: false}\n"
        "evidence:\n  detectors:\n    - {id: D1, maturity: implemented, ceiling: 0.6}\n    - {id: D2, maturity: validated, validated_for: [binance]}\n")
    (a1 / "ingestion").mkdir()
    touch(a1 / "data/a001.db", 3600)
    a2 = tmp_path / reg["A002"]
    a2.mkdir(parents=True)
    (a2 / "agent.yaml").write_text("id: A002\nevidence: {detectors: []}\n")
    touch(a2 / "data/a002.db", 2 * DAY)
    a3 = tmp_path / reg["A003"]
    a3.mkdir(parents=True)
    (a3 / "agent.yaml").write_text("id: [broken\n  yaml: :")
    t1 = tmp_path / reg["T01"]
    t1.mkdir(parents=True)
    (t1 / "agent.yaml").write_text("id: T01\ninvariants: {execution_enabled: true}\n")
    (tmp_path / "agents/A009_Technical_Pattern_Intelligence").mkdir(parents=True)
    return tmp_path


def rows(tree):
    snap = agents.snapshot(tree, NOW)
    return snap, {r["id"]: r for r in snap["registered"]}


def test_registry_order_and_led_by_data_age(tree):
    snap, by = rows(tree)
    assert [r["id"] for r in snap["registered"]] == ["A001", "A002", "A003", "T01"]
    assert by["A001"]["led"] == "green" and by["A002"]["led"] == "amber"
    assert by["T01"]["led"] == "hollow" and by["T01"]["dataAgeS"] is None


def test_broken_manifest_is_a_row_with_an_error_not_an_exception(tree):
    _, by = rows(tree)
    assert "manifest" in by["A003"]["error"]
    assert by["A003"]["detectors"] == []


def test_unregistered_folder_goes_to_the_empty_list_with_a_plain_name(tree):
    snap, _ = rows(tree)
    assert snap["empty"] == [{"id": "A009", "name": "Technical Pattern"}]


def test_summary_counts_come_from_manifests_and_file_times(tree):
    s = agents.snapshot(tree, NOW)["summary"]
    assert (s["registered"], s["detectors"], s["validated"]) == (4, 2, 1)
    assert s["wroteLastDay"] == ["A001"]
    assert s["orderCode"] == ["T01"]


def test_data_path_marks_missing_folders_dashed_and_store_age_is_measured(tree):
    _, by = rows(tree)
    boxes = {b["id"]: b for b in by["A001"]["path"]}
    assert boxes["ingestion"]["dashed"] is False
    assert boxes["validation"]["dashed"] is True and boxes["validation"]["detail"] == "no folder found"
    assert boxes["store"]["facts"][-1] == "written 1 h ago"
    assert boxes["detectors"]["detail"] == "2, 1 validated"
    assert by["A002"]["path"][4]["dashed"] is False


def test_missing_data_folders_do_not_crash(tmp_path):
    (tmp_path / "config/agents").mkdir(parents=True)
    (tmp_path / "config/agents/registry.yaml").write_text("version: 1\nagents: {}\n")
    snap = agents.snapshot(tmp_path, NOW)
    assert snap["registered"] == [] and snap["empty"] == []


def test_a001_freshness_is_the_newest_block_not_the_file_time(tree):
    import sqlite3
    db = tree / "agents/A001_Blockchain_Intelligence/data/a001.db"
    db.unlink()
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE blocks (chain TEXT, number INT, timestamp INT, canonical INT)")
    con.executemany("INSERT INTO blocks VALUES (?,?,?,?)", [("eth", 1, int(NOW - 100 * DAY), 1), ("eth", 2, int(NOW - 99 * DAY), 1), ("eth", 3, int(NOW), 0)])
    con.commit(); con.close()
    os.utime(db, (NOW - 3600, NOW - 3600))  # the file was written an hour ago ...
    _, by = rows(tree)
    assert by["A001"]["chain"]["newestBlockAgeS"] == 99 * DAY  # ... but the newest real block is 99 days old
    assert "newest block 99 d old" in by["A001"]["path"][4]["facts"]
    assert by["A001"]["led"] == "red" and by["A001"]["freshAgeS"] == 99 * DAY  # regression: the LED followed the file time and showed green


def test_unreadable_block_table_gives_none_not_a_crash(tree):
    _, by = rows(tree)  # the fixture's a001.db is plain text, not a database
    assert by["A001"]["chain"] is None


def test_sqlite_sidecar_is_not_shown_as_the_store(tree):
    a2 = tree / "agents/A002_News_Intelligence/data"
    touch(a2 / "a002.db-wal", 60)  # newer than a002.db: a write happened a minute ago
    _, by = rows(tree)
    store = by["A002"]["path"][4]
    assert store["detail"] == "a002.db" and store["facts"][-1] == "written 1 min ago"
    assert by["A002"]["newestFile"].endswith("a002.db")
