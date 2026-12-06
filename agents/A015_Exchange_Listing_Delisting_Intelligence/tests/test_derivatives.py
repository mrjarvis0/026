"""Perpetual futures listing/delisting from the same fetch_markets() reply, kept apart from spot."""
import json

import pytest

from agents.A015_Exchange_Listing_Delisting_Intelligence import cli
from agents.A015_Exchange_Listing_Delisting_Intelligence.core import event_log
from agents.A015_Exchange_Listing_Delisting_Intelligence.tools import ccxt_market_poller as poller


def mk(symbol, typ="spot", active=True):
    return {"symbol": symbol, "type": typ, "active": active, "base": symbol.split("/")[0]}


def perp(base, active=True):
    return mk(f"{base}/USDT:USDT", "swap", active)


@pytest.fixture
def exchange(tmp_path, monkeypatch):
    monkeypatch.setattr(poller, "_SNAPSHOT_DIR", tmp_path / "snaps")
    monkeypatch.setattr(event_log, "EVENT_LOG_DIR", tmp_path / "events")
    box = {"markets": []}

    class Fake:
        def fetch_markets(self):
            return list(box["markets"])

    monkeypatch.setattr(poller, "_init_exchange", lambda eid: Fake())

    def serve(*markets):
        box["markets"] = list(markets)
        cli.poll(None, ["binance"])
        events = sorted((tmp_path / "events").glob("*.json"))
        return [r for p in events for r in json.loads(p.read_text())]

    return serve


SPOT = [mk("BTC/USDT"), mk("ETH/USDT")]


def test_first_perp_snapshot_is_a_baseline(exchange):
    assert exchange(*SPOT, perp("BTC")) == []


def test_perp_added_removed_and_settling_are_reported_apart_from_spot(exchange):
    exchange(*SPOT, perp("BTC"), perp("OLD"), perp("SET"))
    events = exchange(*SPOT, perp("BTC"), perp("NEW"), perp("SET", active=False))
    assert sorted((e["event_type"], e["symbol"]) for e in events) == [
        ("DERIVATIVE_DELISTING", "OLD/USDT:USDT"), ("DERIVATIVE_DELISTING", "SET/USDT:USDT"),
        ("DERIVATIVE_LISTING", "NEW/USDT:USDT")]
    assert len({e["event_id"] for e in events}) == 3


def test_the_same_perp_listed_twice_gets_two_ids(exchange):
    exchange(*SPOT, perp("BTC"))
    exchange(*SPOT, perp("BTC"), perp("NEW"))
    exchange(*SPOT, perp("BTC"))
    events = exchange(*SPOT, perp("BTC"), perp("NEW"))
    ids = [e["event_id"] for e in events if e["event_type"] == "DERIVATIVE_LISTING"]
    assert len(ids) == 2 and ids[0] != ids[1]


def test_a_truncated_perp_list_never_claims_delistings_or_hides_spot(exchange):
    exchange(*SPOT, *[perp(f"C{i}") for i in range(10)])
    events = exchange(*SPOT, mk("NEW/USDT"), perp("C0"))
    assert [(e["event_type"], e["symbol"]) for e in events] == [("NEW_LISTING", "NEW/USDT")]
    # the perp snapshot was kept, so the full list coming back is not 9 "new listings"
    again = exchange(*SPOT, mk("NEW/USDT"), *[perp(f"C{i}") for i in range(10)])
    assert [e["event_type"] for e in again] == ["NEW_LISTING"]


def test_the_same_spot_coin_listed_twice_gets_two_ids(exchange):
    exchange(*SPOT)
    exchange(*SPOT, mk("NEW/USDT"))
    exchange(*SPOT)
    events = exchange(*SPOT, mk("NEW/USDT"))
    ids = [e["event_id"] for e in events if e["event_type"] == "NEW_LISTING"]
    assert len(ids) == 2 and ids[0] != ids[1]
