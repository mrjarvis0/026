"""E4: where the large resting orders are, from a polled REST order book (the 20-level stream is too shallow)."""
import asyncio

from agents.A005_Market_Data_Intelligence.core import depth
from agents.A005_Market_Data_Intelligence.core.snapshot import build_snapshot
from agents.A005_Market_Data_Intelligence.core.state import MarketState

BOOK = {
    "bids": [["100", "1"], ["99.8", "1"], ["99.5", "20"], ["99", "1"], ["98", "1"]],
    "asks": [["100.2", "2"], ["100.4", "1"], ["101", "1"], ["101.5", "9"], ["102.5", "1"]],
}


def test_profile_lists_the_largest_resting_orders_with_their_distance():
    p = depth.profile(BOOK)
    top = p["largest_bids"][0]
    assert top["price"] == 99.5 and top["usd"] == 1990.0 and round(top["distance_pct"], 2) == -0.60
    assert set(top) == {"price", "usd", "distance_pct"}  # facts, no "wall" or "support" verdict
    assert p["largest_asks"][0]["price"] == 101.5 and len(p["largest_asks"]) == 3
    assert round(p["covered_bid_pct"], 1) == 2.1 and round(p["covered_ask_pct"], 1) == 2.4


def test_depth_within_one_percent_only_when_the_book_reaches_that_far():
    p = depth.profile(BOOK)
    assert p["bid_usd_1pct"] == 100 + 99.8 + 1990  # 99.0 is just outside 1 % below mid 100.1
    shallow = depth.profile({"bids": [["100", "1"], ["99.9", "1"]], "asks": [["100.1", "1"], ["100.2", "1"]]})
    assert shallow["bid_usd_1pct"] is None and shallow["ask_usd_1pct"] is None  # unknown, not "small"


def test_empty_or_crossed_book_gives_nothing():
    assert depth.profile({"bids": [], "asks": [["1", "1"]]}) is None
    assert depth.profile({"bids": [["2", "1"]], "asks": [["1", "1"]]}) is None


def test_snapshot_shows_a_profile_only_while_recent():
    m = MarketState()
    m.set_symbols(["BTC/USDT"])
    s = m.symbols["BTC/USDT"]
    s.profile, s.profile_ms = depth.profile(BOOK), 1_000
    assert build_snapshot(m, 10_000)["symbols"]["BTC/USDT"]["depth_profile"]["age_ms"] == 9_000
    assert build_snapshot(m, 60_000)["symbols"]["BTC/USDT"]["depth_profile"] is None


def test_poll_covers_full_symbols_and_survives_a_failure():
    m = MarketState()
    m.set_symbols(["BTC/USDT", "ETH/USDT"])
    m.set_light(["SOL/USDT"])
    asked = []

    def fetch(pair):
        asked.append(pair)
        if pair == "BTCUSDT":
            raise OSError("timeout")
        return BOOK

    async def go():
        stop = asyncio.Event()
        task = asyncio.create_task(depth.run_depth(m, stop, fetch=fetch))
        for _ in range(500):
            if m.symbols["ETH/USDT"].profile:
                break
            await asyncio.sleep(0.01)
        stop.set()
        await asyncio.wait_for(task, 5)

    asyncio.run(go())
    assert asked[:2] == ["BTCUSDT", "ETHUSDT"] and "SOLUSDT" not in asked
    assert m.symbols["ETH/USDT"].profile and m.symbols["BTC/USDT"].profile is None
