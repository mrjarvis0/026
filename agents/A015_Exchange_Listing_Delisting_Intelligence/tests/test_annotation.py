"""A015's own measured context for an event, and the liquidity question. No network."""
import json

import pytest

from agents.A015_Exchange_Listing_Delisting_Intelligence.core import annotation, outcomes
from agents.A015_Exchange_Listing_Delisting_Intelligence.detectors.delisting import detect_delisting
from agents.A015_Exchange_Listing_Delisting_Intelligence.detectors import signals
from datetime import datetime, timezone


def sample(i, r1, r24, r7=None, kind="DELISTING_ANNOUNCED", exchange="binance", source="backfill", volume=None):
    row = {"event_type": kind, "exchange": exchange, "source": source, "base": f"C{i}", "symbol": f"C{i}/USDT",
           "at": f"2026-{(i % 12) + 1:02d}-{(i % 27) + 1:02d}T03:00:00+00:00",
           "returns": {"1h": r1, "24h": r24, "7d": r7}, "excess": {}}
    if volume is not None:
        row["volume_prev_24h_usd"] = volume
    return f"k{i}", row


def data(n, **kw):
    return dict(sample(i, -10.0 - i, -20.0 - i, -40.0, **kw) for i in range(n))


def test_context_needs_enough_samples_and_separate_occasions():
    assert annotation.context_for("DELISTING_ANNOUNCED", "binance", data(5)) is None
    one_day = {k: {**v, "at": "2026-01-01T03:00:00+00:00"} for k, v in data(20).items()}
    assert annotation.context_for("DELISTING_ANNOUNCED", "binance", one_day) is None


def test_context_reports_median_range_and_how_it_was_measured():
    ctx = annotation.context_for("DELISTING_ANNOUNCED", "binance", data(20))
    assert ctx["n"] == 20 and ctx["occasions"] >= 5
    assert ctx["median_24h_pct"] == -29.5 and ctx["p25_24h_pct"] < ctx["median_24h_pct"] < ctx["p75_24h_pct"]
    assert ctx["median_1h_pct"] == -19.5 and ctx["median_7d_pct"] == -40.0
    assert "A015" in ctx["basis"] and "not a forecast" in ctx["basis"]


def test_other_exchanges_and_event_types_get_nothing():
    d = data(20)
    assert annotation.context_for("DELISTING_ANNOUNCED", "okx", d) is None
    assert annotation.context_for("NEW_LISTING", "binance", d) is None


def test_live_samples_are_not_mixed_into_the_backfill_group_silently():
    mixed = {**data(20), **dict(sample(50 + i, 5.0, 5.0, 5.0, source="live") for i in range(20))}
    assert annotation.context_for("DELISTING_ANNOUNCED", "binance", mixed)["median_24h_pct"] == -29.5


def test_spearman_known_values():
    assert annotation.spearman([1, 2, 3, 4], [10, 20, 30, 40]) == pytest.approx(1.0)
    assert annotation.spearman([1, 2, 3, 4], [4, 3, 2, 1]) == pytest.approx(-1.0)
    assert annotation.spearman([1, 2, 3], [1, 1, 1]) is None


def test_liquidity_relation_says_none_for_noise_and_strong_for_a_real_pattern():
    import random
    rng = random.Random(3)
    noise = {f"k{i}": {**sample(i, 0, rng.uniform(-40, 0))[1], "volume_prev_24h_usd": rng.uniform(1e4, 1e8)}
             for i in range(40)}
    pattern = {f"k{i}": {**sample(i, 0, -50 + i)[1], "volume_prev_24h_usd": 1e4 * (i + 1)} for i in range(40)}
    weak = annotation.liquidity_relation("DELISTING_ANNOUNCED", "binance", noise)
    strong = annotation.liquidity_relation("DELISTING_ANNOUNCED", "binance", pattern)
    assert weak["distinguishable_from_none"] is False
    assert strong["distinguishable_from_none"] is True and strong["rho"] > 0.9


def test_liquidity_relation_refuses_with_too_few_volumes():
    assert annotation.liquidity_relation("DELISTING_ANNOUNCED", "binance", data(40)) is None


def test_volume_is_filled_once_and_only_where_missing(tmp_path):
    path = tmp_path / "o.json"
    path.write_text(json.dumps(data(3)))
    calls = []

    def volume(exchange, symbol, when):
        calls.append(symbol)
        return 5e6

    prices = lambda *a: None  # noqa: E731 - no candles needed for this
    outcomes.update([], prices, path=path, volume=volume, now=datetime(2027, 1, 1, tzinfo=timezone.utc))
    outcomes.update([], prices, path=path, volume=volume, now=datetime(2027, 1, 1, tzinfo=timezone.utc))
    assert all(s["volume_prev_24h_usd"] == 5e6 for s in outcomes.load(path).values()) and len(calls) == 3


def test_removal_day_note_uses_own_measurement_when_it_exists_and_never_the_borrowed_one():
    own = {"n": 54, "occasions": 13, "median_24h_pct": -20.5, "basis": "A015's own backfill, not a forecast"}
    [report] = detect_delisting([{"change_type": "removed", "exchange": "binance", "symbol": "FOO/USDT",
                                  "detected_at": "x"}], own_evidence=lambda exchange: own)
    assert report["median_crash_pct"] == -20.5 and "-20.5" in report["historical_context"]
    assert "-25" not in report["historical_context"] and "days to weeks before" in report["historical_context"]
    assert "most of that has already" not in report["historical_context"]
    [bare] = detect_delisting([{"change_type": "removed", "exchange": "binance", "symbol": "FOO/USDT",
                                "detected_at": "x"}])
    assert "insufficient" in bare["historical_context"].lower() or bare["median_crash_pct"] is None


def test_an_announcement_carries_the_measurement_that_was_current():
    item = {"exchange": "binance", "kind": "delisting", "id": "1", "title": "Binance Will Delist EPIC on 2026-12-30",
            "body": "", "url": "u", "announced_at": None, "code": None}
    ctx = {"n": 54, "median_24h_pct": -20.5}
    [r] = signals.announcements("binance", {}, {"1": item}, datetime(2026, 12, 5, tzinfo=timezone.utc),
                                evidence=lambda kind, exchange: ctx if (kind, exchange) == ("DELISTING_ANNOUNCED", "binance") else None)
    assert r["own_evidence"] == ctx


def test_volume_never_includes_the_hour_of_the_event(monkeypatch):
    from agents.A015_Exchange_Listing_Delisting_Intelligence.tools import prices
    hour = 3600 * 1000
    when = datetime(2026, 9, 10, 6, 0, 8, tzinfo=timezone.utc)           # announced 8 s into the 06:00 hour
    end = int(datetime(2026, 9, 10, 6, tzinfo=timezone.utc).timestamp() * 1000)
    asked = {}

    def fake(url, **_):
        asked["url"] = url
        # a whole day of 100 per hour, then the reaction hour (10 000) that must stay out
        return [[end - (24 - i) * hour, 0, 0, 0, 0, 0, 0, "100"] for i in range(24)] + [[end, 0, 0, 0, 0, 0, 0, "10000"]]

    monkeypatch.setattr(prices, "get_json", fake)
    assert prices.volume_before("binance", "FOO/USDT", when) == 2400.0
    assert f"startTime={end - 24 * hour}" in asked["url"] and prices.volume_before("okx", "FOO/USDT", when) is None


def test_a_relation_that_comes_from_one_announcement_is_not_distinguishable():
    # 30 coins in two announcements: inside each, volume and move line up perfectly; across them nothing is known
    rows = {}
    for i in range(30):
        group = i // 15
        rows[f"k{i}"] = {**sample(i, 0, -20 - i)[1], "at": f"2026-0{group + 1}-01T03:00:00+00:00",
                         "volume_prev_24h_usd": 1e5 * (i + 1)}
    rel = annotation.liquidity_relation("DELISTING_ANNOUNCED", "binance", rows)
    assert rel["distinguishable_from_none"] is False and rel["occasions"] == 2
