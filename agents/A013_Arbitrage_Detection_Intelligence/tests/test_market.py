import time

import pytest

from agents.A013_Arbitrage_Detection_Intelligence import cli
from agents.A013_Arbitrage_Detection_Intelligence.core.market import Market
from agents.A013_Arbitrage_Detection_Intelligence.core.types import Quote

NOW = 1_000_000.0                      # seconds; the fake clock
NOW_MS = int(NOW * 1000)
CFG = {"exchanges": {"gate": {"ccxt_id": "gate"}, "xt": {"ccxt_id": "xt", "bids_asks": True}},
       "watch_only": ["binance"], "min_quote_volume": 200_000, "max_quote_age_s": 30, "taker_default": 0.002,
       "price_deadline_s": 0.3, "load_deadline_s": 0.3}


def tick(bid, ask, vol=1_000_000, ts=None):
    return {"bid": bid, "ask": ask, "quoteVolume": vol, "timestamp": ts}


class FakeCcxt:
    def __init__(self, tickers=None, bids_asks=None, currencies=None, books=None, markets=None, ohlcv=None):
        self.tickers, self.bids_asks_data, self.currencies = tickers or {}, bids_asks or {}, currencies or {}
        self.books, self.markets, self.ohlcv_data = books or {}, markets or {}, ohlcv or []
        self.down = False
        self.load_fails = False
        self.ticker_calls = 0
        self.delay = 0.0
        self.load_delay = 0.0

    def load_markets(self):
        time.sleep(self.load_delay)
        if self.load_fails:
            raise ConnectionError("down")
        return self.markets

    def fetch_tickers(self):
        self.ticker_calls += 1
        time.sleep(self.delay)
        if self.down:
            raise ConnectionError("down")
        return self.tickers

    def fetch_bids_asks(self):
        return self.bids_asks_data

    def fetch_currencies(self):
        if self.down:
            raise ConnectionError("down")
        return self.currencies

    def fetch_order_book(self, symbol, limit=None):
        return self.books[symbol]

    def market(self, symbol):
        return self.markets[symbol]

    def fetch_ohlcv(self, symbol, timeframe, since, limit):
        return self.ohlcv_data


def make(fakes, clock=lambda: NOW):
    return Market(CFG, factory=lambda ccxt_id: fakes[ccxt_id], clock=clock)


def test_load_returns_ids_that_loaded():
    fakes = {"gate": FakeCcxt(), "xt": FakeCcxt(), "binance": FakeCcxt()}
    fakes["xt"].load_fails = True
    assert make(fakes).load() == ["gate", "binance"]


def test_slow_load_does_not_hold_startup():
    fakes = {"gate": FakeCcxt(), "xt": FakeCcxt(), "binance": FakeCcxt()}
    fakes["xt"].load_delay = 1.0                     # gate took 250 s on 2026-12-19
    started = time.time()
    loaded = make(fakes).load()
    assert time.time() - started < 0.8
    assert loaded == ["gate", "binance"]


def test_prices_leaves_a_still_loading_exchange_alone_then_uses_it():
    fakes = {"gate": FakeCcxt(), "xt": FakeCcxt(), "binance": FakeCcxt()}
    fakes["xt"].load_delay = 1.0
    market = make(fakes)
    market.load()
    _, failed = market.prices()
    assert failed == ["xt"] and fakes["xt"].ticker_calls == 0       # no second load, no back-off
    time.sleep(1.2)                                                  # its background load has finished
    _, failed = market.prices()
    assert failed == [] and fakes["xt"].ticker_calls == 1


def test_prices_filters_volume_and_quote_currency():
    gate = FakeCcxt(tickers={"BTC/USDT": tick(100, 101), "DOGE/USDT": tick(1, 1.1, vol=1000),
                             "ETH/BTC": tick(1, 2), "BTC/USDT:USDT": tick(100, 101)})
    prices, failed = make({"gate": gate, "xt": FakeCcxt(), "binance": FakeCcxt()}).prices()
    assert failed == [] and prices["gate"] == {"BTC/USDT": Quote(100, 101, 1_000_000)}


def test_prices_skip_zero_crossed_and_stale_quotes():
    gate = FakeCcxt(tickers={
        "ZERO/USDT": tick(0, 1), "NONE/USDT": tick(1, None), "CROSSED/USDT": tick(2, 1),
        "STALE/USDT": tick(1, 2, ts=NOW_MS - 60_000), "FRESH/USDT": tick(1, 2, ts=NOW_MS - 5_000),
        "NOTS/USDT": tick(1, 2)})
    prices, _ = make({"gate": gate, "xt": FakeCcxt(), "binance": FakeCcxt()}).prices()
    assert set(prices["gate"]) == {"FRESH/USDT", "NOTS/USDT"}


def test_xt_uses_bids_asks():
    xt = FakeCcxt(tickers={"CKB/USDT": {"bid": None, "ask": None, "quoteVolume": 500_000, "timestamp": None},
                           "NOBOOK/USDT": {"bid": None, "ask": None, "quoteVolume": 500_000, "timestamp": None}},
                  bids_asks={"CKB/USDT": {"bid": 0.01, "ask": 0.011, "timestamp": None}})
    prices, _ = make({"gate": FakeCcxt(), "xt": xt, "binance": FakeCcxt()}).prices()
    assert prices["xt"] == {"CKB/USDT": Quote(0.01, 0.011, 500_000)}


def test_failed_exchange_listed_not_raised():
    gate = FakeCcxt(tickers={"BTC/USDT": tick(100, 101)})
    xt = FakeCcxt()
    xt.down = True
    prices, failed = make({"gate": gate, "xt": xt, "binance": FakeCcxt()}).prices()
    assert failed == ["xt"] and "gate" in prices


def test_slow_exchange_does_not_stall_prices():
    gate = FakeCcxt(tickers={"BTC/USDT": tick(100, 101)})
    xt = FakeCcxt()
    xt.delay = 2.0                                   # a dead exchange sitting on its timeout
    market = make({"gate": gate, "xt": xt, "binance": FakeCcxt()})
    started = time.time()
    prices, failed = market.prices()
    assert time.time() - started < 1.0
    assert failed == ["xt"] and "gate" in prices


def test_failed_exchange_is_skipped_during_backoff_then_retried():
    xt = FakeCcxt()
    xt.down = True
    clock = {"t": NOW}
    market = make({"gate": FakeCcxt(), "xt": xt, "binance": FakeCcxt()}, clock=lambda: clock["t"])
    market.prices()
    calls = xt.ticker_calls
    clock["t"] = NOW + 10
    _, failed = market.prices()
    assert failed == ["xt"] and xt.ticker_calls == calls            # still failed, not hit again
    clock["t"] = NOW + 61
    xt.down = False
    _, failed = market.prices()
    assert failed == [] and xt.ticker_calls == calls + 1             # retried and recovered


def test_repeated_failures_back_off_longer():
    xt = FakeCcxt()
    xt.down = True
    clock = {"t": NOW}
    market = make({"gate": FakeCcxt(), "xt": xt, "binance": FakeCcxt()}, clock=lambda: clock["t"])
    market.prices()                                   # 1st failure: wait 60 s
    clock["t"] = NOW + 61
    market.prices()                                   # 2nd failure: wait 120 s
    calls = xt.ticker_calls
    clock["t"] = NOW + 61 + 100
    market.prices()
    assert xt.ticker_calls == calls                   # still inside the longer wait
    clock["t"] = NOW + 61 + 121
    market.prices()
    assert xt.ticker_calls == calls + 1


def test_wallets_normalised_per_exchange_and_failures_omitted():
    gate = FakeCcxt(currencies={"API3": {"networks": {"ERC20": {
        "deposit": True, "withdraw": True, "fee": None, "info": {"addr": "0xabc"}}}}})
    xt = FakeCcxt()
    xt.down = True
    wallets = make({"gate": gate, "xt": xt, "binance": FakeCcxt()}).wallets()
    assert set(wallets) == {"gate"}
    assert wallets["gate"]["API3"]["ERC20"]["contract"] == "0xabc"


def test_book_levels_trimmed_to_pairs():
    gate = FakeCcxt(books={"CKB/USDT": {"bids": [[0.9, 5, 99]], "asks": [[1.0, 6, 99], [1.1, 7, 99]]}})
    book = make({"gate": gate, "xt": FakeCcxt(), "binance": FakeCcxt()}).book("gate", "CKB/USDT")
    assert book == {"bids": [[0.9, 5]], "asks": [[1.0, 6], [1.1, 7]], "at": NOW}


def test_taker_falls_back_to_default():
    gate = FakeCcxt(markets={"A/USDT": {"taker": 0.001}, "B/USDT": {"taker": None}})
    market = make({"gate": gate, "xt": FakeCcxt(), "binance": FakeCcxt()})
    assert market.taker("gate", "A/USDT") == 0.001
    assert market.taker("gate", "B/USDT") == 0.002
    assert market.taker("gate", "MISSING/USDT") == 0.002


def test_symbols_loads_markets_on_demand():
    class Lazy(FakeCcxt):
        def __init__(self):
            super().__init__()
            self.markets = None                       # not loaded yet, as in the history command

        def load_markets(self):
            self.markets = {"A/USDT": {}}
            return self.markets
    assert make({"gate": Lazy(), "xt": FakeCcxt(), "binance": FakeCcxt()}).symbols("gate") == {"A/USDT"}


def test_symbols_and_ohlcv_delegate():
    gate = FakeCcxt(markets={"A/USDT": {}, "B/USDT": {}}, ohlcv=[[1, 2, 3, 4, 5, 6]])
    market = make({"gate": gate, "xt": FakeCcxt(), "binance": FakeCcxt()})
    assert market.symbols("gate") == {"A/USDT", "B/USDT"}
    assert market.ohlcv("gate", "A/USDT", 0) == [[1, 2, 3, 4, 5, 6]]


class _StubMarket:
    def __init__(self, loaded):
        self._loaded = loaded

    def load(self):
        return self._loaded


@pytest.mark.parametrize("loaded, code", [
    (["gate", "kucoin", "bitget", "htx", "binance"], 0),
    (["gate", "kucoin", "binance", "okx"], 1),
])
def test_doctor_live_needs_four_of_six_verifiable(monkeypatch, capsys, loaded, code):
    monkeypatch.setattr(cli, "_make_market", lambda: _StubMarket(loaded))
    assert cli.doctor(live=True) == code
    assert "verifiable reachable:" in capsys.readouterr().out
