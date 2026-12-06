"""The error rate of ``DELISTING_ANNOUNCED`` on Binance — what the maturity gate asks for.

A claim is checked once its effective time has passed, against the exchange's own current market list:
*confirmed* (the market existed and no longer trades), *wrong* (it still trades: a bad parse or a reversed
notice), *unverifiable* (no market of that name ever existed). Measuring is all this does; promoting a
detector is the operator's decision.
"""
from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timezone


def delisting_precision(reports: list[dict], trading: set[str], known_pairs: set[str],
                        existed: Callable[[str, datetime], bool], *, now: datetime | None = None) -> dict:
    """``trading``: pairs ("BASE/QUOTE") that trade now. ``known_pairs``: every pair the exchange lists in
    any state. ``existed(base, when)``: the asset had a market when the notice came out. A claim about
    something that never existed is unverifiable, not confirmed: "not trading" alone proves nothing."""
    now = now or datetime.now(timezone.utc)
    live_bases = {pair.split("/")[0] for pair in trading}
    found: dict[str, list[str]] = {"confirmed": [], "wrong": [], "unverifiable": []}
    by_scope = {scope: dict.fromkeys(found, 0) for scope in ("asset", "pair")}
    undated = 0
    for report in reports:
        try:
            effective = datetime.fromisoformat(report["effective_at"])
            announced = datetime.fromisoformat(report["announced_at"])
        except (KeyError, TypeError, ValueError):
            undated += 1
            continue
        if effective > now:
            continue
        symbol, scope = report["symbol"], "pair" if report.get("scope") == "pair" else "asset"
        if scope == "pair":
            verdict = "wrong" if symbol in trading else "confirmed" if symbol in known_pairs else "unverifiable"
        elif report["base"] in live_bases:
            verdict = "wrong"
        else:
            verdict = "confirmed" if existed(report["base"], announced) else "unverifiable"
        found[verdict].append(symbol)
        by_scope[scope][verdict] += 1
    checked = len(found["confirmed"]) + len(found["wrong"])
    return {**found, "by_scope": by_scope, "checked": checked, "undated": undated,
            "precision": round(len(found["confirmed"]) / checked, 4) if checked else None}
