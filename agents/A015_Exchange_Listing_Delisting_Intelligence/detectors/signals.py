"""Early-warning detectors over watched state. Each: ``(exchange, old | None, new, now) -> reports``.

All facts, no price annotation: what an exchange announced, scheduled, tagged or switched off.
"""
from __future__ import annotations

from datetime import datetime

from ..core.report import base_report
from ..tools.text_feeds import announcements as feeds

_ANNOUNCED = {"listing": "LISTING_ANNOUNCED", "delisting": "DELISTING_ANNOUNCED"}


def _future(iso: str | None, now: datetime) -> bool:
    return bool(iso) and datetime.fromisoformat(iso) > now


def _report(event_type: str, exchange: str, symbol: str, detected_via: str, **fields) -> dict:
    report = base_report(event_type, exchange, symbol)
    report.update(detected_via=detected_via, **fields)
    return report


def announcements(exchange: str, old: dict | None, new: dict, now: datetime, enrich=None,
                  evidence=None) -> list[dict]:
    """One report per asset or pair in each unseen announcement. On the baseline run only announcements
    whose effective time is still ahead are reported (they are current facts), marked as such."""
    reports = []
    for key, item in list(new.items()):
        if old is not None and key in old:
            continue
        if enrich and feeds.parse(item["title"])["spot"]:
            try:
                item = enrich(item)
            except Exception as exc:  # noqa: BLE001 - one unreadable article must not block every other notice
                if getattr(exc, "code", None) in (418, 429):
                    raise           # rate limited: fail the whole source, remember nothing, try again later
                del new[key]        # not remembered: read again next run (``new`` becomes the saved state)
                continue
        parsed = feeds.parse(item["title"], item.get("body", ""))
        if old is None and not _future(parsed["effective_at"], now):
            continue
        for scope, symbols in (("asset", parsed["tokens"]), ("pair", parsed["pairs"])):
            for symbol in symbols:
                reports.append(_report(
                    _ANNOUNCED[item["kind"]], exchange, symbol, "announcement-text",
                    base=symbol.split("/")[0], scope=scope, title=item["title"], url=item.get("url"),
                    announced_at=item.get("announced_at"), effective_at=parsed["effective_at"],
                    effective_time_known=parsed["effective_time_known"],
                    stated_reason=parsed["reason"], first_observation=old is None,
                    id_basis=f"ann|{exchange}|{item['id']}"))
                if evidence and (own := evidence(_ANNOUNCED[item["kind"]], exchange)):
                    reports[-1]["own_evidence"] = own
    return reports


def schedule(exchange: str, old: dict | None, new: dict, now: datetime) -> list[dict]:
    """The exchange's own market record carries a future removal time."""
    return [_report("DELISTING_SCHEDULED", exchange, symbol, "exchange-schedule-field", effective_at=at,
                    first_observation=old is None, id_basis=f"sched|{exchange}|{at}")
            for symbol, at in new.items()
            if _future(at, now) and (old is None or old.get(symbol) != at)]


def risk_tag(exchange: str, old: dict | None, new: dict, now: datetime) -> list[dict]:
    if old is None:
        return []
    reports = []
    for asset, tags in new.items():
        before, after = set(old.get(asset) or []), set(tags)
        if asset in old and before != after:
            reports.append(_report("RISK_TAG_CHANGED", exchange, asset, "exchange-risk-tag",
                                   tags_added=sorted(after - before), tags_removed=sorted(before - after)))
    return reports


def wallet(exchange: str, old: dict | None, new: dict, now: datetime) -> list[dict]:
    """Deposit/withdrawal switched on or off. A coin that vanished from the list is not claimed."""
    if old is None:
        return []
    return [_report("WALLET_STATUS_CHANGED", exchange, asset, "exchange-wallet-status",
                    deposit_enabled=status["deposit"], withdraw_enabled=status["withdraw"], previous=old[asset])
            for asset, status in new.items() if asset in old and old[asset] != status]


def listing_schedule(exchange: str, old: dict | None, new: dict, now: datetime) -> list[dict]:
    """The exchange's own market record says trading opens in the future."""
    return [_report("LISTING_SCHEDULED", exchange, symbol, "exchange-schedule-field", effective_at=at,
                    first_observation=old is None, id_basis=f"open|{exchange}|{at}")
            for symbol, at in new.items()
            if _future(at, now) and (old is None or old.get(symbol) != at)]


def maintenance(exchange: str, old: dict | None, new: dict, now: datetime) -> list[dict]:
    """A maintenance window appears or changes status. On the first read, only ones not yet over."""
    reports = []
    for key, item in new.items():
        before = (old or {}).get(key)
        if before and before.get("status") == item["status"]:
            continue
        end = item.get("ends_at") or item.get("starts_at")
        if old is None and end and not _future(end, now):
            continue
        reports.append(_report("MAINTENANCE", exchange, key, "exchange-status-page", title=item["title"],
                               starts_at=item.get("starts_at"), ends_at=item.get("ends_at"), status=item["status"],
                               first_observation=old is None,
                               id_basis=f"maint|{exchange}|{key}|{item['status']}"))
    return reports


DETECTORS = {"announcement": announcements, "schedule": schedule, "risk_tag": risk_tag, "wallet": wallet,
             "listing_schedule": listing_schedule, "maintenance": maintenance}
