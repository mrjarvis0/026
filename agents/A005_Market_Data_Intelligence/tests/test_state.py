"""Behavior tests for the ring-buffer market state."""
from agents.A005_Market_Data_Intelligence.core.state import MarketState, SymbolState


def _k(t, c="100", v="1", V="0.5"):
    return {"t": t, "o": c, "h": c, "l": c, "c": c, "v": v, "V": V}


def test_gap_is_filled_with_flat_zero_volume_bars():
    s = SymbolState("BTC/USDT")
    s.on_kline(_k(10_000, c="100"), 10_500)
    s.on_kline(_k(13_000, c="101"), 13_500)
    assert [b.ts for b in s.bars] == [10_000, 11_000, 12_000, 13_000]
    for b in list(s.bars)[1:3]:
        assert (b.open, b.high, b.low, b.close) == (100.0, 100.0, 100.0, 100.0)
        assert b.volume == 0 and b.taker_buy == 0
    assert s.bars[-1].close == 101.0


def test_older_kline_ignored():
    s = SymbolState("BTC/USDT")
    s.on_kline(_k(10_000, c="100"), 10_500)
    s.on_kline(_k(11_000, c="101"), 11_500)
    s.on_kline(_k(9_000, c="50"), 11_600)
    assert [b.ts for b in s.bars] == [10_000, 11_000]
    assert s.bars[-1].close == 101.0


def test_same_second_update_replaces_last_bar():
    s = SymbolState("BTC/USDT")
    s.on_kline(_k(10_000, c="100"), 10_100)
    s.on_kline(_k(10_000, c="102"), 10_900)
    assert len(s.bars) == 1 and s.bars[0].close == 102.0


def test_ring_buffer_caps_at_maxlen():
    s = SymbolState("BTC/USDT", maxlen=5)
    for i in range(20):
        s.on_kline(_k(i * 1000), i * 1000 + 500)
    assert len(s.bars) == 5
    assert s.bars[-1].ts == 19_000 and s.bars[0].ts == 15_000


def test_bars_stay_contiguous_after_gaps():
    s = SymbolState("BTC/USDT")
    for t in [0, 1000, 5000, 6000, 6000, 3000, 9000, 10_000, 4_000_000]:
        s.on_kline(_k(t), t + 100)
    bars = list(s.bars)
    assert all(b.ts - a.ts == 1000 for a, b in zip(bars, bars[1:]))
    assert len(bars) <= 900 and bars[-1].ts == 4_000_000


def test_depth_parses_strings_and_stamps_message_time():
    s = SymbolState("BTC/USDT")
    s.on_depth([["99.5", "2"], ["99.4", "1"]], [["100.5", "3"]], 5_000)
    assert s.book["bids"] == [(99.5, 2.0), (99.4, 1.0)]
    assert s.book["asks"] == [(100.5, 3.0)]
    assert s.last_msg_ms == 5_000
    assert len(s.spreads) == 1


def test_spreads_sampled_once_per_second():
    s = SymbolState("BTC/USDT")
    for now in (5_000, 5_300, 5_900, 6_100):
        s.on_depth([["99", "1"]], [["101", "1"]], now)
    assert len(s.spreads) == 2


def test_market_state_symbol_and_set_symbols():
    m = MarketState()
    assert m.feed_state == "down" and m.feed_since is None
    a = m.symbol("BTC/USDT")
    assert m.symbol("BTC/USDT") is a
    m.symbol("ETH/USDT")
    m.set_symbols(["ETH/USDT"])
    assert list(m.symbols) == ["ETH/USDT"]
