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
from .depth import STALE_MS as PROFILE_STALE_MS
from .meter import STALE_MS as METER_STALE_MS
from .state import FLOW_WINDOW_S, LIGHT_GAP_MS, LightState, MarketState, SymbolState

SNAPSHOT_PATH = Path(__file__).resolve().parents[3] / "data" / "market" / "live.json"
BOOK_LEVELS = 12
STALE_AFTER_MS = 5000


def _age(now_ms: int, at_ms: int | None) -> int | None:
    return None if at_ms is None else now_ms - at_ms


def _fresh(age_ms: int | None) -> bool:
    return age_ms is not None and age_ms <= STALE_AFTER_MS


def _flow(s: SymbolState, now_ms: int) -> dict | None:
    """Aggressive buying minus selling, over only what was seen without a missed trade."""
    if s.flow_since_ms is None or not _fresh(_age(now_ms, s.last_msg_ms)):
        return None
    observed = min((now_ms - s.flow_since_ms) // 1000, FLOW_WINDOW_S)
    now_sec = now_ms // 1000

    def delta(seconds: int) -> float:
        return round(sum(v for sec, v in s.flow if sec > now_sec - seconds), 2)

    return {
        "observed_s": observed,
        "cvd_usd": delta(FLOW_WINDOW_S),  # cumulative over `observed_s`
        "delta_1m_usd": delta(60) if observed >= 60 else None,
        "delta_5m_usd": delta(300) if observed >= 300 else None,
        "large_trades": list(reversed(s.large_trades)),
    }


def _profile(s: SymbolState, now_ms: int) -> dict | None:
    age = _age(now_ms, s.profile_ms)
    return None if age is None or age > PROFILE_STALE_MS else {**s.profile, "age_ms": age}


def _symbol_row(s: SymbolState, now_ms: int, btc_ret_1m: float | None) -> dict:
    """Values from a stale stream are unknown (None / empty), never the last ones seen."""
    kline_age, depth_age = _age(now_ms, s.last_kline_ms), _age(now_ms, s.last_depth_ms)
    bars = list(s.bars) if _fresh(kline_age) else []  # features slice; a deque would not
    bids, asks = (s.book["bids"], s.book["asks"]) if _fresh(depth_age) else ([], [])
    ms = f.mid_and_spread_bps(bids, asks)
    ret_1m = f.log_return(bars, 60)
    z, vol_recent, vol_mean, vol_sd = f.volume_stats(bars) or (None, None, None, None)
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
        "volume_burst_z": z,
        "volume_recent_mean": vol_recent,
        "volume_base_mean": vol_mean,
        "volume_base_sd": vol_sd,
        "bars_observed": len(bars),  # contiguous seconds behind the bar-based values
        "flow": _flow(s, now_ms),
        "depth_profile": _profile(s, now_ms),
        "turbulence": s.meter if s.meter and now_ms - s.meter["as_of_ms"] <= METER_STALE_MS else None,
        "spread_samples": len(s.spreads) if bids else 0,
        "rel_strength_vs_btc_1m": f.relative_strength(ret_1m, btc_ret_1m),
        "spread_bps_median_15m": statistics.median(s.spreads) if bids and len(s.spreads) >= 60 else None,
        "stale_ms": _age(now_ms, s.last_msg_ms),
        "kline_age_ms": kline_age,
        "depth_age_ms": depth_age,
    }


def _light_row(s: LightState, now_ms: int, connected: bool) -> dict:
    """Price and which way it is going (measured change, not a forecast). Unknown while the feed is
    down or after a silence too long to read as "unchanged"."""
    age = _age(now_ms, s.last_msg_ms)
    live = connected and age is not None and age <= LIGHT_GAP_MS
    price = s.price if live else None
    change_24h = change_1m = direction = None
    if price is not None:
        if s.open_24h:
            change_24h = round((price / s.open_24h - 1) * 100, 4)
        # the price that was current a minute ago = the last update at or before then
        past = next((p for ms, p in reversed(s.samples) if ms <= now_ms - 60_000), None)
        if past:
            change_1m = round((price / past - 1) * 100, 4)
            direction = "up" if change_1m > 0 else "down" if change_1m < 0 else "flat"
    return {
        "price": price,
        "change_1m_pct": change_1m,
        "change_24h_pct": change_24h,
        "direction": direction,
        "high_24h": s.high_24h if live else None,
        "low_24h": s.low_24h if live else None,
        "quote_volume_24h": s.quote_volume_24h if live else None,
        "age_ms": age,
    }


def _overview(light: dict[str, dict]) -> dict:
    """The Top-N as a whole, counted only over coins whose price is known."""
    day = {s: r["change_24h_pct"] for s, r in light.items() if r["change_24h_pct"] is not None}
    btc = day.get("BTC/USDT")
    ranked = sorted(day.items(), key=lambda x: -x[1])

    def listed(items):
        return [{"symbol": s, "change_24h_pct": c} for s, c in items[:5]]

    return {
        "coins": len(light),
        "priced": sum(r["price"] is not None for r in light.values()),
        **{f"{d}_1m": sum(r["direction"] == d for r in light.values()) for d in ("up", "down", "flat")},
        "median_change_24h_pct": round(statistics.median(day.values()), 4) if day else None,
        "btc_change_24h_pct": btc,
        "beating_btc_24h": None if btc is None else sum(c > btc for c in day.values()),
        "top_gainers_24h": listed([x for x in ranked if x[1] > 0]),
        "top_losers_24h": listed([x for x in reversed(ranked) if x[1] < 0]),
    }


def build_snapshot(state: MarketState, now_ms: int) -> dict:
    btc = state.symbols.get("BTC/USDT")
    btc_ret = f.log_return(list(btc.bars), 60) if btc and _fresh(_age(now_ms, btc.last_kline_ms)) else None
    rows = {name: _symbol_row(s, now_ms, btc_ret) for name, s in state.symbols.items()}
    light = {name: _light_row(s, now_ms, state.feed_state == "live") for name, s in state.light.items()}
    return {
        "schema": 1,
        "as_of": datetime.fromtimestamp(now_ms / 1000, tz=timezone.utc).isoformat(),
        "feed": {
            "state": state.feed_state,
            "since": state.feed_since,
            "symbols_live": sum(1 for r in rows.values() if _fresh(r["stale_ms"])),
        },
        "symbols": rows,
        "light": light,
        "overview": _overview(light),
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
