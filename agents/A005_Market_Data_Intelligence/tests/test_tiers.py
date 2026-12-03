"""B2: Top-N get a light view; only the selected coins (+ BTC as benchmark) get full data."""
import json

from agents.A005_Market_Data_Intelligence.core.events import load_config
from agents.A005_Market_Data_Intelligence.core.snapshot import build_snapshot
from agents.A005_Market_Data_Intelligence.core.state import MarketState
from agents.A005_Market_Data_Intelligence.core.symbols import pick_full, spot_streams


def _tick(c, o="100", h="120", low="90", q="5000"):
    return {"c": c, "o": o, "h": h, "l": low, "q": q}


def test_full_set_is_btc_plus_selected_then_watchlist_capped():
    assert pick_full([], [], 5) == ["BTC/USDT"]
    got = pick_full(["SOL/USDT"], ["ETH/USDT", "SOL/USDT", "XRP/USDT"], 2)
    assert got == ["BTC/USDT", "SOL/USDT", "ETH/USDT"]  # the operator's pick comes first
    assert pick_full(["BTC/USDT"], [], 5) == ["BTC/USDT"]


def test_only_full_symbols_get_heavy_streams():
    streams = spot_streams(["BTC/USDT"], ["BTC/USDT", "ETH/USDT"])
    assert streams == ["btcusdt@kline_1s", "btcusdt@depth20@1000ms", "btcusdt@aggTrade",
                       "btcusdt@miniTicker", "ethusdt@miniTicker"]


def test_config_asks_for_top_50_and_caps_full():
    cfg = load_config()
    assert cfg["top_n"] == 50 and cfg["full_max"] == 5


def _light_market():
    m = MarketState()
    m.feed_state = "live"
    m.set_light(["ETH/USDT"])
    return m, m.light["ETH/USDT"]


def _row(m, now_ms):
    return build_snapshot(m, now_ms)["light"]["ETH/USDT"]


def test_light_row_reports_price_and_direction_only_once_observed():
    m, eth = _light_market()
    eth.on_ticker(_tick("110"), 1_000)
    row = _row(m, 1_500)
    assert row["price"] == 110.0 and row["change_24h_pct"] == 10.0
    assert row["change_1m_pct"] is None and row["direction"] is None  # not a minute of history yet
    assert row["high_24h"] == 120.0 and row["quote_volume_24h"] == 5000.0
    for i in range(1, 62):
        eth.on_ticker(_tick(str(110 + i * 0.1)), 1_000 + i * 1000)
    row = _row(m, 62_000)
    assert row["direction"] == "up" and row["change_1m_pct"] > 0
    assert "book" not in row


def test_a_quiet_coin_on_a_live_connection_keeps_its_price():
    """miniTicker is pushed on change only; gaps of 40 s were measured on healthy top-50 symbols."""
    m, eth = _light_market()
    for i in range(0, 100):  # one update every 3 s for 5 minutes
        eth.on_ticker(_tick("100"), i * 3000)
    assert _row(m, 297_500)["direction"] == "flat"
    assert _row(m, 297_000 + 40_000)["price"] == 100.0
    assert _row(m, 297_000 + 61_000)["price"] is None  # too long: no longer taken on trust


def test_light_values_are_unknown_while_the_connection_is_down_and_history_restarts():
    m, eth = _light_market()
    for i in range(70):
        eth.on_ticker(_tick("100"), i * 1000)
    m.feed_state = "reconnecting"
    row = _row(m, 70_000)
    assert row["price"] is None and row["direction"] is None
    m.forget_light_history()  # what the daemon does while the feed is not live
    m.feed_state = "live"
    eth.on_ticker(_tick("200"), 75_000)
    row = _row(m, 75_500)
    assert row["price"] == 200.0 and row["change_1m_pct"] is None  # not compared across the outage


def test_set_symbols_shows_a_new_full_symbol_as_unknown_at_once():
    m = MarketState()
    m.set_symbols(["SOL/USDT"])
    row = build_snapshot(m, 1_000)["symbols"]["SOL/USDT"]
    assert row["price"] is None and row["stale_ms"] is None
    json.dumps(row)
