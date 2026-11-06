"""T01 -> event bus relay (Task 11; same shape as the A015 / A005 relays).

T01 stays bus-unaware. Its paper/real engines write every trade to ``trades.db``; this relay reads that
file READ-ONLY (stdlib sqlite3, fixed SQL — it imports nothing from T01, whose ``backend`` package name
collides with other agents) and turns each trade into validated envelopes:

* ``t01.decision.entry`` when a trade opens, ``t01.decision.exit`` when it closes. A decision RECORD, not
  a trigger: real-mode trades are published too (the mode is in the data).
* Idempotent by ``event_id`` (``make_event_id("t01", mode, id, opened_at, kind)`` — ``opened_at`` because ids restart at 1 in a recreated
  ``trades.db``); the cursors in
  ``store.set_state("t01", ...)`` only avoid rescanning, so a lost cursor makes duplicates, not facts.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from bootstrap.relays.a015 import RelayResult
from orchestrator.event_bus.envelope import ContractError, make_event_id
from orchestrator.event_bus.store import EventStore

_ROOT = Path(__file__).resolve().parents[2]
DB_PATH = _ROOT / "agents" / "T01_Smart_Binance_Intelligence" / "data" / "trades.db"

ENTRY, EXIT = "t01.decision.entry", "t01.decision.exit"
__all__ = ["ENTRY", "EXIT", "RelayResult", "to_envelopes", "relay_once"]

# ponytail: cursors compare with `>`: a row stamped with the exact same ISO string as one already relayed, or
# committed late with an earlier stamp, is skipped. Ids are idempotent, so `>=` is the upgrade path (cost: one
# duplicate per run).
_SQL = ("SELECT id, mode, symbol, side, entry_price, exit_price, quantity, stop_loss, take_profit, status, pnl,"
        " pnl_pct, entry_reason, exit_reason, entry_factor, entry_regime, entry_adx, entry_context,"
        " opened_at, closed_at FROM trades"
        " WHERE opened_at > :last_opened OR (status = 'closed' AND closed_at > :last_closed)"
        " ORDER BY opened_at, id")


def _clean(data: dict) -> dict:
    return {k: v for k, v in data.items() if v is not None}      # absent, never invented


def _context(raw) -> dict | None:
    try:
        ctx = json.loads(raw) if raw else None
    except (TypeError, ValueError):
        return None
    return ctx if isinstance(ctx, dict) else None


def _envelope(row: dict, kind: str, observed_at: str, data: dict, retrieved_at: str) -> dict:
    event_id = make_event_id("t01", row["mode"], str(row["id"]), row["opened_at"], kind)
    return {
        "event_id": event_id,
        "type": ENTRY if kind == "entry" else EXIT,
        "schema_version": 1,
        "source": "T01",
        "subject": f"trade:{row['symbol']}",
        "event_time": None,
        "event_window": None,
        "observed_at": observed_at,
        "known_at": None,
        "trace_id": "trc_" + event_id[4:],
        "causation_id": None,
        "detector": None,
        "confidence": None,
        "coverage": {"complete": True, "as_of": observed_at, "lag_s": None,
                     "note": "recorded by T01 at fill time"},
        "evidence": [{"source": "T01.trades.db", "locator": f"trade:{row['id']}", "retrieved_at": retrieved_at}],
        "untrusted": False,                                  # T01's own record, not external text
        "data": _clean(data),
    }


def to_envelopes(row: dict, *, retrieved_at: str | None = None) -> list[dict]:
    """Pure mapping of one ``trades`` row: an open trade gives [entry], a closed one [entry, exit]."""
    retrieved_at = retrieved_at or datetime.now(timezone.utc).isoformat()
    base = {"trade_id": row["id"], "symbol": row["symbol"], "mode": row["mode"], "side": row["side"]}
    out = [_envelope(row, "entry", row["opened_at"], {
        **base, "price": row["entry_price"], "quantity": row["quantity"], "stop_loss": row["stop_loss"],
        "take_profit": row["take_profit"], "reason": row["entry_reason"] or None,
        "factor": row["entry_factor"], "regime": row["entry_regime"], "adx": row["entry_adx"],
        "context": _context(row.get("entry_context"))}, retrieved_at)]
    if row["status"] == "closed" and row["closed_at"] and row["exit_price"] is not None:
        out.append(_envelope(row, "exit", row["closed_at"], {
            **base, "price": row["exit_price"], "exit_price": row["exit_price"], "reason": row["exit_reason"] or None,
            "pnl": row["pnl"], "pnl_pct": row["pnl_pct"]}, retrieved_at))
    return out


def _read_rows(db_path: Path, last_opened: str, last_closed: str) -> tuple[list[dict], str | None]:
    """(rows newer than the cursors, error). An absent file or a lock/busy condition is quiet — empty rows, no
    error, retried next run. Anything else (no such column/table, corrupt file) is an error to surface:
    schema drift must never look like "no trades"."""
    if not db_path.exists():
        return [], None
    con = None
    try:
        con = sqlite3.connect(f"{db_path.resolve().as_uri()}?mode=ro", uri=True, timeout=5)
        con.row_factory = sqlite3.Row
        return [dict(r) for r in con.execute(_SQL, {"last_opened": last_opened, "last_closed": last_closed})], None
    except sqlite3.DatabaseError as exc:      # OperationalError is a subclass
        if any(word in str(exc).lower() for word in ("locked", "busy")):
            return [], None
        return [], f"t01 trades.db unreadable: {exc}"
    finally:
        if con is not None:
            con.close()


def relay_once(store: EventStore, *, db_path: Path | None = None) -> RelayResult:
    result = RelayResult()
    last_opened = store.get_state("t01", "last_opened", "") or ""
    last_closed = store.get_state("t01", "last_closed", "") or ""
    rows, error = _read_rows(Path(db_path or DB_PATH), last_opened, last_closed)
    if error:
        result.rejected.append(error)       # cursors untouched: retried once T01's schema/file is readable
    if not rows:
        return result
    retrieved_at = store.now().isoformat()
    envelopes, systemic = [], False
    new_opened, new_closed = last_opened, last_closed
    for row in rows:
        try:
            wanted = [e for e in to_envelopes(row, retrieved_at=retrieved_at)
                      if (e["type"] == ENTRY and row["opened_at"] > last_opened)
                      or (e["type"] == EXIT and row["closed_at"] > last_closed)]
            for envelope in wanted:
                store.validate(envelope)
        except ContractError as exc:    # the contract, not this trade: every trade would fail
            result.rejected.append(f"trade:{row['id']}: {exc}")
            systemic = True
            continue
        except Exception as exc:        # one malformed row must never wedge the relay
            result.rejected.append(f"trade:{row['id']}: {type(exc).__name__}: {exc}")
            continue
        envelopes += wanted
        if any(e["type"] == ENTRY for e in wanted):
            new_opened = max(new_opened, row["opened_at"])
        if any(e["type"] == EXIT for e in wanted):
            new_closed = max(new_closed, row["closed_at"])
    for _, duplicate in store.publish_many(envelopes):          # one transaction
        result.duplicates += duplicate
        result.published += not duplicate
    if not systemic:    # leave the cursors so the trades are re-read once the contract is fixed
        store.set_state("t01", "last_opened", new_opened)
        store.set_state("t01", "last_closed", new_closed)
    return result
