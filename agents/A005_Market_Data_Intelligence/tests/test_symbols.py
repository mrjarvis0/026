"""Behavior tests for symbol selection (no network: `fetch` is injected)."""
import json

from agents.A005_Market_Data_Intelligence.core.symbols import merged, read_watchlist, spot_streams, stream_url, top_by_volume


def _t(sym, vol, band=0.05):
    """24 h row with a high-low band of `band` (fraction of price 100)."""
    return {"symbol": sym, "quoteVolume": str(vol), "lastPrice": "100",
            "highPrice": str(100 + 100 * band / 2), "lowPrice": str(100 - 100 * band / 2)}


def test_top_by_volume_filters_and_orders():
    rows = [
        _t("USDCUSDT", 8e9, band=0.001),  # listed stable
        _t("ETHBTC", 7e9),         # not USDT
        _t("ETHUSDT", 3e9),
        _t("BTCUSDT", 5e9),
        _t("SOLUSDT", 1e9),
        _t("XRPUSDT", 0.5e9),
    ]
    assert top_by_volume(3, fetch=lambda: rows) == ["BTC/USDT", "ETH/USDT", "SOL/USDT"]
    assert top_by_volume(2, fetch=lambda: rows) == ["BTC/USDT", "ETH/USDT"]


def test_real_tokens_ending_in_up_are_kept():
    rows = [_t("JUPUSDT", 2e9), _t("SYRUPUSDT", 1e9), _t("BTCUSDT", 3e9)]
    assert top_by_volume(5, fetch=lambda: rows) == ["BTC/USDT", "JUP/USDT", "SYRUP/USDT"]


def test_pegged_by_band_is_excluded():
    rows = [_t("FUSDUSDT", 9e9, band=0.001), _t("SOLUSDT", 1e9, band=0.05), _t("USD1USDT", 8e9, band=0.05)]
    assert top_by_volume(5, fetch=lambda: rows) == ["SOL/USDT"]  # band rule + explicit USD1 base


def test_row_with_bad_numbers_is_skipped():
    good = _t("ETHUSDT", 1e9)
    rows = [
        {"symbol": "AUSDT", "quoteVolume": "5e9"},                                  # missing fields
        {**_t("BUSDT", 5e9), "lastPrice": "0"},                                     # zero price
        {**_t("CUSDT", 5e9), "highPrice": "n/a"},                                   # non-numeric
        {**_t("DUSDT", 5e9), "quoteVolume": None},                                  # null volume
        good,
    ]
    assert top_by_volume(5, fetch=lambda: rows) == ["ETH/USDT"]


def test_merged_dedupes_keeps_order():
    assert merged(["A/USDT", "B/USDT"], ["B/USDT", "C/USDT", "A/USDT"]) == ["A/USDT", "B/USDT", "C/USDT"]


def test_read_watchlist_missing_and_corrupt_is_empty(tmp_path):
    assert read_watchlist(tmp_path / "nope.json") == []
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    assert read_watchlist(bad) == []
    good = tmp_path / "ok.json"
    good.write_text(json.dumps({"symbols": ["DOGE/USDT"]}), encoding="utf-8")
    assert read_watchlist(good) == ["DOGE/USDT"]


def test_stream_url_contains_both_streams_per_symbol():
    url = stream_url(spot_streams(["BTC/USDT", "ETH/USDT"], []))
    assert url.startswith("wss://data-stream.binance.vision/stream?streams=")
    for s in ("btcusdt", "ethusdt"):
        assert f"{s}@kline_1s" in url and f"{s}@depth20@1000ms" in url


def test_read_watchlist_rejects_malformed_shapes_and_entries(tmp_path):
    def rd(payload):
        f = tmp_path / "w.json"
        f.write_text(json.dumps(payload), encoding="utf-8")
        return read_watchlist(f)

    assert rd({"symbols": "BTC/USDT"}) == []
    assert rd({"symbols": {"BTC/USDT": 1}}) == []
    assert rd(["BTC/USDT"]) == []
    assert rd({"symbols": ["btc/usdt", "BTCUSDT", "DOGE/USDT", 5, None, "A/USDT", "BTC/USDT; rm", "BTC/USDT\n"]}) == ["DOGE/USDT"]
    assert rd({"symbols": ["DOGE/USDT", "1000SATS/USDT"]}) == ["DOGE/USDT", "1000SATS/USDT"]


def test_a_coin_with_a_name_in_another_script_is_a_coin(tmp_path):
    """2026-12-23: T01 held 币安人生/USDT and A005 dropped it from the watchlist, so its stop had no live price."""
    from agents.A005_Market_Data_Intelligence.core import symbols as sy

    path = tmp_path / "w.json"
    path.write_text(json.dumps({"symbols": ["币安人生/USDT", "BTC/USDT", "btc/usdt", "A&B/USDT", "../X/USDT", "BTC/USDT?x=1"]}), encoding="utf-8")
    assert sy.read_watchlist(path) == ["币安人生/USDT", "BTC/USDT"]
    url = sy.stream_url(sy.spot_streams(["币安人生/USDT"], []))
    assert url.isascii() and "usdt@kline_1s/" in url
