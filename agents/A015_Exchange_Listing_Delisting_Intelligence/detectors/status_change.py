"""SUPPORT_CHANGE / MAINTENANCE_HALT — a market's own state field moves into a halted state.

The state lives under a different key on every exchange (``status`` on Binance/Coinbase/Bitget, ``state``
on OKX, ``trade_status`` on Gate, ``enableTrading`` on KuCoin). It is part of the market list, so it needs
no extra API: the old gate on ``has_fetch_status`` (the exchange *system* status endpoint) hid halts on
Gate, Coinbase and Bitget and was removed. No price-impact annotation: a risk/ops fact.
"""
from __future__ import annotations

from ..core.report import base_report

_HALTED = {"halt", "break", "suspend", "delisted", "untradable", "offline"}
_STATE_KEYS = ("status", "state", "trade_status", "tradingStatus")


def status_of(market: dict) -> str | None:
    """The exchange's own word for the market's state; None when it does not say."""
    if not isinstance(market, dict):
        return None
    info = market.get("info") if isinstance(market.get("info"), dict) else {}
    for source, keys in ((market, ("status",)), (info, _STATE_KEYS)):
        for key in keys:
            if source.get(key) not in (None, ""):
                return str(source[key])
    if isinstance(info.get("enableTrading"), bool):
        return "TRADING" if info["enableTrading"] else "HALT"
    return None


def detect_status_change(changes: list[dict]) -> list[dict]:
    reports = []
    for change in changes:
        if change.get("change_type") != "changed" or not change.get("exchange"):
            continue
        old_status = status_of(change.get("old_value") or {})
        new_status = status_of(change.get("new_value") or {})
        if not new_status or new_status.lower() not in _HALTED:
            continue
        if old_status is not None and old_status.lower() == new_status.lower():
            continue   # already in that state: another field changed, this is not a status transition
        report = base_report("STATUS_CHANGE", change["exchange"], change.get("symbol"))
        report.update({
            "status_from": old_status,
            "status_to": new_status,
            "historical_context": "No price-impact annotation - fleet-internal risk/ops signal",
        })
        reports.append(report)
    return reports
