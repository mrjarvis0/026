"""Behavior tests for symbol selection (no network: `fetch` is injected)."""
import json

from agents.A005_Market_Data_Intelligence.core.symbols import merged, read_watchlist, stream_url, top_by_volume


def _t(sym, vol):
    return {"symbol": sym, "quoteVolume": str(vol)}


def test_top_by_volume_filters_and_orders():
    rows = [
        _t("BTCUPUSDT", 9e9),      # leveraged token
        _t("USDCUSDT", 8e9),       # stable-vs-stable
        _t("ETHBTC", 7e9),         # not USDT
        _t("ETHUSDT", 3e9),
        _t("BTCUSDT", 5e9),
        _t("SOLUSDT", 1e9),
        _t("XRPUSDT", 0.5e9),
    ]
    assert top_by_volume(3, fetch=lambda: rows) == ["BTC/USDT", "ETH/USDT", "SOL/USDT"]
    assert top_by_volume(2, fetch=lambda: rows) == ["BTC/USDT", "ETH/USDT"]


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
    url = stream_url(["BTC/USDT", "ETH/USDT"])
    assert url.startswith("wss://stream.binance.com:9443/stream?streams=")
    for s in ("btcusdt", "ethusdt"):
        assert f"{s}@kline_1s" in url and f"{s}@depth20@1000ms" in url
