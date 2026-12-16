"""Fleet study: grade the trading books from the trades the agents already wrote.  BUILD-NEW 2026-12-16.

Read-only. It opens T01's ``trades.db`` with ``mode=ro`` (imports nothing from T01), and for each book and each
bucket (side, exit, regime, factor) states: how many trades, % won, mean result after fees, a t-statistic, and
a verdict in plain words. Writes ``data/study/scoreboard.json`` every run and one line a day to
``data/study/diary.jsonl``. It changes no setting anywhere: learning that changes behaviour lives inside the
agent that owns the behaviour (T01's futures desk blocks a bucket that loses with evidence). This only makes
everyone read the same honest numbers.

Run:  python -m bootstrap.study [--print]
"""
from __future__ import annotations

import json
import math
import os
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "agents" / "T01_Smart_Binance_Intelligence" / "data" / "trades.db"
OUT = ROOT / "data" / "study"
BOOKS = {"paper": "T01 spot (indicator vote, long only)", "paper_futures": "T01 futures desk (long + short, many coins)"}
MIN_N = 30          # below this a verdict is a coin toss, so none is given
# Not graded here yet, said out loud so a quiet scoreboard is never read as "all fine":
NOT_GRADED = ["A002 predictions (5 made, 3 resolved; nothing schedules `resolve`)",
              "A003 / A005 / A007 detectors (no labelled outcomes, so no measured error rate)",
              "T03 trend paper wallets", "T04 Survival Arena (not on the bus)"]


def stats(xs: list[float]) -> dict:
    n = len(xs)
    if n == 0:
        return {"n": 0, "win_pct": None, "mean_pct": None, "t": None, "verdict": "no trades yet"}
    mean = sum(xs) / n
    sd = math.sqrt(sum((x - mean) ** 2 for x in xs) / (n - 1)) if n > 1 else 0.0
    t = mean / (sd / math.sqrt(n)) if sd > 0 else 0.0
    if n < MIN_N:
        verdict = f"too few trades to judge ({n}/{MIN_N})"
    elif t <= -2:
        verdict = "LOSING, with evidence"
    elif t >= 2:
        verdict = "winning with evidence (paper, past data: not a promise)"
    else:
        verdict = "no clear edge either way"
    return {"n": n, "win_pct": round(100 * sum(x > 0 for x in xs) / n, 1), "mean_pct": round(mean, 4),
            "t": round(t, 2), "verdict": verdict}


def _read(db: Path):
    con = sqlite3.connect(f"{db.resolve().as_uri()}?mode=ro", uri=True, timeout=5)
    con.row_factory = sqlite3.Row
    try:
        trades = [dict(r) for r in con.execute(
            "SELECT mode, side, pnl, pnl_pct, exit_reason, entry_regime, entry_factor FROM trades "
            "WHERE status='closed' AND COALESCE(exit_reason,'') NOT IN ('reset','app_closed')")]
        state = {r["key"]: r["value"] for r in con.execute("SELECT key, value FROM state WHERE key IN ('fut_blocked','fut_balance')")}
        return trades, state
    finally:
        con.close()


def build(db: Path = DB, now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    trades, state = _read(db)
    books = {}
    for mode, label in BOOKS.items():
        rows = [t for t in trades if t["mode"] == mode]
        buckets: dict[str, list[float]] = {}
        for t in rows:
            pct = float(t["pnl_pct"] or 0.0)
            for key in (f"side={t['side']}", f"exit={t['exit_reason']}", f"{t['side']}|regime={t['entry_regime']}",
                        f"{t['side']}|factor={t['entry_factor']}"):
                buckets.setdefault(key, []).append(pct)
        books[mode] = {"label": label, "total_pnl": round(sum(float(t["pnl"] or 0) for t in rows), 2),
                       **stats([float(t["pnl_pct"] or 0.0) for t in rows]),
                       "buckets": {k: stats(v) for k, v in sorted(buckets.items())}}
    try:
        blocked = json.loads(state.get("fut_blocked") or "{}")
    except ValueError:
        blocked = {}
    return {"as_of": now.isoformat(), "books": books, "futures_blocked_buckets": blocked,
            "not_graded_yet": NOT_GRADED}


def _atomic(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def _diary_has(path: Path, day: str) -> bool:
    try:
        last = path.read_text(encoding="utf-8").strip().splitlines()[-1]
        return json.loads(last).get("date") == day
    except (OSError, IndexError, ValueError):
        return False


def run(db: Path = DB, out: Path = OUT, now: datetime | None = None) -> dict:
    board = build(db, now)
    _atomic(out / "scoreboard.json", json.dumps(board, indent=1))
    day = board["as_of"][:10]
    diary = out / "diary.jsonl"
    if not _diary_has(diary, day):
        line = {"date": day, "books": {m: {k: b[k] for k in ("n", "win_pct", "mean_pct", "t", "total_pnl", "verdict")}
                                       for m, b in board["books"].items()},
                "blocked": sorted(board["futures_blocked_buckets"])}
        with diary.open("a", encoding="utf-8") as f:
            f.write(json.dumps(line) + "\n")
    return board


if __name__ == "__main__":
    try:
        board = run()
    except (OSError, sqlite3.DatabaseError) as exc:
        print(f"[study] cannot read trades.db: {exc}", file=sys.stderr)
        sys.exit(1)
    for mode, b in board["books"].items():
        print(f"[study] {b['label']}: n={b['n']} win={b['win_pct']}% mean={b['mean_pct']}% total={b['total_pnl']} -> {b['verdict']}")
    if "--print" in sys.argv:
        print(json.dumps(board, indent=1))
