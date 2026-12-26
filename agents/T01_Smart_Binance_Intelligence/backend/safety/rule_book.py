"""The rule book (docs/rules/) at T01's door: it can stop a NEW entry and it writes down what the rules said.

It can only restrict. It never opens a trade, never raises a size or a limit, never touches a stop, an exit or the
real-trading gate, and no rule file is read as an instruction: the limits below are code, with their rule's id.

- `refusal`: the safety rules (R06, R07, R11, R12, R13, R16). If they cannot be checked, the entry is refused. The one exception is
  R11 (no new trade around big news): without A006's calendar T01 trades on as it did before there was one, and says so in the log.
- `voices`: what A009's engine says about the coin now. Written into the diary of every trade. Only a rule that passed its
  exam (research/rules) may stop a trade that goes against it; the others are witnesses. A silent engine stops nothing.
"""
from __future__ import annotations

import json
import logging
import sys
from datetime import datetime, timedelta, timezone

from backend import config
from backend.data import database as db

log = logging.getLogger("safety.rule_book")
MAX_COST_R = 0.10        # R06: fees and spread, as a share of the money at risk
MIN_REWARD = 1.5         # R07
STREAK, STREAK_PAUSE = 3, timedelta(hours=1)  # R12: three losses in a row, an hour off
MAX_OPEN_RISK = 0.03     # R13: all open trades together
MAX_DRAWDOWN = 0.20      # R16: this far under the wallet's best, look for the mistake first
EPS = 1e-9
_told: set[str] = set()  # what was said about the calendar, so a broken file is one line in the log, not one per coin and scan


def _open_risk(mode: str) -> float:
    """USDT lost if every open stop is hit now; a stop already in profit risks nothing."""
    total = 0.0
    for t in db.get_open_trades(mode):
        long = t["side"] == "buy"
        if not t.get("stop_loss"):
            total += t["quantity"] * t["entry_price"] * config.STOP_LOSS_PCT  # no stop on record: count the flat one
        else:
            total += max(0.0, (t["entry_price"] - t["stop_loss"]) * (1 if long else -1)) * t["quantity"]
    return total


def _news(now: datetime) -> str | None:
    """R11: the quiet time around a release that was shown to move prices (A006, research/macro), or None."""
    try:
        cal = json.loads(config.MACRO_CALENDAR_PATH.read_text(encoding="utf-8"))
        if now - datetime.fromisoformat(cal["as_of"]) > timedelta(days=config.MACRO_MAX_AGE_DAYS):
            raise ValueError(f"last read {cal['as_of'][:10]}")
        for e in cal["events"]:
            if e["quiet"] and datetime.fromisoformat(e["quiet"][0]) <= now < datetime.fromisoformat(e["quiet"][1]):
                return f"R11: {e['title']} at {datetime.fromisoformat(e['at']):%H:%M} UTC, no new trade until {datetime.fromisoformat(e['quiet'][1]):%H:%M} UTC"
        _told.clear()
    except (OSError, ValueError, KeyError, TypeError) as exc:
        why = f"{type(exc).__name__}: {exc}"
        if why not in _told:
            _told.add(why)
            log.warning("R11 is not checked, no usable calendar from A006 (%s)", why)
    return None


def _check(mode: str, price: float, stop: float, target: float | None, cost_pct: float, risk_pct: float, now: datetime) -> str | None:
    risk = abs(price - stop)
    if not (price > 0 and risk > 0):
        return "R03: no stop, no trade"
    cost_r = cost_pct * price / risk
    if cost_r > MAX_COST_R + EPS:
        return f"R06: fees and spread are {cost_r:.2f} R, the limit is {MAX_COST_R:.2f} R"
    if target is not None and abs(target - price) / risk < MIN_REWARD - 1e-6:
        return f"R07: the target is only {abs(target - price) / risk:.2f} times the risk"
    if news := _news(now):
        return news
    last = db.get_closed_trades(mode, STREAK)
    if len(last) == STREAK and all((t["pnl"] or 0.0) < 0 for t in last):
        until = datetime.fromisoformat(last[0]["closed_at"]) + STREAK_PAUSE
        if now < until:
            return f"R12: {STREAK} losses in a row, pause until {until:%H:%M} UTC"
    curve = db.get_equity_curve(mode, 1)
    if curve:
        equity, best = curve[-1]["equity"], db.best_equity(mode)
        if equity <= best * (1 - MAX_DRAWDOWN):
            return f"R16: the wallet is {100 * (1 - equity / best):.0f} % under its best; find the mistake first"
        if equity <= 0 or _open_risk(mode) / equity + risk_pct > MAX_OPEN_RISK + EPS:
            return f"R13: open trades already risk about {100 * MAX_OPEN_RISK:.0f} % of the wallet"
    return None


def refusal(mode: str, price: float, stop: float, target: float | None, cost_pct: float, risk_pct: float,
            now: datetime | None = None) -> str | None:
    """Why the safety rules forbid this entry, or None. cost_pct = fees both ways plus spread, as a share of the price."""
    if not config.RULE_BOOK_ENABLED:
        return None
    try:
        return _check(mode, price, stop, target, cost_pct, risk_pct, now or datetime.now(timezone.utc))
    except Exception as exc:  # a new entry is never urgent: when in doubt, stay out
        log.warning("rule book check failed: %s", exc)
        return f"the safety rules could not be checked ({type(exc).__name__})"


def voices(candles: list, timeframe: str) -> dict | None:
    """{"up": [ids], "down": [ids], "passed_up": [...], "passed_down": [...]} from finished candles; None when the engine is silent."""
    if not config.RULE_BOOK_ENABLED:
        return None
    try:
        root = str(config.BASE_DIR.parents[1])
        if root not in sys.path:
            sys.path.append(root)  # at the end: nothing of T01 may be shadowed
        from agents.A009_Technical_Pattern_Intelligence.rulebook import engine
        rows = [r for r in engine.reading(candles, timeframe)["rules"] if r["side"] and r["kind"] != "note"]
    except Exception as exc:
        log.warning("rule book engine is silent: %s", exc)
        return None
    pick = lambda side, only=False: [r["id"] for r in rows if r["side"] == side and (r["verdict"] == "passed" or not only)]  # noqa: E731
    return {"up": pick(1), "down": pick(-1), "passed_up": pick(1, True), "passed_down": pick(-1, True)}


def against(said: dict | None, side: str) -> str | None:
    """The proven rules that speak against this side, or None."""
    ids = (said or {}).get("passed_down" if side == "buy" else "passed_up") or []
    return f"rules that passed their exam speak against it: {', '.join(ids)}" if ids else None
