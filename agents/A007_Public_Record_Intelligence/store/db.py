"""Store (layer: store). SQLite over the normalized public record.

Three tables: `congress_trades`, `insider_trades`, and `fetch_coverage` -- the last one is not
bookkeeping, it is what licenses a negative claim. "No cluster this week" means nothing unless
we can show the week was observed and say how many rows a detector had to discard
(AGENTS.md §0, coverage before absence).

Rows are returned as dicts. An earlier version handed back positional tuples that callers
re-mapped by index (`row[5]` -> transaction_type), so every added column silently re-pointed
every field.

The raw feed row is deliberately NOT copied in: each record keeps its primary-source
`source_url` (the SEC filing or Senate disclosure itself), and each fetch keeps its endpoint,
timestamp and sha256, so any row can be reproduced from the dump it came from.
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

DEFAULT_DB = "data/processed/a007.db"

CONGRESS_COLUMNS = (
    "id", "politician", "bioguide_id", "party", "state", "chamber", "ticker", "asset_type",
    "asset_description", "owner", "side", "raw_side", "transaction_date", "filing_date",
    "amount_min", "amount_max", "source_url", "source_confidence", "needs_review", "source_id",
)
INSIDER_COLUMNS = (
    "id", "insider_name", "insider_cik", "insider_title", "is_director", "is_officer",
    "is_ten_pct_owner", "issuer_name", "issuer_cik", "ticker", "form_type", "sec_code", "side",
    "security_title", "is_derivative", "transaction_date", "filing_date", "shares", "price",
    "value", "shares_owned_after", "source_url", "source_confidence", "needs_review", "source_id",
)

_SCHEMA = f"""
CREATE TABLE IF NOT EXISTS congress_trades (
    {", ".join(f"{c} TEXT" if c not in ("amount_min", "amount_max", "needs_review", "source_confidence") else
               f"{c} {'REAL' if c == 'source_confidence' else 'INTEGER'}" for c in CONGRESS_COLUMNS)},
    PRIMARY KEY (id)
);
CREATE INDEX IF NOT EXISTS ix_congress_ticker ON congress_trades (ticker);
CREATE INDEX IF NOT EXISTS ix_congress_tx     ON congress_trades (transaction_date);

CREATE TABLE IF NOT EXISTS insider_trades (
    {", ".join(f"{c} TEXT" if c not in ("shares", "shares_owned_after", "needs_review", "is_derivative",
                                        "is_director", "is_officer", "is_ten_pct_owner", "price",
                                        "value", "source_confidence") else
               f"{c} {'REAL' if c in ('price', 'value', 'source_confidence') else 'INTEGER'}" for c in INSIDER_COLUMNS)},
    PRIMARY KEY (id)
);
CREATE INDEX IF NOT EXISTS ix_insider_ticker ON insider_trades (ticker);
CREATE INDEX IF NOT EXISTS ix_insider_tx     ON insider_trades (transaction_date);

CREATE TABLE IF NOT EXISTS fetch_coverage (
    id TEXT PRIMARY KEY,                -- dataset|year|fetched_at
    dataset TEXT, year INTEGER, endpoint TEXT, fetched_at TEXT, source_id TEXT,
    response_hash TEXT, rows_fetched INTEGER, rows_stored INTEGER,
    rows_without_ticker INTEGER, rows_without_side INTEGER, rows_needing_review INTEGER
);
CREATE INDEX IF NOT EXISTS ix_coverage_dataset ON fetch_coverage (dataset, fetched_at);
"""


class Store:
    def __init__(self, path: str | Path = DEFAULT_DB):
        self.path = str(path)
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.path)
        self.conn.row_factory = sqlite3.Row
        if self.path != ":memory:":
            self.conn.execute("PRAGMA journal_mode=WAL")    # a poll and a read must not block
        self.conn.executescript(_SCHEMA)
        self.conn.commit()

    def close(self) -> None:
        self.conn.close()

    # --- writes -----------------------------------------------------------------------

    def _insert(self, table: str, columns, rows) -> int:
        sql = (f"INSERT OR IGNORE INTO {table} ({', '.join(columns)}) "
               f"VALUES ({', '.join('?' * len(columns))})")
        before = self.conn.total_changes
        self.conn.executemany(sql, [[row.get(c) for c in columns] for row in rows])
        self.conn.commit()
        return self.conn.total_changes - before

    def add_congress(self, rows) -> int:
        """Insert normalized congressional trades. Returns how many were NEW: the feed's own
        row id is the key, so a rerun over the same day adds nothing."""
        return self._insert("congress_trades", CONGRESS_COLUMNS, rows)

    def add_insiders(self, rows) -> int:
        return self._insert("insider_trades", INSIDER_COLUMNS, rows)

    def record_coverage(self, prov: dict, rows=(), stored: int = 0) -> None:
        """Record that a window was observed, and what a detector could not use from it."""
        rows = list(rows)
        self.conn.execute(
            "INSERT OR REPLACE INTO fetch_coverage (id, dataset, year, endpoint, fetched_at, "
            "source_id, response_hash, rows_fetched, rows_stored, rows_without_ticker, "
            "rows_without_side, rows_needing_review) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (f"{prov.get('dataset')}|{prov.get('year')}|{prov.get('fetched_at')}",
             prov.get("dataset"), prov.get("year"), prov.get("endpoint"), prov.get("fetched_at"),
             prov.get("source_id"), prov.get("response_hash"), prov.get("rows"), stored,
             sum(1 for r in rows if not r.get("ticker")),
             sum(1 for r in rows if not r.get("side")),
             sum(1 for r in rows if r.get("needs_review"))))
        self.conn.commit()

    # --- reads ------------------------------------------------------------------------

    def _select(self, table: str, ticker: str | None, since: str | None, limit: int | None):
        sql, args = f"SELECT * FROM {table}", []
        where = []
        if ticker is not None:
            where.append("ticker = ?")
            args.append(ticker.strip().upper())
        if since is not None:
            where.append("transaction_date >= ?")
            args.append(since)
        if where:
            sql += " WHERE " + " AND ".join(where)
        sql += " ORDER BY transaction_date DESC, id"
        if limit:
            sql += f" LIMIT {int(limit)}"
        return [dict(r) for r in self.conn.execute(sql, args)]

    def congress(self, ticker=None, since=None, limit=None) -> list[dict]:
        return self._select("congress_trades", ticker, since, limit)

    def insiders(self, ticker=None, since=None, limit=None) -> list[dict]:
        return self._select("insider_trades", ticker, since, limit)

    def coverage(self, dataset=None) -> list[dict]:
        sql = "SELECT * FROM fetch_coverage"
        args = []
        if dataset:
            sql += " WHERE dataset = ?"
            args.append(dataset)
        sql += " ORDER BY fetched_at"
        return [dict(r) for r in self.conn.execute(sql, args)]

    def latest_fetch(self, dataset: str) -> dict | None:
        row = self.conn.execute(
            "SELECT * FROM fetch_coverage WHERE dataset = ? ORDER BY fetched_at DESC LIMIT 1",
            (dataset,)).fetchone()
        return dict(row) if row else None

    def counts(self) -> dict:
        return {"congress_trades": self.conn.execute("SELECT COUNT(*) FROM congress_trades").fetchone()[0],
                "insider_trades": self.conn.execute("SELECT COUNT(*) FROM insider_trades").fetchone()[0],
                "fetches": self.conn.execute("SELECT COUNT(*) FROM fetch_coverage").fetchone()[0]}

    def __repr__(self) -> str:
        return f"Store({self.path!r}, {json.dumps(self.counts())})"
