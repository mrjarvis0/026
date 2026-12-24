"""SQLite store for A013: episodes, rejections, coverage, coin hits and tracked lanes.

One connection per Store, used from one thread. WAL + a 30 s busy timeout because the disk is slow and a
second reader (the report, later T05) may open the file while the recorder writes.
"""
from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterable
from pathlib import Path

from agents.A013_Arbitrage_Detection_Intelligence.core.types import EpisodeRow, Lane, Route

_SCHEMA = """
CREATE TABLE IF NOT EXISTS episodes(
  id INTEGER PRIMARY KEY AUTOINCREMENT, coin TEXT NOT NULL, buy TEXT NOT NULL, sell TEXT NOT NULL,
  opened_at REAL NOT NULL, signal_pnl_usdt REAL NOT NULL, signal_books TEXT NOT NULL,
  confirmed_at REAL, confirm_pnl_usdt REAL, confirm_books TEXT, closed_at REAL);
CREATE INDEX IF NOT EXISTS ix_episodes_opened ON episodes(opened_at);
CREATE INDEX IF NOT EXISTS ix_episodes_route ON episodes(coin, buy, sell, closed_at);
CREATE INDEX IF NOT EXISTS ix_episodes_unconfirmed ON episodes(id) WHERE confirmed_at IS NULL;
CREATE INDEX IF NOT EXISTS ix_episodes_open ON episodes(id) WHERE closed_at IS NULL;
CREATE INDEX IF NOT EXISTS ix_episodes_lane ON episodes(opened_at, coin, buy, sell, confirm_pnl_usdt);
CREATE TABLE IF NOT EXISTS rejections(ts REAL NOT NULL, reason TEXT NOT NULL, n INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS coverage(ts REAL NOT NULL, answered TEXT NOT NULL, failed TEXT NOT NULL, skipped INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS coin_hits(coin TEXT PRIMARY KEY, hits INTEGER NOT NULL, last_ts REAL NOT NULL);
CREATE TABLE IF NOT EXISTS tracked_lanes(
  coin TEXT NOT NULL, a TEXT NOT NULL, b TEXT NOT NULL, last_touched REAL NOT NULL,
  episodes INTEGER NOT NULL, pnl_usdt REAL NOT NULL, PRIMARY KEY(coin, a, b));
"""
_EPISODE_COLS = ("id, coin, buy, sell, opened_at, signal_pnl_usdt, signal_books, "
                 "confirmed_at, confirm_pnl_usdt, confirm_books, closed_at")


def _row(r: tuple) -> EpisodeRow:
    return EpisodeRow(r[0], Route(r[1], r[2], r[3]), r[4], r[5], json.loads(r[6]), r[7], r[8],
                      json.loads(r[9]) if r[9] else None, r[10])


class Store:
    def __init__(self, path: Path) -> None:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(path, timeout=30)
        self._db.execute("PRAGMA journal_mode=WAL")
        with self._db:
            self._db.executescript(_SCHEMA)

    # --- episodes -----------------------------------------------------------------------------------
    def open_episode(self, route: Route, now: float, signal_books: dict, signal_pnl_usdt: float) -> int:
        with self._db:
            cur = self._db.execute(
                "INSERT INTO episodes(coin, buy, sell, opened_at, signal_pnl_usdt, signal_books) VALUES (?,?,?,?,?,?)",
                (route.coin, route.buy, route.sell, now, signal_pnl_usdt, json.dumps(signal_books)))
        return cur.lastrowid

    def set_confirm(self, episode_id: int, now: float, confirm_books: dict | None,
                    confirm_pnl_usdt: float | None) -> None:
        with self._db:
            self._db.execute(
                "UPDATE episodes SET confirmed_at=?, confirm_pnl_usdt=?, confirm_books=? WHERE id=?",
                (now, confirm_pnl_usdt, json.dumps(confirm_books) if confirm_books is not None else None, episode_id))

    def close_episode(self, episode_id: int, now: float) -> None:
        with self._db:
            self._db.execute("UPDATE episodes SET closed_at=? WHERE id=?", (now, episode_id))

    def open_episodes(self) -> list[EpisodeRow]:
        cur = self._db.execute(f"SELECT {_EPISODE_COLS} FROM episodes WHERE closed_at IS NULL ORDER BY id")
        return [_row(r) for r in cur]

    def unconfirmed(self, now: float, delay_s: float) -> list[EpisodeRow]:
        cur = self._db.execute(
            f"SELECT {_EPISODE_COLS} FROM episodes WHERE confirmed_at IS NULL AND opened_at <= ? ORDER BY id",
            (now - delay_s,))
        return [_row(r) for r in cur]

    def last_closed_at(self, route: Route) -> float | None:
        cur = self._db.execute("SELECT MAX(closed_at) FROM episodes WHERE coin=? AND buy=? AND sell=?",
                               (route.coin, route.buy, route.sell))
        return cur.fetchone()[0]

    def episodes_since(self, since: float) -> list[EpisodeRow]:
        cur = self._db.execute(f"SELECT {_EPISODE_COLS} FROM episodes WHERE opened_at >= ? ORDER BY id", (since,))
        return [_row(r) for r in cur]

    # --- rejections and coverage --------------------------------------------------------------------
    def add_rejections(self, now: float, counts: dict[str, int]) -> None:
        with self._db:
            self._db.executemany("INSERT INTO rejections(ts, reason, n) VALUES (?,?,?)",
                                 [(now, reason, n) for reason, n in counts.items() if n])

    def rejection_totals(self, since: float) -> dict[str, int]:
        cur = self._db.execute("SELECT reason, SUM(n) FROM rejections WHERE ts >= ? GROUP BY reason", (since,))
        return {reason: total for reason, total in cur}

    def add_coverage(self, now: float, answered: list[str], failed: list[str], skipped: int) -> None:
        with self._db:
            self._db.execute("INSERT INTO coverage(ts, answered, failed, skipped) VALUES (?,?,?,?)",
                             (now, json.dumps(answered), json.dumps(failed), skipped))

    def coverage_since(self, since: float) -> list[tuple[float, list[str], list[str], int]]:
        cur = self._db.execute("SELECT ts, answered, failed, skipped FROM coverage WHERE ts >= ? ORDER BY ts", (since,))
        return [(ts, json.loads(a), json.loads(f), s) for ts, a, f, s in cur]

    # --- coins and lanes ----------------------------------------------------------------------------
    def bump_coin_hits(self, coins: Iterable[str], now: float) -> None:
        with self._db:
            self._db.executemany(
                "INSERT INTO coin_hits(coin, hits, last_ts) VALUES (?,1,?) "
                "ON CONFLICT(coin) DO UPDATE SET hits = hits + 1, last_ts = excluded.last_ts",
                [(coin, now) for coin in coins])

    def top_coins(self, n: int) -> list[str]:
        cur = self._db.execute("SELECT coin FROM coin_hits ORDER BY hits DESC, coin LIMIT ?", (n,))
        return [coin for (coin,) in cur]

    def top_lanes(self, now: float, window_h: float, min_episodes: int, limit: int) -> list[Lane]:
        cur = self._db.execute(
            "SELECT coin, MIN(buy, sell) AS a, MAX(buy, sell) AS b, COUNT(*), "
            "SUM(COALESCE(confirm_pnl_usdt, 0)) AS pnl FROM episodes WHERE opened_at >= ? "
            "GROUP BY coin, a, b HAVING COUNT(*) >= ? ORDER BY pnl DESC, coin LIMIT ?",
            (now - window_h * 3600, min_episodes, limit))
        return [Lane(*r) for r in cur]

    def touch_lanes(self, lanes: Iterable[Lane], now: float) -> None:
        with self._db:
            self._db.executemany(
                "INSERT INTO tracked_lanes(coin, a, b, last_touched, episodes, pnl_usdt) VALUES (?,?,?,?,?,?) "
                "ON CONFLICT(coin, a, b) DO UPDATE SET last_touched=excluded.last_touched, "
                "episodes=excluded.episodes, pnl_usdt=excluded.pnl_usdt",
                [(lane.coin, lane.a, lane.b, now, lane.episodes, lane.pnl_usdt) for lane in lanes])

    def tracked_lanes(self, now: float, days: float, cap: int) -> list[Lane]:
        cur = self._db.execute(
            "SELECT coin, a, b, episodes, pnl_usdt FROM tracked_lanes WHERE last_touched >= ? "
            "ORDER BY last_touched DESC, coin LIMIT ?", (now - days * 86400, cap))
        return [Lane(*r) for r in cur]
