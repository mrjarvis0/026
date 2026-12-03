"""Behavior tests for the derived-event detector, event ids and the atomic event log."""
import json

import pytest
from datetime import datetime, timedelta, timezone

from agents.A005_Market_Data_Intelligence.core import events as ev
from agents.A005_Market_Data_Intelligence.core.events import EventDetector, append_events, event_id

T0 = datetime(2026, 11, 4, 12, 0, 0, tzinfo=timezone.utc)


def _row(z=None, spread=2.0, median=2.0, samples=900):
    return {"volume_burst_z": z, "spread_bps": spread, "spread_bps_median_15m": median, "spread_samples": samples}


def _s(n):
    return T0 + timedelta(seconds=n)


def test_burst_fires_on_entry_once():
    d = EventDetector()
    assert d.detect("BTC/USDT", _row(z=1.0), _s(0)) == []
    out = d.detect("BTC/USDT", _row(z=6.0), _s(1))
    assert len(out) == 1
    e = out[0]
    assert e["event_type"] == "VOLUME_BURST" and e["symbol"] == "BTC/USDT"
    assert e["observed_at"] == _s(1).isoformat()
    assert e["measured"] == {"volume_burst_z": 6.0}
    assert e["event_id"].startswith("evt_")


def test_no_refire_while_condition_holds():
    d = EventDetector(cooldown_s=10)
    assert len(d.detect("X/USDT", _row(z=9.0), _s(0))) == 1
    for n in range(1, 60):  # well past cooldown, condition never cleared
        assert d.detect("X/USDT", _row(z=9.0), _s(n)) == []


def test_refires_after_clear_and_cooldown():
    d = EventDetector(cooldown_s=300)
    assert len(d.detect("X/USDT", _row(z=9.0), _s(0))) == 1
    assert d.detect("X/USDT", _row(z=0.0), _s(10)) == []  # clears -> re-arms
    assert len(d.detect("X/USDT", _row(z=9.0), _s(301))) == 1


def test_cooldown_blocks_flapping():
    d = EventDetector(cooldown_s=300)
    assert len(d.detect("X/USDT", _row(z=9.0), _s(0))) == 1
    assert d.detect("X/USDT", _row(z=0.0), _s(1)) == []
    assert d.detect("X/USDT", _row(z=9.0), _s(2)) == []  # entry inside cooldown
    assert d.detect("X/USDT", _row(z=9.0), _s(400)) == []  # still the same (suppressed) episode
    assert d.detect("X/USDT", _row(z=0.0), _s(401)) == []
    assert len(d.detect("X/USDT", _row(z=9.0), _s(402))) == 1


def test_cooldown_is_per_symbol_and_kind():
    d = EventDetector()
    assert len(d.detect("A/USDT", _row(z=9.0), _s(0))) == 1
    assert len(d.detect("B/USDT", _row(z=9.0), _s(0))) == 1


def test_thin_needs_median_and_samples():
    d = EventDetector(min_samples=300)
    assert d.detect("X/USDT", _row(spread=99.0, median=None), _s(0)) == []
    assert d.detect("X/USDT", _row(spread=6.0, samples=299), _s(1)) == []  # not enough observed
    out = d.detect("X/USDT", _row(spread=6.0, samples=300), _s(2))
    assert [e["event_type"] for e in out] == ["LIQUIDITY_THIN"]
    assert out[0]["measured"] == {"spread_bps": 6.0, "spread_bps_median_15m": 2.0, "spread_samples": 300}
    assert out[0]["observed_window_s"] == 300


def test_thin_has_an_absolute_floor():
    """40 of 50 recorded thin events were spreads under 1 bps: a few ticks, not a thin market."""
    d = EventDetector(min_samples=1, min_spread_bps=1.0)
    assert d.detect("BTC/USDT", _row(spread=0.004, median=0.0013), _s(0)) == []
    assert len(d.detect("X/USDT", _row(spread=1.2, median=0.3), _s(0))) == 1


def test_burst_carries_the_numbers_it_can_be_recomputed_from():
    row = {**_row(z=7.0), "bars_observed": 900, "volume_recent_mean": 40.0,
           "volume_base_mean": 5.0, "volume_base_sd": 5.0}
    [e] = EventDetector().detect("X/USDT", row, _s(0))
    m = e["measured"]
    assert (m["volume_recent_mean"] - m["volume_base_mean"]) / m["volume_base_sd"] == m["volume_burst_z"]
    assert e["observed_window_s"] == 300  # the z uses the last 300 s only


def test_thin_below_multiple_does_not_fire():
    d = EventDetector(min_samples=1)
    d.detect("X/USDT", _row(), _s(0))
    assert d.detect("X/USDT", _row(spread=5.9, median=2.0), _s(1)) == []


def test_thin_ignores_zero_median():
    d = EventDetector(min_samples=1)  # a locked book: spread 0 against median 0 must not fire
    for n in range(5):
        assert d.detect("X/USDT", _row(spread=0.0, median=0.0), _s(n)) == []


def test_thin_no_refire_while_it_holds():
    d = EventDetector(cooldown_s=10, min_samples=1)
    assert len(d.detect("X/USDT", _row(spread=9.0, median=2.0), _s(0))) == 1
    for n in range(1, 60):  # well past cooldown, spread never normalises
        assert d.detect("X/USDT", _row(spread=9.0, median=2.0), _s(n)) == []


def test_event_id_same_within_bucket_differs_across_buckets():
    a = event_id("BTC/USDT", "VOLUME_BURST", T0)
    assert event_id("BTC/USDT", "VOLUME_BURST", T0 + timedelta(seconds=299)) == a
    assert event_id("BTC/USDT", "VOLUME_BURST", T0 + timedelta(seconds=300)) != a
    assert event_id("ETH/USDT", "VOLUME_BURST", T0) != a
    assert event_id("BTC/USDT", "LIQUIDITY_THIN", T0) != a


def test_append_events_atomic_file_and_none_when_empty(tmp_path):
    assert append_events([], tmp_path) is None
    assert list(tmp_path.iterdir()) == []
    r = {"event_type": "VOLUME_BURST", "symbol": "X/USDT", "observed_at": T0.isoformat(),
         "measured": {"volume_burst_z": 6.0}, "event_id": "evt_1"}
    p1 = append_events([r], tmp_path, now=T0)
    p2 = append_events([r], tmp_path, now=T0)  # same instant -> seq bumps, never overwrites
    assert p1 != p2 and p1.name.endswith("-a005.json")
    assert p1.name.startswith("20261104T120000000000-000-")
    assert json.loads(p1.read_text(encoding="utf-8")) == [r]
    assert not list(tmp_path.glob("*.tmp"))


def test_load_config_has_declared_keys():
    cfg = ev.load_config()
    assert cfg == {"burst_z": 5.0, "thin_spread_multiple": 3.0, "thin_min_samples": 300,
                   "cooldown_s": 300, "thin_min_spread_bps": 1.0, "top_n": 50, "full_max": 5, "refresh_symbols_min": 60, "futures": True,
                   "meter_move_pct": 3.0}


def test_load_config_rejects_cooldown_below_the_event_id_bucket(tmp_path):
    """event_id buckets time by BUCKET_S: a shorter cooldown would let two real episodes share one id."""
    cfg = tmp_path / "a005.yaml"
    cfg.write_text("cooldown_s: 299", encoding="utf-8")
    with pytest.raises(ValueError, match="cooldown_s"):
        ev.load_config(cfg)
    cfg.write_text("cooldown_s: 300", encoding="utf-8")
    assert ev.load_config(cfg)["cooldown_s"] == 300
