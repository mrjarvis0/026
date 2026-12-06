"""How often an announced Binance delisting really happened. No network."""
from datetime import datetime, timezone

from agents.A015_Exchange_Listing_Delisting_Intelligence.core import evaluate

NOW = datetime(2026, 12, 5, tzinfo=timezone.utc)


def report(base, effective="2026-11-01T03:00:00+00:00", scope="asset", symbol=None):
    return {"event_type": "DELISTING_ANNOUNCED", "exchange": "binance", "scope": scope, "base": base,
            "symbol": symbol or base, "effective_at": effective, "announced_at": "2026-10-18T03:00:00+00:00"}


def test_confirmed_wrong_and_unverifiable():
    reports = [report("GONE"), report("ALIVE"), report("NEVER"),
               report("FUTURE", "2027-01-01T00:00:00+00:00"), report("NODATE", None),
               report("PAIR", scope="pair", symbol="PAIR/BTC"), report("PAIR2", scope="pair", symbol="PAIR2/TRY")]
    reports.append(report("TYPO", scope="pair", symbol="TYPO/XXX"))     # a mis-parse: no such pair ever
    trading, known = {"ALIVE/USDT", "PAIR2/TRY"}, {"ALIVE/USDT", "PAIR2/TRY", "PAIR/BTC"}
    existed = {"GONE", "ALIVE"}
    result = evaluate.delisting_precision(reports, trading, known, lambda base, when: base in existed, now=NOW)
    assert result["confirmed"] == ["GONE", "PAIR/BTC"]
    assert result["wrong"] == ["ALIVE", "PAIR2/TRY"]
    assert result["unverifiable"] == ["NEVER", "TYPO/XXX"]       # "not trading" alone proves nothing
    assert result["precision"] == 0.5 and result["checked"] == 4
    assert result["by_scope"] == {"asset": {"confirmed": 1, "wrong": 1, "unverifiable": 1},
                                  "pair": {"confirmed": 1, "wrong": 1, "unverifiable": 1}}


def test_nothing_checkable_gives_no_precision():
    result = evaluate.delisting_precision([], set(), set(), lambda *a: True, now=NOW)
    assert result["precision"] is None and result["checked"] == 0


def test_claims_that_cannot_be_dated_are_counted_not_dropped():
    reports = [{**report("A"), "announced_at": None}, report("B", None)]
    result = evaluate.delisting_precision(reports, set(), set(), lambda *a: True, now=NOW)
    assert result["undated"] == 2 and result["checked"] == 0
