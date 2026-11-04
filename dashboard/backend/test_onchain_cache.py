"""read_chain_records must reproduce what the page's old in-server scan produced (exact wei sums, ranking, gaps)."""
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from dashboard.backend.onchain_cache import eth, read_chain_records  # noqa: E402

BIG = str(10**77)  # 78 digits: overflows a double


def _db(txs, blocks=((1, "t1", 3, 1, "", 10, 20), (2, "t2", 9, 0, "selective_capture", None, None))):
    db = sqlite3.connect(":memory:")
    db.executescript(
        """create table blocks(chain, number, timestamp, tx_count, complete, incomplete_reason, gas_used, gas_limit, canonical);
           create table transactions(chain, tx_hash, block_number, from_address, to_address, value);
           create table token_transfers(chain, token, from_address, is_mint, is_burn);
           create table nft_transfers(x);
           create table labels(address, label, entity);"""
    )
    db.executemany("insert into blocks values('ethereum',?,?,?,?,?,?,?,1)", blocks)
    db.executemany("insert into transactions values('ethereum',?,?,?,?,?)", txs)
    db.execute("insert into token_transfers values('ethereum','USDT','0xa',1,0)")
    db.execute("insert into labels values('0xa','lbl','Binance')")
    return db


def test_sums_ranking_gap_and_labels():
    txs = [("h1", 1, "0xa", "0xb", "5"), ("h2", 1, "0xc", None, BIG), ("h3", 2, "0xa", "0xb", str(2 * 10**18))]
    r = read_chain_records(_db(txs))
    assert r["txTotal"] == 3
    assert r["top"][0]["hash"] == "h2" and r["top"][0]["eth"] == eth(10**77)  # 78-digit value not lost to float
    assert r["blocks"][0]["valueEth"] == eth(10**77 + 5)  # exact per-block sum, in BigInt-equivalent
    assert [t["hash"] for t in r["blocks"][0]["top"]] == ["h2", "h1"]
    assert r["blocks"][1]["valueEth"] == 2.0
    assert r["selectiveGap"] == {"blocks": 1, "header": 9, "kept": 1}  # header says 9 txs, only 1 kept
    assert r["labels"] == {"0xa": "Binance"}  # entity wins over label
    assert r["tokens"][0]["token"] == "USDT" and r["tokenTotal"] == 1


def test_ties_keep_row_order_and_per_block_top_is_capped():
    txs = [(f"h{i}", 1, "0xa", "0xb", "7") for i in range(40)]
    top = read_chain_records(_db(txs))["blocks"][0]["top"]
    assert [t["hash"] for t in top] == ["h0", "h1", "h2", "h3", "h4"]


def test_fresh_snapshot_and_running_build_are_skipped(tmp_path, monkeypatch, capsys):
    import dashboard.backend.onchain_cache as oc

    out = tmp_path / "onchain.json"
    monkeypatch.setattr(oc, "OUT_FILE", out)
    monkeypatch.setattr(oc, "LOCK_FILE", tmp_path / "onchain.lock")
    monkeypatch.setattr(oc, "build", lambda: out.write_text("{}"))
    monkeypatch.setattr(sys, "argv", ["onchain_cache"])

    oc.main()                                   # no snapshot yet: builds
    assert out.exists() and not (tmp_path / "onchain.lock").exists()
    out.write_text("marker")
    oc.main()                                   # fresh: skipped, file untouched
    assert out.read_text() == "marker" and "fresh" in capsys.readouterr().out

    sys.argv.append("--force")
    (tmp_path / "onchain.lock").write_text("")  # another build holds the lock, even --force must not stack on it
    oc.main()
    assert out.read_text() == "marker" and "another build" in capsys.readouterr().out
