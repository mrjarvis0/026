"""What is coming and what just happened, on every exchange A015 reads. Built from saved state and the
event log; nothing is fetched. An empty section means "nothing in what was read", so the caller shows
which sources failed (see ``poll_status``)."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

_MEMORY = Path(__file__).resolve().parents[1] / "memory"
_STATE_WHAT = {"schedule": "delisting", "listing_schedule": "listing opens"}
_WHAT = {
    "NEW_LISTING": "listed", "DELISTING": "delisted", "STATUS_CHANGE": "halted", "PAIR_CHANGE": "pair change",
    "DELISTING_ANNOUNCED": "delisting announced", "LISTING_ANNOUNCED": "listing announced",
    "DELISTING_SCHEDULED": "delisting scheduled", "LISTING_SCHEDULED": "listing scheduled",
    "RISK_TAG_CHANGED": "risk tag", "WALLET_STATUS_CHANGED": "wallet", "MAINTENANCE": "maintenance",
    "DERIVATIVE_LISTING": "futures listed", "DERIVATIVE_DELISTING": "futures delisted",
}


def _read(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _time(value) -> datetime | None:
    try:
        parsed = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def _detail(report: dict) -> str:
    kind = report.get("event_type")
    if kind == "WALLET_STATUS_CHANGED":
        return (f"deposit {'on' if report.get('deposit_enabled') else 'off'}, "
                f"withdraw {'on' if report.get('withdraw_enabled') else 'off'}")
    if kind == "RISK_TAG_CHANGED":
        return " ".join([f"+{t}" for t in report.get("tags_added", [])]
                        + [f"-{t}" for t in report.get("tags_removed", [])])
    if kind == "STATUS_CHANGE":
        return f"{report.get('status_from')} -> {report.get('status_to')}"
    if kind == "MAINTENANCE":
        return f"{report.get('status')}"
    return report.get("effective_at") or report.get("url") or ""


def _row(at: datetime, exchange: str, what: str, subject: str, detail: str = "", time_known: bool = True) -> dict:
    return {"at": at.isoformat(), "exchange": exchange, "what": what, "subject": subject, "detail": detail,
            "time_known": time_known}


def build(*, memory: Path | None = None, now: datetime | None = None, days: float = 7,
          exchange: str | None = None, coin: str | None = None, coins: set[str] | None = None) -> dict:
    """{ongoing: [...], upcoming: [...soonest first], recent: [...newest first]}"""
    memory, now = memory or _MEMORY, now or datetime.now(timezone.utc)
    upcoming: dict[tuple, dict] = {}
    recent: list[dict] = []
    ongoing: list[dict] = []

    def ahead(at: datetime, ex: str, what: str, subject: str, detail: str = "", time_known: bool = True) -> None:
        # one row per market and day; a source that states the hour wins over one that gives only the date
        key = (ex, what, subject, at.date())
        if key not in upcoming or (time_known and not upcoming[key]["time_known"]):
            upcoming[key] = _row(at, ex, what, subject, detail, time_known)

    for path in sorted((memory / "state").glob("watch.*.json")):
        _, kind, ex = path.name.removesuffix(".json").split(".")
        state = (_read(path) or {}).get("state") or {}
        if kind in _STATE_WHAT:
            for symbol, at in state.items():
                when = _time(at)
                if when and when > now:
                    ahead(when, ex, _STATE_WHAT[kind], symbol)
        elif kind == "maintenance":
            for item in state.values():
                starts, ends = _time(item.get("starts_at")), _time(item.get("ends_at"))
                if starts and (ends or starts) > now:
                    if starts <= now:
                        ongoing.append(_row(starts, ex, "maintenance", item.get("title") or "?",
                                            f"till {ends:%m-%d %H:%M}" if ends else ""))
                    else:
                        ahead(starts, ex, "maintenance", item.get("title") or "?", item.get("status") or "")

    for path in sorted((memory / "event_log").glob("*.json")):
        for report in _read(path) or []:
            kind, ex = report.get("event_type"), report.get("exchange")
            subject = report.get("title") if kind == "MAINTENANCE" else report.get("symbol")
            if kind not in _WHAT or not ex or not subject:
                continue
            effective = _time(report.get("effective_at"))
            known = report.get("effective_time_known") is not False
            # a date without a time stays ahead until that whole day is over
            if (kind in ("DELISTING_ANNOUNCED", "LISTING_ANNOUNCED") and effective
                    and effective + (timedelta() if known else timedelta(days=1)) > now):
                ahead(effective, ex, "delisting" if kind.startswith("DELIST") else "listing opens", subject,
                      "announced", known)
            seen = _time(report.get("announced_at") or report.get("observed_at") or report.get("detected_at"))
            if seen and now - timedelta(days=days) <= seen <= now and not report.get("first_observation"):
                recent.append(_row(seen, ex, _WHAT[kind], subject, _detail(report)))

    def keep(row: dict) -> bool:
        base = row["subject"].split("/")[0].upper()
        if coins is not None:       # "mine": exchange-wide maintenance only where T01 trades
            if row["what"] == "maintenance":
                return row["exchange"] == "binance"
            return base in coins and (not exchange or row["exchange"] == exchange)
        return (not exchange or row["exchange"] == exchange) and (not coin or base == coin.upper())

    return {"ongoing": sorted(filter(keep, ongoing), key=lambda r: r["at"]),
            "upcoming": sorted(filter(keep, upcoming.values()), key=lambda r: (r["at"], r["exchange"], r["subject"])),
            "recent": sorted(filter(keep, recent), key=lambda r: r["at"], reverse=True)}
