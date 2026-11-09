"""SQLite aggregate store (layer: store). Aggregates + provenance; raw bodies live in ingestion.raw."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from agents.A003_DeFi_Flow_Intelligence.core.models import (
    PegObservation, PoolSnapshot, ProtocolSnapshot, Provenance)

DEFAULT_DB = Path(__file__).resolve().parents[1] / "memory" / "a003.db"
_SCHEMA = """
CREATE TABLE IF NOT EXISTS proto(protocol TEXT, ts INT, tokens TEXT, source_id TEXT, fetched_at TEXT, hash TEXT, flags TEXT DEFAULT '', PRIMARY KEY(protocol, ts));
CREATE TABLE IF NOT EXISTS pool(pool_id TEXT, ts INT, liquidity REAL, source_id TEXT, fetched_at TEXT, hash TEXT, PRIMARY KEY(pool_id, ts));
CREATE TABLE IF NOT EXISTS peg(asset TEXT, ts INT, venue TEXT, price REAL, source_id TEXT, fetched_at TEXT, hash TEXT, PRIMARY KEY(asset, ts, venue));
CREATE TABLE IF NOT EXISTS observed(source TEXT, subject TEXT, ts INT, PRIMARY KEY(source, subject));
"""


def _prov(sid, fat, h):
    return Provenance(sid, "", fat, h) if sid else None


class Store:
    def __init__(self, path: Path | str = DEFAULT_DB):
        if str(path) != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(str(path))
        self.db.executescript(_SCHEMA)
        try:
            self.db.execute("ALTER TABLE proto ADD COLUMN flags TEXT DEFAULT ''")   # migrate older DBs
        except sqlite3.OperationalError:
            pass

    def add_snapshots(self, snaps: list[ProtocolSnapshot]) -> None:
        for s in snaps:
            p = s.prov
            self.db.execute("INSERT OR REPLACE INTO proto VALUES(?,?,?,?,?,?,?)",
                            (s.protocol, s.ts, json.dumps(s.tokens), p and p.source_id, p and p.fetched_at,
                             p and p.response_hash, ",".join(sorted(s.flags))))
        self.db.commit()

    def snapshots(self, protocol: str) -> list[ProtocolSnapshot]:
        q = self.db.execute("SELECT ts,tokens,source_id,fetched_at,hash,flags FROM proto WHERE protocol=? ORDER BY ts",
                            (protocol,))
        return [ProtocolSnapshot(protocol, ts, {k: tuple(v) for k, v in json.loads(t).items()}, _prov(a, b, c),
                                 frozenset(f.split(",")) - {""} if (f := fl) else frozenset())
                for ts, t, a, b, c, fl in q]

    def protocols(self) -> list[str]:
        return [r[0] for r in self.db.execute("SELECT DISTINCT protocol FROM proto")]

    def add_pools(self, pools: list[PoolSnapshot]) -> None:
        for s in pools:
            p = s.prov
            self.db.execute("INSERT OR REPLACE INTO pool VALUES(?,?,?,?,?,?)",
                            (s.pool_id, s.ts, s.liquidity_usd, p and p.source_id, p and p.fetched_at,
                             p and p.response_hash))
        self.db.commit()

    def pools(self, pool_id: str) -> list[PoolSnapshot]:
        q = self.db.execute("SELECT ts,liquidity,source_id,fetched_at,hash FROM pool WHERE pool_id=? ORDER BY ts",
                            (pool_id,))
        return [PoolSnapshot(pool_id, ts, l, _prov(a, b, c)) for ts, l, a, b, c in q]

    def pool_ids(self) -> list[str]:
        return [r[0] for r in self.db.execute("SELECT DISTINCT pool_id FROM pool")]

    def add_pegs(self, pegs: list[PegObservation]) -> None:
        for s in pegs:
            p = s.prov
            self.db.execute("INSERT OR REPLACE INTO peg VALUES(?,?,?,?,?,?,?)",
                            (s.asset, s.ts, s.venue, s.price, p and p.source_id, p and p.fetched_at,
                             p and p.response_hash))
        self.db.commit()

    def pegs(self, asset: str) -> list[PegObservation]:
        q = self.db.execute("SELECT ts,venue,price,source_id,fetched_at,hash FROM peg WHERE asset=? ORDER BY ts",
                            (asset,))
        return [PegObservation(asset, ts, v, pr, _prov(a, b, c)) for ts, v, pr, a, b, c in q]

    def peg_assets(self) -> list[str]:
        return [r[0] for r in self.db.execute("SELECT DISTINCT asset FROM peg")]

    def mark_observed(self, source: str, subject: str, ts: int) -> None:
        self.db.execute("INSERT OR REPLACE INTO observed VALUES(?,?,?)", (source, subject, ts))
        self.db.commit()

    def last_observed(self, source: str, subject: str) -> int | None:
        r = self.db.execute("SELECT ts FROM observed WHERE source=? AND subject=?", (source, subject)).fetchone()
        return r[0] if r else None
