"""Derived market events: entry-edge detectors with cooldown, plus the durable event log.

Detector maturity is `implemented`, not validated (config/a005.yaml; BURST's record is in the README),
so an event carries the numbers it was built from and claims nothing beyond them.
All time is injected; nothing here reads the wall clock for detector logic.
"""
from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

import yaml

EVENT_LOG_DIR = Path(__file__).resolve().parents[1] / "memory" / "event_log"
CONFIG_PATH = Path(__file__).resolve().parents[1] / "config" / "a005.yaml"
BUCKET_S = 300
JUMP_NEWS_MS = 12 * 3_600_000  # its measured sequel is the 24 h after it began: a laptop switched on later than half of that is too late
BURST_WINDOW_S = 300  # the history volume_burst_z is computed over


def load_config(path: Path = CONFIG_PATH) -> dict:
    with open(path, encoding="utf-8") as fh:
        cfg = yaml.safe_load(fh)
    if cfg["cooldown_s"] < BUCKET_S:    # event_id buckets time by BUCKET_S: two episodes would share an id
        raise ValueError(f"cooldown_s {cfg['cooldown_s']} is below the event-id bucket {BUCKET_S} s")
    return cfg


def event_id(symbol: str, kind: str, observed_at: datetime) -> str:
    """Stable per (symbol, kind, 300 s bucket) so a replayed detection de-duplicates downstream."""
    bucket = int(observed_at.timestamp()) // BUCKET_S * BUCKET_S
    return "evt_" + hashlib.sha1(f"{symbol}|{kind}|{bucket}".encode("utf-8")).hexdigest()[:16]


class EventDetector:
    """Fires on state ENTRY only; re-arms when the condition clears; one firing per
    (symbol, kind) per `cooldown_s`. An entry suppressed by cooldown still counts as that
    episode, so it does not fire later while the condition keeps holding."""

    def __init__(self, cooldown_s: int = 300, burst_z: float = 5.0, thin_multiple: float = 3.0,
                 min_samples: int = 300, min_spread_bps: float = 1.0):
        self.cooldown = timedelta(seconds=cooldown_s)
        self.burst_z = burst_z
        self.thin_multiple = thin_multiple
        self.min_samples = min_samples
        self.min_spread_bps = min_spread_bps
        self._active: dict[tuple[str, str], bool] = {}
        self._last_fired: dict[tuple[str, str], datetime] = {}
        self._jumps: dict[str, int] = {}  # symbol -> when the last reported jump of open interest began

    def _edge(self, symbol: str, kind: str, holds: bool, now: datetime) -> bool:
        key = (symbol, kind)
        was = self._active.get(key, False)
        self._active[key] = holds
        if not holds or was:
            return False
        last = self._last_fired.get(key)
        if last is not None and now - last < self.cooldown:
            return False
        self._last_fired[key] = now
        return True

    def detect(self, symbol: str, row: dict, now: datetime) -> list[dict]:
        out: list[dict] = []

        def emit(kind: str, measured: dict, observed_window_s: int | None) -> None:
            report = {"event_type": kind, "symbol": symbol, "observed_at": now.isoformat(),
                      "measured": measured, "event_id": event_id(symbol, kind, now)}
            if observed_window_s is not None:
                report["observed_window_s"] = observed_window_s
            out.append(report)

        z = row.get("volume_burst_z")
        if self._edge(symbol, "VOLUME_BURST", z is not None and z >= self.burst_z, now):
            inputs = ("volume_recent_mean", "volume_base_mean", "volume_base_sd")
            bars = row.get("bars_observed")
            emit("VOLUME_BURST", {"volume_burst_z": z, **{k: row[k] for k in inputs if row.get(k) is not None}},
                 None if bars is None else min(bars, BURST_WINDOW_S))

        spread, median = row.get("spread_bps"), row.get("spread_bps_median_15m")
        samples = row.get("spread_samples") or 0
        thin = (spread is not None and median is not None and median > 0  # median 0 = locked book
                and samples >= self.min_samples
                and spread >= self.thin_multiple * median
                and spread >= self.min_spread_bps)
        if self._edge(symbol, "LIQUIDITY_THIN", thin, now):
            emit("LIQUIDITY_THIN", {"spread_bps": spread, "spread_bps_median_15m": median,
                                    "spread_samples": samples}, samples)
        return out


    def crowding(self, symbol: str, reading: dict | None, now: datetime) -> list[dict]:
        """OPEN_INTEREST_JUMP: once per jump, within half a day of its beginning. The id holds the hour it began, so a restart repeats nothing."""
        oi = (reading or {}).get("oi_change") or {}
        began = oi.get("entered_ms")
        if began is None or now.timestamp() * 1000 - began > JUMP_NEWS_MS or self._jumps.get(symbol) == began:
            return []
        self._jumps[symbol] = began
        digest = hashlib.sha1(f"{symbol}|OPEN_INTEREST_JUMP|{began}".encode("utf-8")).hexdigest()[:16]
        return [{"event_type": "OPEN_INTEREST_JUMP", "symbol": symbol, "observed_at": now.isoformat(), "event_id": "evt_" + digest,
                 "measured": {"oi_change_24h_pct": oi["value"], "above_pct_of_own_30_days": oi["above_pct"], "samples": oi["samples"],
                              "began": datetime.fromtimestamp(began / 1000, timezone.utc).isoformat()}}]


def append_events(reports: list[dict], log_dir: Path = EVENT_LOG_DIR,
                  now: datetime | None = None) -> Path | None:
    """Write `reports` as one atomic JSON file (name sorts chronologically); None when empty."""
    if not reports:
        return None
    log_dir = Path(log_dir)
    log_dir.mkdir(parents=True, exist_ok=True)
    ts = (now or datetime.now(timezone.utc)).strftime("%Y%m%dT%H%M%S%f")
    seq = 0
    path = log_dir / f"{ts}-{seq:03d}-a005.json"
    while path.exists():
        seq += 1
        path = log_dir / f"{ts}-{seq:03d}-a005.json"
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(reports, indent=2, default=str), encoding="utf-8")
    os.replace(tmp, path)
    return path
