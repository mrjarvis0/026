"""Behavior tests for the WebSocket feed with a scripted fake socket (no network, no real sleeping)."""
import asyncio
import json

from websockets.exceptions import ConnectionClosed

from agents.A005_Market_Data_Intelligence.core.feed import run_feed
from agents.A005_Market_Data_Intelligence.core.state import MarketState


def _kline(t=10_000, c="100"):
    return json.dumps({"stream": "btcusdt@kline_1s", "data": {"s": "BTCUSDT",
        "k": {"t": t, "o": c, "h": c, "l": c, "c": c, "v": "1", "V": "0.5"}}})


def _depth():
    return json.dumps({"stream": "btcusdt@depth20@1000ms", "data": {"lastUpdateId": 1,
        "bids": [["99", "1"]], "asks": [["101", "1"]]}})


class FakeWS:
    """Plays `script` items: str -> returned, Exception instance -> raised, callable -> called."""
    def __init__(self, script):
        self.script, self.closed = list(script), False

    async def recv(self):
        if not self.script:
            await asyncio.Event().wait()  # block forever
        item = self.script.pop(0)
        if callable(item):
            item = item()
        if isinstance(item, BaseException):
            raise item
        return item

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        self.closed = True
        return False


class Connector:
    def __init__(self, *scripts, on_connect=None):
        self.scripts, self.urls, self.sockets, self.on_connect = list(scripts), [], [], on_connect

    def __call__(self, url):
        self.urls.append(url)
        if self.on_connect:
            self.on_connect(len(self.urls))
        ws = FakeWS(self.scripts.pop(0) if self.scripts else [])
        self.sockets.append(ws)
        return ws


def _closed():
    return ConnectionClosed(None, None)


async def _nosleep(_):
    return None


def _run(state, connect, stop, symbols=lambda: ["BTC/USDT"], **kw):
    async def go():
        kw.setdefault("sleep", _nosleep)
        await asyncio.wait_for(run_feed(state, symbols, stop, connect=connect, **kw), 5)
    asyncio.run(go())


def test_feed_applies_kline_and_depth():
    state, stop = MarketState(), asyncio.Event()
    seen = {}

    def snap():  # runs when the socket asks for the 3rd item
        seen["state"] = state.feed_state
        stop.set()
        return _closed()

    _run(state, Connector([_kline(), _depth(), snap]), stop, clock=lambda: 1_000.0)
    s = state.symbols["BTC/USDT"]
    assert [b.close for b in s.bars] == [100.0]
    assert s.book["bids"] == [(99.0, 1.0)] and s.book["asks"] == [(101.0, 1.0)]
    assert seen["state"] == "live"
    assert state.feed_state == "down"  # feed ended


def test_feed_reconnects_after_close_and_reports_state():
    state, stop, states, sleeps = MarketState(), asyncio.Event(), [], []

    def second(n):
        states.append((n, state.feed_state))

    async def sleep(d):
        sleeps.append(d)

    def stopper():
        states.append(("2nd-msg", state.feed_state))
        stop.set()
        return _closed()

    conn = Connector([_kline(), _closed()], [_kline(11_000), stopper], on_connect=second)
    _run(state, conn, stop, sleep=sleep)
    assert len(conn.urls) == 2
    assert states == [(1, "reconnecting"), (2, "reconnecting"), ("2nd-msg", "live")]
    assert sleeps == [1]  # connection 1 delivered a message -> backoff reset, 2**0
    assert state.feed_since is not None


def test_feed_backoff_grows_without_messages_and_caps():
    state, stop, sleeps = MarketState(), asyncio.Event(), []

    async def sleep(d):
        sleeps.append(d)
        if len(sleeps) == 7:
            stop.set()

    _run(state, Connector(*[[_closed()] for _ in range(8)]), stop, sleep=sleep)
    assert sleeps == [1, 2, 4, 8, 15, 15, 15]


def test_feed_survives_bad_message_and_connect_errors():
    state, stop = MarketState(), asyncio.Event()
    bad = json.dumps({"stream": "btcusdt@kline_1s", "data": {"k": {"t": 1}}})  # missing fields

    def fin():
        stop.set()
        return _closed()

    calls = []

    def connect(url):
        calls.append(url)
        if len(calls) == 1:
            raise OSError("boom")
        return FakeWS(["not json", json.dumps({"stream": "zzz@kline_1s", "data": {}}), bad, _kline(), fin])

    _run(state, connect, stop)
    assert len(calls) == 2  # bad messages did not drop the socket
    assert [b.close for b in state.symbols["BTC/USDT"].bars] == [100.0]
    assert state.bad_messages == 3


def test_feed_reconnects_when_symbol_list_changes():
    state, stop = MarketState(), asyncio.Event()
    syms = ["BTC/USDT"]

    def change():
        syms[:] = ["BTC/USDT", "ETH/USDT"]
        return _kline(11_000)

    def fin():
        stop.set()
        return _closed()

    conn = Connector([_kline(), change], [fin])
    _run(state, conn, stop, symbols=lambda: list(syms))
    assert len(conn.urls) == 2
    assert "ethusdt" not in conn.urls[0] and "ethusdt@kline_1s" in conn.urls[1]
    assert conn.sockets[0].closed


def test_feed_drops_silent_socket():
    state, stop = MarketState(), asyncio.Event()
    now = [1_000.0]

    def stall():  # socket goes quiet: time passes, recv times out
        now[0] += 11
        return TimeoutError()

    def fin():
        stop.set()
        return _closed()

    conn = Connector([_kline(), stall], [fin])
    _run(state, conn, stop, clock=lambda: now[0])
    assert len(conn.urls) == 2 and conn.sockets[0].closed
