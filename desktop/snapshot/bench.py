"""Benchmarks beside the operator's own journal: the paper bots, read-only. They are not advice and not proof of an edge."""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

T01 = "agents/T01_Smart_Binance_Intelligence/data/trades.db"
T03 = "agents/T03_Strategy_Intelligence_Hub/data/trend_paper"
STAKE = 1000.0  # T03 gives each coin and rule $1,000 of paper money
MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def money(v: float) -> str:
    return f"{'-' if v < 0 else '+'}${abs(v):,.2f}"


def _verdicts(root: Path) -> dict:
    try:
        books = json.loads((root / "data" / "study" / "scoreboard.json").read_text(encoding="utf-8")).get("books", {})
        return {k: b.get("verdict") for k, b in books.items() if isinstance(b, dict)}
    except (OSError, ValueError):
        return {}


def _book(con, mode: str, verdict) -> dict:
    closed = con.execute("SELECT COUNT(*), COALESCE(SUM(pnl > 0), 0), COALESCE(SUM(pnl), 0) FROM trades WHERE mode = ? AND status = 'closed'", (mode,)).fetchone()
    open_n = con.execute("SELECT COUNT(*) FROM trades WHERE mode = ? AND status = 'open'", (mode,)).fetchone()[0]
    return {"closed": closed[0], "won": int(closed[1]), "open": open_n, "pnl": round(closed[2], 4), "verdict": verdict}


def _futures_extras(con, book: dict) -> None:
    latest = con.execute("SELECT symbol, side, pnl, exit_reason, closed_at FROM trades WHERE mode = 'paper_futures' AND status = 'closed' ORDER BY closed_at DESC LIMIT 9").fetchall()
    book["latest"] = [{"coin": s.split("/")[0], "side": "short" if side == "sell" else "long", "pnl": round(p, 2), "exit": e, "closed": c} for s, side, p, e, c in latest]
    warns = []
    worst = con.execute("SELECT symbol, side, pnl FROM trades WHERE mode = 'paper_futures' AND status = 'closed' ORDER BY pnl ASC LIMIT 1").fetchone()
    if worst and book["closed"] >= 2 and book["pnl"] < 0 and book["pnl"] - worst[2] > 0:
        warns.append(f"One trade explains the futures loss: the {worst[0].split('/')[0]} {'short' if worst[1] == 'sell' else 'long'}, {money(worst[2])}. Without it the book is {money(book['pnl'] - worst[2])}.")
    stops = sum(1 for t in book["latest"] if t["exit"] == "stop_loss")
    if len(book["latest"]) >= 3 and stops * 2 >= len(book["latest"]):
        warns.append(f"Stop-loss ended {stops} of these {len(book['latest'])} trades.")
    warns.append("Paper fills have no slippage.")
    book["warnings"] = warns


def _t01(root: Path):
    p = root / T01
    if not p.is_file():
        raise FileNotFoundError("trades.db not found")
    con = sqlite3.connect(f"{p.resolve().as_uri()}?mode=ro", uri=True, timeout=3)
    try:
        v = _verdicts(root)
        spot, fut = _book(con, "paper", v.get("paper")), _book(con, "paper_futures", v.get("paper_futures"))
        _futures_extras(con, fut)
        return spot, fut
    finally:
        con.close()


def _rule(r: dict) -> str:
    if r["qty"] > 0:
        return f"holding, worth ${r['qty'] * r['price']:,.0f}"
    if r["cash"] == STAKE and r["paid"] == 0:
        return "cash, no trade yet"
    return f"in cash ${r['cash']:,.0f}"


def _t03(root: Path, now: float):
    d = root / T03
    state = json.loads((d / "state.json").read_text(encoding="utf-8"))
    coins = list(dict.fromkeys(k.split(":")[0] for k in state))
    rows = []
    for c in coins:
        h = state.get(f"{c}:HOLD")
        hold = None
        if h:
            value = round(h["cash"] + h["qty"] * h["price"], 2)
            hold = {"value": value, "pct": round((value / STAKE - 1) * 100, 1)}
        rows.append({"coin": c, "hold": hold, "sma50": _rule(state[f"{c}:SMA50"]) if f"{c}:SMA50" in state else "n/a", "mom28": _rule(state[f"{c}:MOM28"]) if f"{c}:MOM28" in state else "n/a"})
    diary = []
    try:
        diary = [json.loads(x) for x in (d / "diary.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    except (OSError, ValueError):
        pass
    first = min((x["day"] for x in diary if "day" in x), default=None)
    rule_trades = sum(1 for x in diary if x.get("rule") not in (None, "HOLD"))
    asof = datetime.fromtimestamp((d / "state.json").stat().st_mtime, timezone.utc)
    days = int((now - datetime.strptime(first, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp()) // 86400) if first else None
    note = f"As of {asof.day} {MON[asof.month - 1]}. " + ("No diary yet, so no rule has traded." if first is None else
        f"The filter rules have not traded once in {days} days." if rule_trades == 0 else f"The filter rules have traded {rule_trades} times since {first}.")
    btc = next((r for r in rows if r["coin"] == "BTC" and r["hold"]), None)
    since = min((x["day"] for x in diary if x.get("rule") == "HOLD" and x.get("asset", "BTC") == "BTC" and "day" in x), default=None)
    return {"rows": rows, "note": note}, ({"since": since, "pct": btc["hold"]["pct"]} if btc else None)


def snapshot(root, now: float) -> dict:
    root = Path(root)
    out = {"t01Spot": None, "t01Futures": None, "t03": None, "holdBtc": None, "errors": {}}
    try:
        out["t01Spot"], out["t01Futures"] = _t01(root)
    except (OSError, ValueError, sqlite3.Error, KeyError) as exc:
        out["errors"]["t01"] = f"{type(exc).__name__}: {exc}"
    try:
        out["t03"], out["holdBtc"] = _t03(root, now)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        out["errors"]["t03"] = f"{type(exc).__name__}: {exc}"
    return out
