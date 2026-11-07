"""Build, atomically write and read the `live.json` hot-state snapshot (schema 1)."""
from __future__ import annotations

import json
import os
import statistics
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

from . import features as f
from .state import MarketState, SymbolState

SNAPSHOT_PATH = Path(__file__).resolve().parents[3] / "data" / "market" / "live.json"
BOOK_LEVELS = 12
STALE_AFTER_MS = 5000


def _symbol_row(s: SymbolState, now_ms: int, btc_ret_1m: float | None) -> dict:
    bars = list(s.bars)  # features slice; a deque would not
    bids, asks = s.book["bids"], s.book["asks"]
    ms = f.mid_and_spread_bps(bids, asks)
    ret_1m = f.log_return(bars, 60)
    return {
        "ts_ms": s.last_msg_ms,
        "price": bars[-1].close if bars else None,
        "bid": bids[0][0] if bids else None,
        "ask": asks[0][0] if asks else None,
        "spread_bps": ms[1] if ms else None,
        "book": {
            "bids": [[p, q] for p, q in bids[:BOOK_LEVELS]],
            "asks": [[p, q] for p, q in asks[:BOOK_LEVELS]],
        },
        "imbalance_10": f.book_imbalance(bids, asks, 10),
        "taker_buy_ratio_10s": f.taker_buy_ratio(bars, 10),
        "ret_1s": f.log_return(bars, 1),
        "ret_10s": f.log_return(bars, 10),
        "ret_1m": ret_1m,
        "vol_1m": f.realized_vol(bars, 60),
        "volume_burst_z": f.volume_burst_z(bars),
        "rel_strength_vs_btc_1m": f.relative_strength(ret_1m, btc_ret_1m),
        "spread_bps_median_15m": statistics.median(s.spreads) if len(s.spreads) >= 60 else None,
        "stale_ms": None if s.last_msg_ms is None else now_ms - s.last_msg_ms,
    }


def build_snapshot(state: MarketState, now_ms: int) -> dict:
    btc = state.symbols.get("BTC/USDT")
    btc_ret = f.log_return(list(btc.bars), 60) if btc else None
    rows = {name: _symbol_row(s, now_ms, btc_ret) for name, s in state.symbols.items()}
    return {
        "schema": 1,
        "as_of": datetime.fromtimestamp(now_ms / 1000, tz=timezone.utc).isoformat(),
        "feed": {
            "state": state.feed_state,
            "since": state.feed_since,
            "symbols_live": sum(1 for r in rows.values() if r["stale_ms"] is not None and r["stale_ms"] <= STALE_AFTER_MS),
        },
        "symbols": rows,
    }


def write_snapshot(snapshot: dict, path: Path = SNAPSHOT_PATH) -> None:
    """Temp file in the same dir + os.replace (atomic, no fsync: this is hot state, rewritten each second).
    A reader holding the file open on Windows raises PermissionError; retry 5x at 20 ms, then give up
    quietly: the next second's write supersedes this one and readers treat the old as_of as stale."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    try:
        tmp.write_text(json.dumps(snapshot), encoding="utf-8")
        for attempt in range(5):
            try:
                os.replace(tmp, path)
                return
            except PermissionError:
                if attempt < 4:
                    time.sleep(0.02)
    finally:
        tmp.unlink(missing_ok=True)


def read_snapshot(path: Path = SNAPSHOT_PATH) -> dict | None:
    """The snapshot dict, or None if missing/corrupt/locked."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None
