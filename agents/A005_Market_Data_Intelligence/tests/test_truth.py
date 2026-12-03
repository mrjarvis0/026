"""B1: what was not observed is not reported (audit G1, G2, G5)."""
import random

from agents.A005_Market_Data_Intelligence.core import features as f
from agents.A005_Market_Data_Intelligence.core.snapshot import build_snapshot
from agents.A005_Market_Data_Intelligence.core.state import MarketState, SymbolState


def _k(t, c="100", v="1", V="0.5"):
    return {"t": t, "o": c, "h": c, "l": c, "c": c, "v": v, "V": V}


def _depth(s, now_ms, bid="99", ask="101"):
    s.on_depth([[bid, "1"]], [[ask, "1"]], now_ms)


def test_outage_does_not_manufacture_a_volume_burst():
    random.seed(1)
    s = SymbolState("BTC/USDT")
    for t in range(600):
        s.on_kline(_k(t * 1000, v=str(random.uniform(5, 15))), t * 1000)
    for t in range(890, 895):  # 290 s of nothing, then perfectly ordinary volume
        s.on_kline(_k(t * 1000, v="10"), t * 1000)
    bars = list(s.bars)
    assert len(bars) == 5  # the unobserved seconds were not filled in
    assert f.volume_burst_z(bars) is None
    assert f.realized_vol(bars, 60) is None and f.log_return(bars, 60) is None
    assert f.taker_buy_ratio(bars, 10) is None


def test_depth_outage_clears_the_spread_history():
    s = SymbolState("BTC/USDT")
    for i in range(100):
        _depth(s, i * 1000)
    _depth(s, 200_000)
    assert len(s.spreads) == 1


def _warm(m, sym, until_s):
    s = m.symbol(sym)
    for i in range(until_s):
        s.on_kline(_k(i * 1000, c=str(100 + (i % 3) * 0.1)), i * 1000 + 100)
        _depth(s, i * 1000 + 100)
    return s


def test_stale_depth_hides_the_book_but_not_the_price():
    m = MarketState()
    s = _warm(m, "BTC/USDT", 70)
    for i in range(70, 90):  # klines keep coming, depth stops
        s.on_kline(_k(i * 1000), i * 1000 + 100)
    row = build_snapshot(m, 90_000)["symbols"]["BTC/USDT"]
    assert row["price"] == 100.0 and row["stale_ms"] < 1000
    assert row["bid"] is None and row["ask"] is None and row["spread_bps"] is None
    assert row["imbalance_10"] is None and row["book"] == {"bids": [], "asks": []}
    assert row["depth_age_ms"] > 5000 and row["kline_age_ms"] < 1000


def test_stale_klines_hide_price_and_features_but_not_the_book():
    m = MarketState()
    s = _warm(m, "BTC/USDT", 70)
    for i in range(70, 90):  # depth keeps coming, klines stop
        _depth(s, i * 1000 + 100)
    row = build_snapshot(m, 90_000)["symbols"]["BTC/USDT"]
    assert row["bid"] == 99.0
    for key in ("price", "ret_1s", "ret_1m", "vol_1m", "taker_buy_ratio_10s", "volume_burst_z"):
        assert row[key] is None, key


def test_realized_vol_needs_the_whole_window():
    s = SymbolState("BTC/USDT")
    for i in range(30):
        s.on_kline(_k(i * 1000, c=str(100 + i % 2)), i * 1000)
    assert f.realized_vol(list(s.bars), 60) is None
    for i in range(30, 61):
        s.on_kline(_k(i * 1000, c=str(100 + i % 2)), i * 1000)
    assert f.realized_vol(list(s.bars), 60) > 0


def test_relative_strength_is_unknown_when_btc_is_stale():
    m = MarketState()
    _warm(m, "BTC/USDT", 70)
    eth = _warm(m, "ETH/USDT", 70)
    for i in range(70, 90):  # only ETH keeps updating
        eth.on_kline(_k(i * 1000), i * 1000 + 100)
    assert build_snapshot(m, 90_000)["symbols"]["ETH/USDT"]["rel_strength_vs_btc_1m"] is None
