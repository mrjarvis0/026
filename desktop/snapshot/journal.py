"""The operator's own trade log. It records what he did on the exchange; it never places, suggests or confirms an order,
and the table has no column that could hold an order id, an exchange or a key. Reading never creates the file."""
from __future__ import annotations

import math
import re
import sqlite3
import time
from pathlib import Path

COIN = (re.compile(r"^[^\W_a-z]{2,15}/[A-Z0-9]{2,10}$"), "coin must look like ETH/USDT")  # same shape A005 accepts
NAMES = {"stock": (re.compile(r"^[\^A-Z0-9][A-Z0-9.&=^-]{0,19}$"), "stock must look like AAPL or TCS.NS"), "forex": (re.compile(r"^[A-Z]{3}/[A-Z]{3}$"), "pair must look like EUR/USD")}  # as desktop/yahoo.js
CHOICES = {"market": ("spot", "futures", "stock", "forex"), "style": ("intraday", "swing", "position"), "side": ("long", "short")}
SCHEMA = """CREATE TABLE IF NOT EXISTS trades (id INTEGER PRIMARY KEY AUTOINCREMENT, created_at REAL NOT NULL, coin TEXT NOT NULL, market TEXT NOT NULL,
style TEXT NOT NULL, side TEXT NOT NULL, entry REAL, size REAL, stop REAL, target REAL, signal TEXT NOT NULL, why TEXT NOT NULL DEFAULT '')"""


def _path(root) -> Path:
    return Path(root) / "data" / "journal" / "journal.db"


def _num(trade: dict, field: str):
    v = trade.get(field)
    if v is None or v == "":
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        raise ValueError(f"{field} must be a number") from None
    if not math.isfinite(f) or f <= 0:
        raise ValueError(f"{field} must be a positive number")
    return f


def _clean(trade: dict) -> dict:
    out = {}
    coin = str(trade.get("coin") or "").strip().upper()
    if not coin:
        raise ValueError("coin is required")
    shape, wrong = NAMES.get(str(trade.get("market") or "").strip().lower(), COIN)
    if not shape.fullmatch(coin):
        raise ValueError(wrong)
    out["coin"] = coin
    for field, allowed in CHOICES.items():
        v = str(trade.get(field) or "").strip().lower()
        if not v:
            raise ValueError(f"{field} is required")
        if v not in allowed:
            raise ValueError(f"{field} must be one of {', '.join(allowed)}")
        out[field] = v
    signal = str(trade.get("signal") or "").strip()
    if not signal:
        raise ValueError("signal (what made you look) is required")
    if len(signal) > 80:
        raise ValueError("signal must be 80 characters or fewer")
    out["signal"] = signal
    why = str(trade.get("why") or "").strip()
    if len(why) > 1000:
        raise ValueError("why must be 1000 characters or fewer")
    out["why"] = why
    for field in ("entry", "size", "stop", "target"):
        out[field] = _num(trade, field)
    return out


def add(root, trade: dict, now: float | None = None) -> int:
    t = _clean(trade)
    p = _path(root)
    p.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(p, timeout=5)
    try:
        con.execute(SCHEMA)
        cur = con.execute("INSERT INTO trades (created_at, coin, market, style, side, entry, size, stop, target, signal, why) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                          (time.time() if now is None else now, t["coin"], t["market"], t["style"], t["side"], t["entry"], t["size"], t["stop"], t["target"], t["signal"], t["why"]))
        con.commit()
        return cur.lastrowid
    finally:
        con.close()


def rows(root) -> list[dict]:
    p = _path(root)
    if not p.is_file():
        return []
    con = sqlite3.connect(f"{p.resolve().as_uri()}?mode=ro", uri=True, timeout=5)
    con.row_factory = sqlite3.Row
    try:
        return [dict(r) for r in con.execute("SELECT * FROM trades ORDER BY id DESC")]
    except sqlite3.OperationalError:  # file exists but no table yet
        return []
    finally:
        con.close()
