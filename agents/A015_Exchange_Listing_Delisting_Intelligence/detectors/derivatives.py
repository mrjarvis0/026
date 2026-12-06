"""Perpetual-futures listing/delisting. Kept apart from spot: a new perp is not a new spot coin.

``old`` / ``new`` are the swap markets only. A perp counts as gone when it leaves the list or stops being
active (Binance keeps a settling contract listed).
"""
from __future__ import annotations

from ..core.report import base_report


def _live(market: dict | None) -> bool:
    return bool(market) and market.get("active") is not False


def detect_derivatives(exchange: str, old: dict, new: dict, id_basis: str) -> list[dict]:
    reports = []
    for symbol in sorted(set(old) | set(new)):
        was, now = _live(old.get(symbol)), _live(new.get(symbol))
        if was == now:
            continue
        report = base_report("DERIVATIVE_LISTING" if now else "DERIVATIVE_DELISTING", exchange, symbol)
        report.update(base=symbol.split("/")[0], market_type="swap", detected_via="structured-diff",
                      id_basis=id_basis)
        reports.append(report)
    return reports
