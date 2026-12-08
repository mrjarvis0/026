"""Bot roster + diary in SQLite. closing() because `with conn` alone leaks the handle on Windows."""
import json
import sqlite3
from contextlib import closing

_COLS = ("ts", "bot_id", "kind", "strategy", "detail", "bot_gain", "our_cost", "provenance")


class Store:
    def __init__(self, db_path: str):
        self.db_path = db_path
        self._write(
            "CREATE TABLE IF NOT EXISTS bots (bot_id TEXT PRIMARY KEY, strategy TEXT, params TEXT,"
            " created_at TEXT DEFAULT CURRENT_TIMESTAMP)")
        self._write(
            "CREATE TABLE IF NOT EXISTS diary (id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, bot_id TEXT,"
            " kind TEXT, strategy TEXT, detail TEXT, bot_gain REAL, our_cost REAL, provenance TEXT)")

    def _write(self, sql: str, rows: list | None = None) -> None:
        with closing(sqlite3.connect(self.db_path)) as conn, conn:
            conn.executemany(sql, rows) if rows is not None else conn.execute(sql)

    def _read(self, sql: str, args: tuple = ()) -> list[dict]:
        with closing(sqlite3.connect(self.db_path)) as conn:
            conn.row_factory = sqlite3.Row
            return [dict(r) for r in conn.execute(sql, args)]

    def add_bot(self, bot_id: str, strategy: str, params: dict) -> None:
        self._write("INSERT OR REPLACE INTO bots (bot_id, strategy, params) VALUES (?,?,?)",
                    [(bot_id, strategy, json.dumps(params))])

    def bots(self) -> list[dict]:
        return [dict(r, params=json.loads(r["params"])) for r in self._read("SELECT * FROM bots")]

    def record_many(self, rows: list[dict]) -> None:
        self._write(f"INSERT INTO diary ({','.join(_COLS)}) VALUES ({','.join('?' * len(_COLS))})",
                    [tuple(r[c] for c in _COLS) for r in rows])

    def record_diary(self, row: dict) -> None:
        self.record_many([row])

    def diary(self, kind: str | None = None, limit: int = 500, source: str | None = None) -> list[dict]:
        """Newest first. `source` limits to one run (the provenance prefix)."""
        tests = [(c, v) for c, v in (("kind=?", kind), ("instr(provenance, ?)=1", source)) if v]
        where = "WHERE " + " AND ".join(c for c, _ in tests) if tests else ""
        args = tuple(v for _, v in tests)
        return self._read(f"SELECT * FROM diary {where} ORDER BY id DESC LIMIT ?", args + (limit,))

    def counts(self) -> dict:
        return {r["kind"]: r["n"] for r in self._read("SELECT kind, COUNT(*) n FROM diary GROUP BY kind")}

    def reset(self) -> None:
        self._write("DELETE FROM diary")
        self._write("DELETE FROM bots")
