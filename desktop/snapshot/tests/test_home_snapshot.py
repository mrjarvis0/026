import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from snapshot import home  # noqa: E402

NOW = 1_800_000_000.0
A003 = "agents/A003_DeFi_Flow_Intelligence/memory/a003.db"
A001 = "agents/A001_Blockchain_Intelligence/data/a001.db"
iso = lambda ts: datetime.fromtimestamp(ts, timezone.utc).isoformat()  # noqa: E731
wei = lambda eth: str(int(eth * 10**18)).zfill(80)  # A001 stores 80-digit zero-padded strings


def mk(path: Path, ddl: str, rows, ins: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path)
    con.execute(ddl)
    con.executemany(ins, rows)
    con.commit(); con.close()


@pytest.fixture
def tree(tmp_path):
    mk(tmp_path / A003, "CREATE TABLE peg (asset TEXT, ts INT, venue TEXT, price REAL)",
       [("USDT", NOW - 7200, "old", 0.9000), ("USDT", NOW - 60, "a", 0.9990), ("USDT", NOW - 60, "b", 0.9992), ("USDT", NOW - 60, "c", 0.9980),
        ("USDC", NOW - 60, "a", 1.0008)], "INSERT INTO peg VALUES (?,?,?,?)")
    mk(tmp_path / A001, "CREATE TABLE exchange_flow_hourly (key TEXT PRIMARY KEY, chain TEXT, hour_start TEXT, entity TEXT, inflow_value TEXT, outflow_value TEXT)",
       [("k1", "ethereum", iso(NOW - 2 * 3600), "X", wei(100), wei(250)), ("k2", "ethereum", iso(NOW - 3 * 3600), "Y", wei(10), wei(10)),
        ("k0", "ethereum", iso(NOW - 40 * 86400), "Z", wei(5), wei(1))], "INSERT INTO exchange_flow_hourly VALUES (?,?,?,?,?,?)")
    return tmp_path


def test_pegs_use_each_assets_newest_reading_and_the_middle_venue_price(tree):
    p = home.snapshot(tree, NOW)["pegs"]
    assert p["ok"] is True
    usdt = next(a for a in p["assets"] if a["asset"] == "USDT")
    assert usdt["price"] == pytest.approx(0.9990) and usdt["venues"] == 3  # the 2-hour-old 0.90 is not used
    assert usdt["bps"] == pytest.approx(-10.0)
    assert p["newest"] == iso(NOW - 60)


def test_whale_flow_in_the_last_day_is_a_net_in_native_coin_and_labelled_incomplete(tree):
    w = home.snapshot(tree, NOW)["whales"]
    assert w["ok"] is True and w["newest"] == iso(NOW - 2 * 3600)
    assert w["last24h"]["netOutflowEth"] == pytest.approx(150.0)  # (250 - 100) + (10 - 10)
    assert w["last24h"]["rows"] == 2
    assert w["incomplete"] is True


def test_old_whale_data_gives_no_day_figure_but_still_the_newest_time(tmp_path, tree):
    mk(tmp_path / "x" / "a001.db", "CREATE TABLE t (a)", [], "INSERT INTO t VALUES (?)")  # unrelated file must not matter
    con = sqlite3.connect(tree / A001)
    con.execute("DELETE FROM exchange_flow_hourly WHERE key IN ('k1','k2')"); con.commit(); con.close()
    w = home.snapshot(tree, NOW)["whales"]
    assert w["last24h"] is None and w["newest"] == iso(NOW - 40 * 86400)


def test_each_source_fails_on_its_own(tmp_path):
    s = home.snapshot(tmp_path, NOW)
    assert s["pegs"]["ok"] is False and s["pegs"]["error"]
    assert s["whales"]["ok"] is False and s["whales"]["error"]


def test_collector_files_pass_through_and_a_missing_or_broken_one_is_an_error_for_that_feed_only(tmp_path):
    d = tmp_path / "data" / "home"
    d.mkdir(parents=True)
    (d / "flow.json").write_text('{"asOf": "x", "windows": {}}')
    (d / "toptraders.json").write_text("{not json")
    s = home.snapshot(tmp_path, NOW)
    assert s["flow"] == {"ok": True, "data": {"asOf": "x", "windows": {}}, "error": None}
    assert s["topTraders"]["ok"] is False and "unreadable" in s["topTraders"]["error"]
    assert s["stablecoin"]["ok"] is False and "has not run yet" in s["stablecoin"]["error"]
    assert "pegs" in s and "whales" in s   # the older sources are unaffected
