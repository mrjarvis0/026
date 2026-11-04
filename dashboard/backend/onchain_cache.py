"""Pre-computes everything the dashboard's /onchain page shows, so the web server never scans a001.db.

The supervisor runs this after each A001 ingest (by hand: python -m dashboard.backend.onchain_cache).
It writes data/dashboard/onchain.json atomically; if anything fails the previous file stays in place.
Read-only on a001.db.

File: {"generated_at": iso, "service": <onchain_snapshot.snapshot()>, "records": <read_chain_records()>}
"""
from __future__ import annotations

import heapq
import json
import os
import sqlite3
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

DB_FILE = REPO / "agents/A001_Blockchain_Intelligence/data/a001.db"
OUT_FILE = REPO / "data/dashboard/onchain.json"
LOCK_FILE = OUT_FILE.with_suffix(".lock")
MIN_AGE_SEC = 3600  # the supervisor asks every ingest (30 min); a build is ~13 min of disk, so at most hourly
LOCK_STALE_SEC = 2 * 3600
WEI = 10**18
PER_BLOCK_TOP = 5
GLOBAL_TOP = 20


def eth(wei: int) -> float:
    """Exact integer part, then the fraction: 78-digit wei values overflow a plain float division."""
    a = abs(wei)
    v = a // WEI + (a % WEI) / 1e18
    return -v if wei < 0 else v


def read_chain_records(db: sqlite3.Connection) -> dict:
    blocks = db.execute(
        "select number, timestamp, tx_count, complete, incomplete_reason, gas_used, gas_limit "
        "from blocks where chain = 'ethereum' and canonical = 1 order by number"
    ).fetchall()

    # One pass over the transactions, constant memory: running sums and bounded top lists.
    # Rank key (wei, -seq): biggest first, ties keep row order. Never compares the dict (seq is unique).
    sums: dict[int, int] = {}
    counts: dict[int, int] = {}
    by_block: dict[int, list] = {}
    top_all: list = []  # min-heap holding the GLOBAL_TOP largest
    total = 0
    # NOT INDEXED: the planner otherwise walks idx_tx_value and fetches every row at random, which on the
    # 5400 rpm disk ran at ~1 MB/s; a sequential table scan is ~50x faster.
    rows = db.execute(
        "select tx_hash, block_number, from_address, to_address, value "
        "from transactions not indexed where chain = 'ethereum'"
    )
    for seq, (tx_hash, block, frm, to, value) in enumerate(rows):
        wei = int(value or 0)
        item = (wei, -seq, {"hash": tx_hash, "block": block, "from": frm, "to": to, "eth": eth(wei)})
        total += 1
        sums[block] = sums.get(block, 0) + wei
        counts[block] = counts.get(block, 0) + 1
        lst = by_block.setdefault(block, [])
        lst.append(item)
        if len(lst) > 4 * PER_BLOCK_TOP:
            lst.sort(reverse=True)
            del lst[PER_BLOCK_TOP:]
        if len(top_all) < GLOBAL_TOP:
            heapq.heappush(top_all, item)
        else:
            heapq.heappushpop(top_all, item)

    def ranked(items: list, n: int) -> list[dict]:
        return [t for _, _, t in sorted(items, reverse=True)[:n]]

    top = ranked(top_all, GLOBAL_TOP)
    addresses = sorted({a for t in top for a in (t["from"], t["to"]) if a})
    label_rows = (
        db.execute(
            f"select address, label, entity from labels where address in ({','.join('?' * len(addresses))})", addresses
        ).fetchall()
        if addresses
        else []
    )

    tokens = [
        {"token": t, "n": n, "senders": s, "mints": m, "burns": b}
        for t, n, s, m, b in db.execute(
            "select token, count(*) n, count(distinct from_address) senders, sum(is_mint) mints, sum(is_burn) burns "
            "from token_transfers not indexed where chain = 'ethereum' group by token order by n desc limit 12"
        )
    ]
    selective = [b for b in blocks if not b[3] and b[4] == "selective_capture"]

    return {
        "selectiveGap": {
            "blocks": len(selective),
            "header": sum(b[2] or 0 for b in selective),
            "kept": sum(counts.get(b[0], 0) for b in selective),
        },
        "blocks": [
            {
                "number": number,
                "time": ts,
                "txs": tx_count,
                "complete": bool(complete),
                "reason": reason,
                "gasUsed": gas_used,
                "gasLimit": gas_limit,
                "valueEth": eth(sums.get(number, 0)),
                "top": ranked(by_block.get(number, []), PER_BLOCK_TOP),
            }
            for number, ts, tx_count, complete, reason, gas_used, gas_limit in blocks
        ],
        "top": top,
        "labels": {a: entity or label for a, label, entity in label_rows},
        "tokens": tokens,
        "tokenTotal": db.execute("select count(*) from token_transfers").fetchone()[0],
        "nftTotal": db.execute("select count(*) from nft_transfers").fetchone()[0],
        "txTotal": total,
    }


def _take_lock() -> bool:
    """Single-flight: a build takes ~13 min on the 5400 rpm disk, so overlapping runs must not stack up."""
    try:
        os.close(os.open(LOCK_FILE, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
        return True
    except FileExistsError:
        if time.time() - LOCK_FILE.stat().st_mtime < LOCK_STALE_SEC:
            return False
        LOCK_FILE.unlink(missing_ok=True)  # a crashed build left it; ponytail: two racers could both win, harmless (atomic replace)
        return _take_lock()


def main() -> None:
    """Skips when the snapshot is fresh or another build runs; --force always builds."""
    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    if "--force" not in sys.argv and OUT_FILE.exists() and time.time() - OUT_FILE.stat().st_mtime < MIN_AGE_SEC:
        print("[onchain_cache] snapshot is fresh, skipping")
        return
    if not _take_lock():
        print("[onchain_cache] another build is running, skipping")
        return
    try:
        build()
    finally:
        LOCK_FILE.unlink(missing_ok=True)


def build() -> None:
    from dashboard.backend.onchain_snapshot import snapshot  # lazy: pulls in the whole kernel adapter

    t0 = time.monotonic()
    db = sqlite3.connect(f"{DB_FILE.as_uri()}?mode=ro", uri=True)
    try:
        records = read_chain_records(db)
    finally:
        db.close()
    t1 = time.monotonic()
    print(f"[onchain_cache] records {t1 - t0:.1f}s", flush=True)
    service = snapshot()
    print(f"[onchain_cache] service {time.monotonic() - t1:.1f}s", flush=True)
    out = {"generated_at": datetime.now(UTC).isoformat(), "service": service, "records": records}
    tmp = OUT_FILE.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(out, default=str), encoding="utf-8")
    os.replace(tmp, OUT_FILE)
    print(f"[onchain_cache] {len(records['blocks'])} blocks, {records['txTotal']} txs -> {OUT_FILE}")


if __name__ == "__main__":
    main()
