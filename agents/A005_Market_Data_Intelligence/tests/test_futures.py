"""B3: USDT perpetuals, light for the Top-N and full for the selected coins. Payloads as seen live."""
import asyncio
import json

from agents.A005_Market_Data_Intelligence.core import futures as fut
from agents.A005_Market_Data_Intelligence.tests.test_feed import FakeWS

PERPS = {"BTCUSDT", "ETHUSDT", "1000PEPEUSDT"}


def _mark(symbol="BTCUSDT", p="60060", i="60000", r="0.0001"):
    return {"e": "markPriceUpdate", "E": 1, "s": symbol, "p": p, "i": i, "r": r, "T": 1795968000000}


def _liq(side, price="60000", qty="0.5"):
    return {"e": "forceOrder", "E": 1, "o": {"s": "BTCUSDT", "S": side, "ap": price, "z": qty, "T": 1}}


def _state(full=("BTC/USDT",), light=("BTC/USDT", "ETH/USDT", "PEPE/USDT", "XYZ/USDT")):
    s = fut.FuturesState()
    s.set_perps(PERPS)
    s.set_symbols(list(full), list(light))
    s.market.feed_state = s.public.feed_state = "live"
    return s


def test_contract_mapping_knows_1000x_and_missing_perps():
    got = fut.contracts(["BTC/USDT", "PEPE/USDT", "XYZ/USDT"], PERPS)
    assert got == {"BTC/USDT": ("BTCUSDT", 1), "PEPE/USDT": ("1000PEPEUSDT", 1000)}


def test_streams_follow_the_tiers():
    s = _state()
    assert s.market_streams() == ["btcusdt@markPrice@1s", "btcusdt@forceOrder",
                                  "ethusdt@markPrice", "1000pepeusdt@markPrice"]
    assert s.public_streams() == ["btcusdt@depth20@500ms"]


def test_no_perp_list_yet_means_no_streams_and_no_rows():
    s = fut.FuturesState()
    s.set_symbols(["BTC/USDT"], ["BTC/USDT"])
    assert s.market_streams() == [] and s.snapshot(1000)["symbols"] == {}


def test_mark_funding_basis_and_per_coin_price():
    s = _state()
    s.apply("btcusdt@markPrice@1s", _mark(), 1_000)
    s.apply("1000pepeusdt@markPrice", _mark("1000PEPEUSDT", p="0.012", i="0.012"), 1_000)
    rows = s.snapshot(2_000)["symbols"]
    btc = rows["BTC/USDT"]
    assert btc["contract"] == "BTCUSDT" and btc["mark_price"] == 60060.0 and btc["index_price"] == 60000.0
    assert btc["funding_rate"] == 0.0001 and btc["next_funding_ms"] == 1795968000000
    assert round(btc["basis_bps"], 3) == 10.0 and btc["full"] is True
    assert rows["PEPE/USDT"]["multiplier"] == 1000 and rows["PEPE/USDT"]["mark_price"] == 0.000012
    assert rows["PEPE/USDT"]["full"] is False and "book" not in rows["PEPE/USDT"]
    assert "XYZ/USDT" not in rows  # no perpetual: nothing is made up
    assert s.snapshot(20_000)["symbols"]["BTC/USDT"]["mark_price"] is None  # stale


def test_book_only_while_fresh():
    s = _state()
    s.apply("btcusdt@depth20@500ms", {"b": [["59999", "2"]], "a": [["60001", "1"]]}, 1_000)
    row = s.snapshot(2_000)["symbols"]["BTC/USDT"]
    assert row["bid"] == 59999.0 and row["ask"] == 60001.0 and row["book"]["bids"] == [[59999.0, 2.0]]
    assert round(row["imbalance_10"], 3) == 0.333
    old = s.snapshot(9_000)["symbols"]["BTC/USDT"]
    assert old["bid"] is None and old["book"] == {"bids": [], "asks": []}


def test_liquidations_are_counted_only_over_what_was_watched():
    s = _state()
    assert s.snapshot(1_000)["symbols"]["BTC/USDT"]["liquidations_5m"] is None  # not watching yet
    s.tick(10_000)
    s.apply("btcusdt@forceOrder", _liq("SELL"), 11_000)  # a long was closed out
    s.apply("btcusdt@forceOrder", _liq("BUY", qty="1"), 12_000)
    got = s.snapshot(70_000)["symbols"]["BTC/USDT"]["liquidations_5m"]
    assert got == {"long_usd": 30000.0, "short_usd": 60000.0, "count": 2, "observed_s": 60, "lower_bound": True}
    later = s.snapshot(10_000 + 400_000)["symbols"]["BTC/USDT"]["liquidations_5m"]
    assert later["count"] == 0 and later["observed_s"] == 300
    s.market.feed_state = "reconnecting"
    s.tick(420_000)
    assert s.snapshot(420_000)["symbols"]["BTC/USDT"]["liquidations_5m"] is None


def test_open_interest_and_long_short_expire():
    s = _state()
    s.apply("btcusdt@markPrice@1s", _mark(), 1_000)
    s.set_stats("BTC/USDT", {"open_interest": 100.0, "long_short_ratio": 3.2}, 1_000)
    row = s.snapshot(2_000)["symbols"]["BTC/USDT"]
    assert row["open_interest"] == 100.0 and row["open_interest_usd"] == 6_006_000.0
    assert row["long_short_ratio"] == 3.2
    old = s.snapshot(1_000 + 200_000)["symbols"]["BTC/USDT"]
    assert old["open_interest"] is None and old["long_short_ratio"] is None


def test_deselected_coin_loses_its_full_data():
    s = _state()
    s.apply("btcusdt@depth20@500ms", {"b": [["1", "1"]], "a": [["2", "1"]]}, 1_000)
    s.set_symbols([], ["BTC/USDT"])
    row = s.snapshot(1_500)["symbols"]["BTC/USDT"]
    assert row["full"] is False and "book" not in row
    s.set_symbols(["BTC/USDT"], ["BTC/USDT"])
    assert s.snapshot(1_600)["symbols"]["BTC/USDT"]["bid"] is None  # not the old book


def test_run_futures_feeds_both_connections_and_polls_full_symbols_only():
    asked, urls = [], []

    def connect(url):
        urls.append(url)
        stream = ("btcusdt@depth20@500ms" if "/public/" in url else "btcusdt@markPrice@1s")
        data = {"b": [["1", "1"]], "a": [["2", "1"]]} if "/public/" in url else _mark()
        return FakeWS([json.dumps({"stream": stream, "data": data})])

    def stats(contract):
        asked.append(contract)
        return {"open_interest": 5.0, "long_short_ratio": None}

    async def go():
        stop, s = asyncio.Event(), fut.FuturesState()
        s.set_symbols(["BTC/USDT"], ["BTC/USDT", "ETH/USDT"])
        task = asyncio.create_task(fut.run_futures(s, stop, connect=connect, perps=lambda: PERPS, stats=stats))
        try:
            for _ in range(500):
                row = s.rows.get("BTC/USDT")
                if row and row.mark and row.bids and row.oi is not None:
                    break
                await asyncio.sleep(0.01)
            else:
                raise AssertionError("futures data never arrived")
        finally:
            stop.set()
            await asyncio.wait_for(task, 5)

    asyncio.run(go())
    assert any("fstream.binance.com/market/stream" in u for u in urls)
    assert any("fstream.binance.com/public/stream" in u for u in urls)
    assert asked == ["BTCUSDT"]


def test_daemon_puts_futures_in_the_snapshot(tmp_path):
    from agents.A005_Market_Data_Intelligence.tests.test_daemon import _run, _until

    def connect(url):
        if "fstream" not in url:
            return FakeWS([])
        if "/public/" in url:
            return FakeWS([])
        return FakeWS([json.dumps({"stream": "btcusdt@markPrice@1s", "data": _mark()})])

    snap = tmp_path / "live.json"

    def futures_row():
        try:
            return json.loads(snap.read_text(encoding="utf-8"))["futures"]["symbols"].get("BTC/USDT")
        except (OSError, ValueError, KeyError):
            return None

    async def driver(stop):
        await _until(lambda: (futures_row() or {}).get("mark_price") == 60060.0)

    _run(driver, refresh=lambda: ["BTC/USDT"], connect=connect, snapshot_path=snap,
         log_dir=tmp_path / "events", interval_s=0.02, watchlist_path=tmp_path / "wl.json",
         perps=lambda: PERPS, stats=lambda c: {"open_interest": 1.0, "long_short_ratio": 1.0})
    assert json.loads(snap.read_text(encoding="utf-8"))["futures"]["feed"]["market"] == "down"


def test_a_1000x_contract_shows_book_prices_and_sizes_per_coin_like_its_mark():
    s = fut.FuturesState()
    s.set_symbols(["PEPE/USDT"], ["PEPE/USDT"])
    s.set_perps(PERPS)
    s.public.feed_state = "live"
    s.apply("1000pepeusdt@depth20@500ms", {"b": [["0.012", "5"]], "a": [["0.013", "7"]]}, 1_000)
    row = s.snapshot(1_000)["symbols"]["PEPE/USDT"]
    assert row["bid"] == 0.000012 and row["ask"] == 0.000013
    assert row["book"] == {"bids": [[0.000012, 5000.0]], "asks": [[0.000013, 7000.0]]}  # size in coins
    assert round(row["spread_bps"], 1) == 800.0  # a ratio: unchanged by the unit


def test_a_1000x_contract_open_interest_is_in_coins_and_its_usd_value_unchanged():
    s = fut.FuturesState()
    s.set_symbols(["PEPE/USDT"], ["PEPE/USDT"])
    s.set_perps(PERPS)
    s.market.feed_state = "live"
    s.apply("1000pepeusdt@markPrice@1s", {"p": "0.012", "i": "0.012", "r": "0.0001", "T": 2_000}, 1_000)
    s.set_stats("PEPE/USDT", {"open_interest": 500.0, "long_short_ratio": 1.0}, 1_000)
    row = s.snapshot(1_000)["symbols"]["PEPE/USDT"]
    assert row["open_interest"] == 500_000.0 and row["open_interest_usd"] == 6.0
