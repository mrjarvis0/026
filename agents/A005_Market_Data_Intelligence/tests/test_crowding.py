"""How unusual is a futures value for this coin: funding, open interest change, long/short ratio."""
from __future__ import annotations

import asyncio

import pytest

from agents.A005_Market_Data_Intelligence.core import crowding as c
from agents.A005_Market_Data_Intelligence.core.futures import FuturesState

H = 3_600_000
NOW = 1_800_000_000_000 // (2 * H) * (2 * H)


def two_hourly(values, end=NOW):
    return [(end - (len(values) - 1 - i) * 2 * H, v) for i, v in enumerate(values)]


def paid(values, step=8 * H, end=NOW):
    return [(end - (len(values) - 1 - i) * step, v) for i, v in enumerate(values)]


def test_rank_counts_equal_values_half():
    assert c.rank([1, 2, 3, 4], 5) == (100.0, 0.0, 100.0)
    assert c.rank([1, 1, 1, 1], 1) == (0.0, 0.0, 50.0)


def test_a_value_the_coin_has_all_the_time_is_never_extreme():
    """Regression by design: funding sits at exactly 0.01 % for weeks; 'nothing below it' is not 'very low'."""
    got = c.read_funding(paid([0.0001] * 270), NOW)
    assert got["state"] == "usual" and got["above_pct"] == 50.0


def test_high_and_low_against_the_coins_own_past():
    wave = [1.0 + (i % 50) / 100 for i in range(359)]
    assert c.read_long_short(two_hourly(wave + [2.0]), NOW)["state"] == "high"
    assert c.read_long_short(two_hourly(wave + [0.5]), NOW)["state"] == "low"
    mid = c.read_long_short(two_hourly(wave + [1.25]), NOW)
    assert mid["state"] == "usual" and 40 < mid["above_pct"] < 60


def test_the_present_value_is_not_part_of_its_own_past():
    got = c.read_long_short(two_hourly([1.0] * 300 + [3.0]), NOW)
    assert got["above_pct"] == 100.0 and got["samples"] == 300


def test_open_interest_is_judged_by_its_24_hour_change():
    flat = [1000.0 + (i % 7) for i in range(359)]
    got = c.read_oi(two_hourly(flat + [1300.0]), NOW)
    assert got["state"] == "high" and got["value"] == pytest.approx(29.5, abs=0.5)
    assert c.read_oi(two_hourly(flat + [700.0]), NOW)["state"] == "low"


def test_a_hole_24_hours_ago_gives_no_change_instead_of_a_wrong_one():
    rows = two_hourly([1000.0] * 359 + [1300.0])
    assert c.read_oi([r for r in rows if r[0] != NOW - 24 * H], NOW) is None


def test_funding_paid_every_4_hours_is_brought_to_8():
    """A coin moved from 8 h to 4 h pays half as much twice as often: that is not a low rate."""
    old = paid([0.0002] * 200, end=NOW - 40 * H)
    new = paid([0.0001] * 10, step=4 * H)
    got = c.read_funding(old + new, NOW)
    assert got["value"] == pytest.approx(0.02)  # percent per 8 h
    assert got["state"] == "usual"


@pytest.mark.parametrize("read, rows", [
    (c.read_long_short, two_hourly([1.0] * 100)),                     # too short a past
    (c.read_long_short, two_hourly([1.0] * 360, end=NOW - 6 * H)),    # out of date
    (c.read_oi, two_hourly([1.0] * 100)),
    (c.read_funding, paid([0.0001] * 20)),
    (c.read_funding, paid([0.0001] * 270, end=NOW - 10 * H)),
    (c.read_funding, []),
])
def test_unknown_rather_than_guessed(read, rows):
    assert read(rows, NOW) is None


def test_nothing_after_now_is_used():
    rows = two_hourly([1.0 + (i % 9) / 10 for i in range(360)])
    later = rows + [(NOW + 2 * H, 99.0)]
    assert c.read_long_short(later, NOW) == c.read_long_short(rows, NOW)


def _state(full=("BTC/USDT",), light=("BTC/USDT", "ETH/USDT")):
    s = FuturesState()
    s.set_perps({"BTCUSDT", "ETHUSDT"})
    s.set_symbols(list(full), list(light))
    return s


def _history(contract):
    wave = [1.0 + (i % 50) / 100 for i in range(359)]
    return {"funding": paid([0.0001] * 269 + [0.002]), "oi": two_hourly([1000.0 + i % 7 for i in range(360)]),
            "long_short": two_hourly(wave + [2.0])}


def _run(state, fetch, clock, seconds=0.2):
    async def go():
        stop = asyncio.Event()
        task = asyncio.create_task(c.run_crowding(state, stop, fetch=fetch, clock=clock, gap_s=0.0))
        await asyncio.sleep(seconds)
        stop.set()
        await task
    asyncio.run(go())


def test_every_coin_with_a_perpetual_gets_its_reading_light_ones_too():
    s = _state()
    _run(s, _history, lambda: NOW / 1000)
    rows = s.snapshot(NOW)["symbols"]
    assert rows["BTC/USDT"]["crowding"]["funding"]["state"] == "high"
    assert rows["ETH/USDT"]["crowding"]["long_short"]["state"] == "high"
    assert rows["ETH/USDT"]["crowding"]["as_of_ms"] == NOW


def test_one_coin_failing_leaves_the_others_and_shows_nothing_for_itself():
    s = _state()

    def fetch(contract):
        if contract == "BTCUSDT":
            raise OSError("no answer")
        return _history(contract)
    _run(s, fetch, lambda: NOW / 1000)
    rows = s.snapshot(NOW)["symbols"]
    assert rows["BTC/USDT"]["crowding"] is None and rows["ETH/USDT"]["crowding"] is not None


def test_a_coin_is_asked_once_an_hour_and_an_old_reading_disappears():
    s, asked = _state(), []

    def fetch(contract):
        asked.append(contract)
        return _history(contract)
    _run(s, fetch, lambda: NOW / 1000)
    assert sorted(asked) == ["BTCUSDT", "ETHUSDT"]
    assert s.snapshot(NOW + 4 * H)["symbols"]["BTC/USDT"]["crowding"] is None


FLAT = [1000.0 + (i % 7) for i in range(348)]


def test_a_jump_knows_when_it_began_so_a_restart_does_not_report_it_again():
    grown = two_hourly(FLAT + [1005.0] * 9 + [1300.0, 1310.0, 1320.0])
    assert c.read_oi(grown, NOW)["entered_ms"] == NOW - 4 * H
    assert c.read_oi(two_hourly(FLAT + [1005.0] * 12), NOW)["entered_ms"] is None


def test_flickering_around_the_limit_is_one_jump_not_three():
    again = two_hourly(FLAT + [1005.0] * 5 + [1300.0, 1300.0, 1005.0, 1005.0, 1005.0, 1300.0, 1300.0])
    got = c.read_oi(again, NOW)
    assert got["state"] == "high" and got["entered_ms"] is None


def _reading(entered, now=NOW):
    return {"as_of_ms": now, "funding": None, "long_short": None,
            "oi_change": {"value": 29.5, "above_pct": 100.0, "state": "high", "days": 29, "samples": 340, "at_ms": now, "entered_ms": entered}}


def test_a_jump_is_reported_once_with_its_numbers():
    from datetime import datetime, timezone

    from agents.A005_Market_Data_Intelligence.core.events import EventDetector
    at, det = datetime.fromtimestamp(NOW / 1000, timezone.utc), EventDetector()
    first = det.crowding("NEAR/USDT", _reading(NOW - 2 * H), at)
    assert [e["event_type"] for e in first] == ["OPEN_INTEREST_JUMP"]
    assert first[0]["measured"] == {"oi_change_24h_pct": 29.5, "above_pct_of_own_30_days": 100.0, "samples": 340,
                                    "began": datetime.fromtimestamp((NOW - 2 * H) / 1000, timezone.utc).isoformat()}
    assert det.crowding("NEAR/USDT", _reading(NOW - 2 * H), at) == []
    assert EventDetector().crowding("NEAR/USDT", _reading(NOW - 2 * H), at)[0]["event_id"] == first[0]["event_id"]  # restarted
    assert EventDetector().crowding("NEAR/USDT", _reading(NOW - 20 * H), at) == []                                # old news
    assert EventDetector().crowding("NEAR/USDT", _reading(None), at) == [] and EventDetector().crowding("X/USDT", None, at) == []
