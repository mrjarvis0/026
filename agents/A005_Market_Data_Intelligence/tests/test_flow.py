"""E3: signed trade flow (buy minus sell) and large prints for full-tier coins.

aggTrade ids are consecutive per symbol, so a missing id proves trades were missed."""
from agents.A005_Market_Data_Intelligence.core.feed import spot_apply
from agents.A005_Market_Data_Intelligence.core.snapshot import build_snapshot
from agents.A005_Market_Data_Intelligence.core.state import MarketState
from agents.A005_Market_Data_Intelligence.core.symbols import spot_streams


def _trade(i, ms, price="100", qty="1", sell=False):
    return {"e": "aggTrade", "a": i, "p": price, "q": qty, "T": ms, "m": sell}


def _market():
    m = MarketState()
    m.set_symbols(["BTC/USDT"])
    return m


def _flow(m, now_ms):
    return build_snapshot(m, now_ms)["symbols"]["BTC/USDT"]["flow"]


def test_full_symbols_subscribe_to_trades():
    assert "btcusdt@aggTrade" in spot_streams(["BTC/USDT"], [])
    assert "ethusdt@aggTrade" not in spot_streams([], ["ETH/USDT"])


def test_buyer_taker_adds_and_seller_taker_subtracts():
    m, apply = _market(), None
    apply = spot_apply(m)
    apply("btcusdt@aggTrade", _trade(1, 1_000, qty="3"), 1_000)
    apply("btcusdt@aggTrade", _trade(2, 2_000, qty="1", sell=True), 2_000)
    flow = _flow(m, 3_000)
    assert flow["cvd_usd"] == 200.0 and flow["observed_s"] == 2
    assert flow["delta_1m_usd"] is None  # not a minute observed yet


def test_minute_delta_needs_a_minute_and_uses_only_that_minute():
    m = _market()
    s = m.symbols["BTC/USDT"]
    for i in range(1, 131):
        s.on_trade(_trade(i, i * 1000, sell=i <= 70), i * 1000)  # first 70 s selling, then buying
    flow = _flow(m, 130_500)
    assert flow["delta_1m_usd"] == 6000.0  # the last 60 s are all buys
    assert flow["cvd_usd"] == -1000.0 and flow["delta_5m_usd"] is None


def test_a_missing_trade_id_restarts_the_flow():
    m = _market()
    s = m.symbols["BTC/USDT"]
    s.on_trade(_trade(1, 1_000, qty="50"), 1_000)
    s.on_trade(_trade(5, 2_000), 2_000)  # ids 2-4 never arrived
    flow = _flow(m, 2_500)
    assert flow["cvd_usd"] == 100.0 and flow["observed_s"] == 0


def test_large_prints_are_listed_newest_first_and_capped():
    m = _market()
    s = m.symbols["BTC/USDT"]
    for i in range(1, 16):
        s.on_trade(_trade(i, i * 1000, price="50000", qty="3", sell=i % 2 == 0), i * 1000)  # $150k each
    s.on_trade(_trade(16, 16_000, price="50000", qty="0.01"), 16_000)  # $500: not large
    big = _flow(m, 16_500)["large_trades"]
    assert len(big) == 10 and big[0] == {"ms": 15_000, "side": "buy", "price": 50000.0, "qty": 3.0, "usd": 150000.0}
    assert big[1]["side"] == "sell"


def test_no_flow_while_the_symbol_has_gone_quiet_on_every_stream():
    m = _market()
    m.symbols["BTC/USDT"].on_trade(_trade(1, 1_000), 1_000)
    assert _flow(m, 20_000) is None  # no stream for this symbol is alive: nothing is claimed
