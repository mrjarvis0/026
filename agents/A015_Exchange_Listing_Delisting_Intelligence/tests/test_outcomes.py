"""Outcome tracking: what the price did after an event. No network: prices are injected."""
import json
from datetime import datetime, timedelta, timezone

import pytest

from agents.A015_Exchange_Listing_Delisting_Intelligence.core import outcomes

T0 = datetime(2026, 11, 1, 12, 0, tzinfo=timezone.utc)
NOW = T0 + timedelta(days=30)


def event(kind="DELISTING_ANNOUNCED", base="FOO", at=T0, **extra):
    report = {"event_type": kind, "exchange": "binance", "symbol": base, "base": base, "event_id": f"e-{kind}-{base}",
              "announced_at": at.isoformat(), "observed_at": at.isoformat()}
    return {**report, **extra}


def prices(table):
    """table: {symbol: {offset_seconds: price}}; a missing entry means 'no candle there'."""
    def fetch(exchange, symbol, when):
        return table.get(symbol, {}).get(int((when - T0).total_seconds()))
    return fetch


H, D = 3600, 86400
FOO = {0: 100.0, H: 90.0, D: 80.0, 7 * D: 50.0}
BTC = {0: 1000.0, H: 1000.0, D: 900.0, 7 * D: 1100.0}


def test_returns_and_btc_relative(tmp_path):
    outcomes.update([event()], prices({"FOO/USDT": FOO, "BTC/USDT": BTC}), now=NOW, path=tmp_path / "o.json")
    [s] = outcomes.load(tmp_path / "o.json").values()
    assert s["returns"] == {"1h": -10.0, "24h": -20.0, "7d": -50.0}
    assert s["excess"] == {"1h": -10.0, "24h": -10.0, "7d": -60.0}
    assert s["source"] == "live" and s["symbol"] == "FOO/USDT"


def test_a_missing_candle_is_unavailable_never_zero(tmp_path):
    outcomes.update([event()], prices({"FOO/USDT": {0: 100.0, H: 90.0}, "BTC/USDT": BTC}), now=NOW,
                    path=tmp_path / "o.json")
    [s] = outcomes.load(tmp_path / "o.json").values()
    assert s["returns"] == {"1h": -10.0, "24h": None, "7d": None}


def test_only_matured_horizons_are_filled_and_later_completed(tmp_path):
    path, fetch = tmp_path / "o.json", prices({"FOO/USDT": FOO, "BTC/USDT": BTC})
    outcomes.update([event()], fetch, now=T0 + timedelta(hours=2), path=path)
    assert set(next(iter(outcomes.load(path).values()))["returns"]) == {"1h"}
    outcomes.update([event()], fetch, now=NOW, path=path)
    assert set(next(iter(outcomes.load(path).values()))["returns"]) == {"1h", "24h", "7d"}


def test_a_network_error_leaves_the_horizon_pending(tmp_path):
    def boom(*a):
        raise OSError("down")

    summary = outcomes.update([event()], boom, now=NOW, path=tmp_path / "o.json")
    assert summary["errors"] == 1
    assert all(not s["returns"] for s in outcomes.load(tmp_path / "o.json").values())


def test_one_sample_per_type_exchange_asset_day(tmp_path):
    events = [event(symbol="FOO/USDT"), event(symbol="FOO/BTC", event_id="other")]
    outcomes.update(events, prices({"FOO/USDT": FOO, "BTC/USDT": BTC}), now=NOW, path=tmp_path / "o.json")
    assert len(outcomes.load(tmp_path / "o.json")) == 1


@pytest.mark.parametrize("report", [
    # the diff spans weeks: when it happened is unknown, so no price can be anchored to it
    event("DELISTING", announced_at=None, old_snapshot_at=(T0 - timedelta(days=35)).isoformat()),
    event("STATUS_CHANGE", status_from="BREAK", status_to="BREAK", announced_at=None,
          old_snapshot_at=(T0 - timedelta(minutes=15)).isoformat()),
    event("DELISTING_SCHEDULED", first_observation=True, announced_at=None),
    event("WALLET_STATUS_CHANGED", deposit_enabled=True, withdraw_enabled=True, announced_at=None),
    event("RISK_TAG_CHANGED", tags_added=[], tags_removed=["Monitoring"], announced_at=None),
    event("DERIVATIVE_LISTING", announced_at=None),
])
def test_events_that_cannot_be_measured_honestly_are_skipped(report):
    assert outcomes.sample_of(report) is None


def test_a_fresh_diff_event_is_measured():
    report = event("DELISTING", announced_at=None, symbol="FOO/EUR",
                   old_snapshot_at=(T0 - timedelta(minutes=15)).isoformat())
    assert outcomes.sample_of(report)["symbol"] == "FOO/EUR"


def test_report_says_insufficient_below_ten_samples(tmp_path):
    path = tmp_path / "o.json"
    rows = {str(i): {"event_type": "DELISTING_ANNOUNCED", "exchange": "binance", "source": "backfill",
                     "at": f"2026-11-{i:02d}T03:00:00+00:00",
                     "returns": {"24h": -float(i)}, "excess": {"24h": -float(i)}} for i in range(1, 12)}
    rows["x"] = {"event_type": "NEW_LISTING", "exchange": "okx", "source": "live",
                 "returns": {"24h": 5.0}, "excess": {}}
    rows["y"] = {"event_type": "NEW_LISTING", "exchange": "okx", "source": "live",
                 "returns": {"24h": None}, "excess": {}}
    path.write_text(json.dumps(rows))
    table = {(r["event_type"], r["horizon"]): r for r in outcomes.summarise(outcomes.load(path))}
    big = table["DELISTING_ANNOUNCED", "24h"]
    assert (big["n"], big["median_pct"], big["median_excess_pct"], big["down_share"], big["sufficient"]) == (
        11, -6.0, -6.0, 1.0, True)
    assert big["occasions"] == 11
    one_day = {k: {**v, "at": "2026-11-01T03:00:00+00:00"} for k, v in outcomes.load(path).items()}
    assert not any(r["sufficient"] for r in outcomes.summarise(one_day))     # one announcement is one occasion
    small = table["NEW_LISTING", "24h"]
    assert small["n"] == 1 and small["unavailable"] == 1 and small["sufficient"] is False


def test_a_sample_that_keeps_failing_does_not_starve_the_others(tmp_path):
    def fetch(exchange, symbol, when):
        if symbol.startswith("BAD"):
            raise OSError("always")
        return 1.0

    events = [event(base="BAD", at=T0), event(base="GOOD", at=T0 + timedelta(days=1))]
    outcomes.update(events, fetch, now=NOW, path=tmp_path / "o.json", limit=1)
    summary = outcomes.update(events, fetch, now=NOW, path=tmp_path / "o.json", limit=1)
    assert summary["measured"] == 1


# --- listings: measured from the first tradable price, not from the announcement ------------------------------

def listing(base="FOO", opens="2026-11-01T10:00:00+00:00", known=True, **extra):
    return {"event_type": "LISTING_ANNOUNCED", "exchange": "binance", "symbol": base, "base": base,
            "event_id": f"l-{base}", "announced_at": "2026-10-30T08:00:00+00:00", "effective_at": opens,
            "effective_time_known": known, **extra}


def test_a_listing_is_anchored_at_the_open_not_at_the_notice_and_enters_after_the_first_candle():
    sample = outcomes.sample_of(listing())
    assert sample["at"] == "2026-11-01T10:00:00+00:00" and sample["lag_s"] == 300 and sample["symbol"] == "FOO/USDT"


def test_a_listing_without_a_stated_hour_or_with_a_pair_scope_is_not_measured():
    assert outcomes.sample_of(listing(known=False)) is None
    assert outcomes.sample_of(listing(opens=None)) is None


def test_listing_returns_start_from_the_second_candle(tmp_path):
    t0 = datetime(2026, 11, 1, 10, 0, tzinfo=timezone.utc)

    def fetch(exchange, symbol, when):
        sec = int((when - t0).total_seconds())
        table = {"FOO/USDT": {300: 2.0, 300 + H: 1.0, 300 + D: 4.0, 300 + 7 * D: 3.0},
                 "BTC/USDT": {300: 100.0, 300 + H: 100.0, 300 + D: 100.0, 300 + 7 * D: 100.0}}
        return table.get(symbol, {}).get(sec)

    outcomes.update([listing()], fetch, now=t0 + timedelta(days=30), path=tmp_path / "o.json")
    [s] = outcomes.load(tmp_path / "o.json").values()
    assert s["returns"] == {"1h": -50.0, "24h": 100.0, "7d": 50.0} and s["lag_s"] == 300


def test_listing_evidence_needs_the_same_enough_samples_rule():
    from agents.A015_Exchange_Listing_Delisting_Intelligence.core import annotation
    rows = {f"k{i}": {"event_type": "LISTING_ANNOUNCED", "exchange": "binance", "source": "backfill", "base": f"C{i}",
                      "at": f"2026-{(i % 12) + 1:02d}-01T10:00:00+00:00",
                      "returns": {"1h": 5.0, "24h": 10.0 + i, "7d": 20.0}, "excess": {}} for i in range(12)}
    ctx = annotation.context_for("LISTING_ANNOUNCED", "binance", rows)
    assert ctx["n"] == 12 and ctx["median_24h_pct"] == 15.5 and "first tradable price" in ctx["basis"]
    assert annotation.context_for("LISTING_ANNOUNCED", "binance", dict(list(rows.items())[:5])) is None
