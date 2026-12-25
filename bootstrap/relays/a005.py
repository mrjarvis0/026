"""A005 -> event bus relay (Task 7; same shape as the A015 relay).

A005 stays bus-unaware: its daemon writes ``data/market/live.json`` (hot state, overwritten) and
``memory/event_log/*.json`` (a list of derived-event reports per file). This relay turns the reports into
validated envelopes (idempotent by ``event_id``, so a restart that re-detects the same 300 s bucket is a
duplicate, not a second fact) and records the feed's health as source ``A005:feed`` — the coverage proof
for "no burst happened". It reads A005's files with plain ``json``; it imports nothing from A005.
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from bootstrap.relays.a015 import RelayResult
from orchestrator.event_bus.envelope import ContractError, EnvelopeError
from orchestrator.event_bus.store import EventStore

_ROOT = Path(__file__).resolve().parents[2]
_AGENT_DIR = _ROOT / "agents" / "A005_Market_Data_Intelligence"
EVENT_LOG_DIR = _AGENT_DIR / "memory" / "event_log"
SNAPSHOT_PATH = _ROOT / "data" / "market" / "live.json"
MANIFEST_PATH = _AGENT_DIR / "agent.yaml"

SOURCE = "A005:feed"
FUTURE_TOLERANCE_S = 5.0   # same rule as A005's own snapshot staleness
FRESH_S = 10.0          # a live feed rewrites live.json every second; 10 s old is a stall
# VOLATILITY_BURST was the old name of VOLUME_BURST: files written before the rename keep their type
EVENT_TYPES = {"VOLUME_BURST": "a005.market.volume_burst", "VOLATILITY_BURST": "a005.market.volatility_burst",
               "LIQUIDITY_THIN": "a005.market.liquidity_thin", "OPEN_INTEREST_JUMP": "a005.market.open_interest_jump"}
DETECTOR_IDS = {"VOLUME_BURST": "DET-MKT-BURST-01", "VOLATILITY_BURST": "DET-MKT-BURST-01",
                "LIQUIDITY_THIN": "DET-MKT-THIN-01", "OPEN_INTEREST_JUMP": "DET-MKT-OIJUMP-01"}
FULL_WINDOW_S = 300     # seconds of unbroken data the two live-feed detectors need
JUMP_SAMPLES = 220      # of the 2-hourly list behind a jump of open interest: 20 days

__all__ = ["EVENT_TYPES", "RelayResult", "to_envelope", "manifest_detector_maturity", "relay_once"]


def _need(report: dict, key: str):
    if report.get(key) is None:
        raise EnvelopeError(f"report missing {key!r}")
    return report[key]


def to_envelope(report: dict, detector_maturity: dict[str, str]) -> dict:
    """Pure mapping of one A005 report to an envelope. Never invents a value."""
    kind = report.get("event_type")
    if kind not in EVENT_TYPES:
        raise EnvelopeError(f"unknown A005 event_type {kind!r}")
    event_id, symbol = _need(report, "event_id"), _need(report, "symbol")
    measured, observed_at = _need(report, "measured"), _need(report, "observed_at")
    detector_id = DETECTOR_IDS[kind]
    data = {"symbol": symbol, "measured": measured}
    window = report.get("observed_window_s")             # only if A005 states it
    if window is not None:
        data["observed_window_s"] = window
    complete = isinstance(window, int) and window >= FULL_WINDOW_S
    note, source = "live 1 s feed" if window is not None else "observed window not recorded", "binance.ws:kline_1s+depth20"
    if kind == "OPEN_INTEREST_JUMP":
        complete = isinstance(measured, dict) and (measured.get("samples") or 0) >= JUMP_SAMPLES
        note, source = "Binance's 30-day list, one value every 2 h", "binance.rest:openInterestHist"
    return {
        "event_id": event_id,
        "type": EVENT_TYPES[kind],
        "schema_version": 1,
        "source": "A005",
        "subject": f"market:binance:{symbol}",
        "event_time": None,
        "event_window": None,
        "observed_at": observed_at,
        "known_at": None,
        "trace_id": "trc_" + event_id[4:],
        "causation_id": None,
        "detector": {"id": detector_id, "maturity": detector_maturity.get(detector_id, "implemented"),
                     "ceiling": None},
        "confidence": None,                                # unmeasured thresholds: cannot be determined
        "coverage": {"complete": complete, "as_of": observed_at, "lag_s": None,
                     "note": note},
        "evidence": [{"source": source, "locator": f"symbol:{symbol}",
                      "retrieved_at": observed_at}],
        "untrusted": True,                                 # the symbol string comes from the exchange
        "data": data,
    }


def manifest_detector_maturity() -> dict[str, str]:
    import yaml
    manifest = yaml.safe_load(MANIFEST_PATH.read_text(encoding="utf-8")) or {}
    return {d["id"]: d["maturity"] for d in (manifest.get("evidence") or {}).get("detectors") or []}


def _read_snapshot(path: Path) -> dict | None:
    try:
        snap = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return snap if isinstance(snap, dict) else None


def _record_feed_health(store: EventStore, result: RelayResult, snapshot_path) -> None:
    now = store.now()
    snap = _read_snapshot(Path(snapshot_path or SNAPSHOT_PATH))
    as_of = None
    try:
        as_of = datetime.fromisoformat(snap["as_of"])
        if as_of.tzinfo is None:
            as_of = None
    except (TypeError, KeyError, ValueError):
        pass
    if snap is None:
        ok, detail = False, "no snapshot"
    elif as_of is None:
        ok, detail = False, "snapshot has no valid as_of"
    else:
        age = (now - as_of).total_seconds()
        if age < -FUTURE_TOLERANCE_S:    # skewed daemon clock: not healthy, and never stored as last_ok_at
            as_of = None
        state = (snap.get("feed") or {}).get("state") if isinstance(snap.get("feed"), dict) else None
        if as_of is None:
            ok, detail = False, f"snapshot {-age:.0f} s in the future"
        elif state != "live":
            ok, detail = False, f"feed {state or 'state unknown'}"
        elif age >= FRESH_S:
            ok, detail = False, f"snapshot {age:.0f} s old"
        else:
            ok, detail = True, f"live, snapshot {age:.0f} s old"
    store.record_health(SOURCE, ok=ok, detail=detail, at=as_of or now)
    result.health_updated += 1


def relay_once(store: EventStore, *, event_log_dir=None, snapshot_path=None,
               detector_maturity: dict[str, str] | None = None) -> RelayResult:
    result = RelayResult()
    maturity = detector_maturity if detector_maturity is not None else manifest_detector_maturity()
    _record_feed_health(store, result, snapshot_path)          # health first: cheap, and the coverage proof

    log_dir = Path(event_log_dir or EVENT_LOG_DIR)
    last = store.get_state("a005", "last_file", "") or ""
    files = sorted(p for p in log_dir.glob("*.json") if p.name > last) if log_dir.is_dir() else []
    for path in files:
        result.files += 1
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as exc:      # transient (e.g. an antivirus lock): retry next run, keep the order
            result.rejected.append(f"{path.name}: unreadable, will retry ({exc})")
            break
        try:
            reports = json.loads(text)
            if not isinstance(reports, list):
                raise ValueError("not a list of reports")
        except ValueError as exc:   # corrupt content never gets better: record it and move on
            result.rejected.append(f"{path.name}: corrupt ({exc})")
            store.set_state("a005", "last_file", path.name)
            continue
        envelopes, systemic = [], False
        for index, rep in enumerate(reports):
            try:
                envelope = to_envelope(rep, maturity)
                store.validate(envelope)
            except ContractError as exc:    # the contract, not this report: every report would fail
                result.rejected.append(f"{path.name}[{index}]: {exc}")
                systemic = True
                continue
            except Exception as exc:        # one malformed report must never wedge the relay
                result.rejected.append(f"{path.name}[{index}]: {type(exc).__name__}: {exc}")
                continue
            envelopes.append(envelope)
        for _, duplicate in store.publish_many(envelopes):      # one transaction per file
            result.duplicates += duplicate
            result.published += not duplicate
        if systemic:    # leave the mark so the file is re-read once the contract is fixed
            break
        store.set_state("a005", "last_file", path.name)
    return result
