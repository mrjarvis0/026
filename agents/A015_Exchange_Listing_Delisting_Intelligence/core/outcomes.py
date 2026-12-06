"""What the price did after an event — A015's own evidence, and the only road to ``validated``.

One sample per (event type, exchange, asset, day). Returns are percentages from the candle at the event
time, also relative to BTC on the same exchange. Honest by construction: an event whose time is unknown is
not sampled, a missing candle is ``None`` (never 0), a network error leaves the horizon pending, and a
group with fewer than ``MIN_SAMPLES`` coins or ``MIN_OCCASIONS`` separate occasions is labelled insufficient. Nothing here promotes a detector.
"""
from __future__ import annotations

import json
import os
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from pathlib import Path
from statistics import median

OUTCOMES_FILE = Path(__file__).resolve().parents[1] / "memory" / "outcomes.json"
HORIZONS = {"1h": timedelta(hours=1), "24h": timedelta(hours=24), "7d": timedelta(days=7)}
MIN_SAMPLES = 10
MIN_OCCASIONS = 5                  # coins named in one announcement move together: not independent samples
MAX_WINDOW = timedelta(hours=2)    # a diff wider than this does not say when the change happened
MAX_PER_RUN = 60
_ANNOUNCED = {"DELISTING_ANNOUNCED", "LISTING_ANNOUNCED"}
_DIFF = {"NEW_LISTING", "DELISTING", "STATUS_CHANGE"}
_STATE = {"RISK_TAG_CHANGED", "WALLET_STATUS_CHANGED", "DELISTING_SCHEDULED"}

PriceFetch = Callable[[str, str, datetime], "float | None"]


def _time(value) -> datetime | None:
    try:
        parsed = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def _measurable(report: dict, kind: str) -> bool:
    if kind in _ANNOUNCED:
        return True
    if report.get("first_observation"):
        return False                        # already true when we first looked
    if kind == "STATUS_CHANGE" and report.get("status_from") == report.get("status_to"):
        return False
    if kind == "RISK_TAG_CHANGED":
        return bool(report.get("tags_added"))
    if kind == "WALLET_STATUS_CHANGED":
        return not (report.get("deposit_enabled") and report.get("withdraw_enabled"))
    return kind in _DIFF or kind in _STATE


def sample_of(report: dict) -> dict | None:
    kind, exchange, symbol = report.get("event_type"), report.get("exchange"), report.get("symbol")
    if not (kind and exchange and symbol) or not _measurable(report, kind):
        return None
    seen = _time(report.get("observed_at") or report.get("detected_at"))
    lag_s = 0
    if kind == "LISTING_ANNOUNCED":
        # a coin has no price before it opens: measure from the first tradable price, the second 5-minute candle
        at = _time(report.get("effective_at")) if report.get("effective_time_known") else None
        lag_s = 300
    elif kind in _ANNOUNCED:
        at = _time(report.get("announced_at"))
    else:
        previous = _time(report.get("old_snapshot_at"))
        at = seen if seen and previous and seen - previous <= MAX_WINDOW else None
    if at is None:
        return None
    base = report.get("base") or symbol.split("/")[0]
    quote = "USD" if exchange == "coinbase" else "USDT"
    sample = {"event_type": kind, "exchange": exchange, "base": base,
              "symbol": symbol if "/" in symbol and ":" not in symbol else f"{base}/{quote}",
              "at": at.isoformat(), "event_id": report.get("event_id")}
    if lag_s:
        sample["lag_s"] = lag_s
    return sample


def key_of(sample: dict) -> str:
    return f"{sample['event_type']}|{sample['exchange']}|{sample['base']}|{sample['at'][:10]}"


def load(path: Path | None = None) -> dict:
    try:
        data = json.loads(Path(path or OUTCOMES_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _save(data: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, indent=1), encoding="utf-8")
    os.replace(tmp, path)


def _pct(now_price: float, then_price: float) -> float:
    return round((now_price / then_price - 1) * 100, 2)


def _measure(sample: dict, due: list[str], fetch: PriceFetch) -> None:
    at = _time(sample["at"]) + timedelta(seconds=sample.get("lag_s", 0))
    exchange, symbol = sample["exchange"], sample["symbol"]
    btc = "BTC/USD" if symbol.endswith("/USD") else "BTC/USDT"
    anchor = fetch(exchange, symbol, at)
    btc_anchor = fetch(exchange, btc, at) if anchor else None
    for name in due:
        later = fetch(exchange, symbol, at + HORIZONS[name]) if anchor else None
        sample["returns"][name] = _pct(later, anchor) if later else None
        btc_later = fetch(exchange, btc, at + HORIZONS[name]) if later and btc_anchor else None
        if btc_later:
            sample["excess"][name] = round(sample["returns"][name] - _pct(btc_later, btc_anchor), 2)


def update(reports: list[dict], fetch: PriceFetch, *, now: datetime | None = None, path: Path | None = None,
           source: str = "live", limit: int = MAX_PER_RUN, volume=None) -> dict:
    """Add samples for new reports and fill every matured horizon. Returns {samples, measured, errors}."""
    now = now or datetime.now(timezone.utc)
    target = Path(path or OUTCOMES_FILE)
    data = load(target)
    for report in reports:
        sample = sample_of(report)
        if sample and key_of(sample) not in data:
            data[key_of(sample)] = {**sample, "source": source, "returns": {}, "excess": {}}
    measured = errors = 0
    if volume is not None:      # the day's trading before the event, once per sample (None = no such data)
        for sample in data.values():
            if "volume_prev_24h_usd" in sample or errors >= limit:
                continue
            try:
                sample["volume_prev_24h_usd"] = volume(sample["exchange"], sample["symbol"], _time(sample["at"]))
            except Exception:  # noqa: BLE001 - try again next run
                errors += 1
    for sample in sorted(data.values(), key=lambda s: (s.get("failures", 0), s.get("at", ""))):
        at = _time(sample.get("at"))
        start = at + timedelta(seconds=sample.get("lag_s", 0)) if at else None
        due = [n for n, h in HORIZONS.items() if start and start + h <= now and n not in sample["returns"]]
        if not due or measured + errors >= limit:
            continue
        trial = {**sample, "returns": dict(sample["returns"]), "excess": dict(sample["excess"])}
        try:
            _measure(trial, due, fetch)
        except Exception:  # noqa: BLE001 - try again next run, behind the samples that have not failed
            sample["failures"] = sample.get("failures", 0) + 1
            errors += 1
            continue
        sample.update(returns=trial["returns"], excess=trial["excess"])
        measured += 1
    _save(data, target)
    return {"samples": len(data), "measured": measured, "errors": errors}


def summarise(data: dict) -> list[dict]:
    groups: dict[tuple, list[dict]] = {}
    for sample in data.values():
        groups.setdefault((sample["event_type"], sample["exchange"], sample.get("source", "live")), []).append(sample)
    rows = []
    for (kind, exchange, source), samples in sorted(groups.items()):
        for horizon in HORIZONS:
            tried = [s for s in samples if horizon in s["returns"]]
            values = [s["returns"][horizon] for s in tried if s["returns"][horizon] is not None]
            if not tried:
                continue
            excess = [s["excess"][horizon] for s in tried if horizon in s["excess"]]
            rows.append({
                "event_type": kind, "exchange": exchange, "source": source, "horizon": horizon, "n": len(values),
                "occasions": len({s.get("at", "")[:16] for s in tried if s["returns"][horizon] is not None}),
                "unavailable": len(tried) - len(values),
                "median_pct": round(median(values), 2) if values else None,
                "median_excess_pct": round(median(excess), 2) if excess else None,
                "down_share": round(sum(v < 0 for v in values) / len(values), 2) if values else None,
                "sufficient": False})
            rows[-1]["sufficient"] = rows[-1]["n"] >= MIN_SAMPLES and rows[-1]["occasions"] >= MIN_OCCASIONS
    return rows
