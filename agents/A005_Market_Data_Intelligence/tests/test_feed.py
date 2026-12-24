"""Behavior tests for the WebSocket feed with a scripted fake socket (no network, no real sleeping)."""
import asyncio
import json

from websockets.exceptions import ConnectionClosed

from agents.A005_Market_Data_Intelligence.core.feed import run_feed, spot_apply
from agents.A005_Market_Data_Intelligence.core.state import MarketState
from agents.A005_Market_Data_Intelligence.core.symbols import spot_streams


def _kline(t=10_000, c="100"):
    return json.dumps({"stream": "btcusdt@kline_1s", "data": {"s": "BTCUSDT",
        "k": {"t": t, "o": c, "h": c, "l": c, "c": c, "v": "1", "V": "0.5"}}})


def _depth():
    return json.dumps({"stream": "btcusdt@depth20@1000ms", "data": {"lastUpdateId": 1,
        "bids": [["99", "1"]], "asks": [["101", "1"]]}})


class FakeWS:
    """Plays `script` items: str -> returned, Exception instance -> raised, callable -> called."""
    def __init__(self, script):
        self.script, self.closed, self.sent = list(script), False, []

    async def send(self, text):
        self.sent.append(json.loads(text))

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


def _streams(state, symbols):
    """What the daemon does: keep the state's symbol set and the wanted streams in step."""
    def get():
        names = symbols()
        state.set_symbols(names)
        return spot_streams(names, [])
    return get


def _feed(state, stop, symbols=lambda: ["BTC/USDT"], **kw):
    return run_feed(state, _streams(state, symbols), stop, apply=spot_apply(state), **kw)


def _run(state, connect, stop, symbols=lambda: ["BTC/USDT"], **kw):
    async def go():
        kw.setdefault("sleep", _nosleep)
        await asyncio.wait_for(_feed(state, stop, symbols, connect=connect, **kw), 5)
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


def test_symbol_change_subscribes_on_the_open_socket():
    state, stop = MarketState(), asyncio.Event()
    syms, now = ["BTC/USDT"], [1_000.0]

    def change(to):
        def step():
            syms[:] = to
            now[0] += 1.5  # the symbol check is rate-limited to ~1/s
            return _kline(11_000)
        return step

    def fin():
        stop.set()
        return _closed()

    ack = json.dumps({"result": None, "id": 1})
    conn = Connector([_kline(), change(["BTC/USDT", "ETH/USDT"]), ack, change(["BTC/USDT"]), _kline(12_000), fin])
    _run(state, conn, stop, symbols=lambda: list(syms), clock=lambda: now[0])
    assert len(conn.urls) == 1 and "ethusdt" not in conn.urls[0]  # no reconnect: BTC keeps its history
    sent = conn.sockets[0].sent
    assert [m["method"] for m in sent] == ["SUBSCRIBE", "UNSUBSCRIBE"]
    assert sent[0]["params"] == ["ethusdt@aggTrade", "ethusdt@depth20@1000ms", "ethusdt@kline_1s"]
    assert sent[1]["params"] == sent[0]["params"] and sent[0]["id"] != sent[1]["id"]
    assert state.bad_messages == 0  # the acknowledgement is not a bad message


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


def test_backoff_resets_after_a_connection_that_delivered_a_message():
    state, stop, sleeps = MarketState(), asyncio.Event(), []

    async def sleep(d):
        sleeps.append(d)
        if len(sleeps) == 3:
            stop.set()

    # fail, fail, message-then-close: the third delay must restart at 2**0
    _run(state, Connector([_closed()], [_closed()], [_kline(), _closed()], [_closed()]), stop, sleep=sleep)
    assert sleeps == [1, 2, 1]


def test_symbol_check_is_rate_limited():
    state, stop, calls = MarketState(), asyncio.Event(), []

    def syms():
        calls.append(1)
        return ["BTC/USDT"]

    def fin():
        stop.set()
        return _closed()

    _run(state, Connector([_kline(10_000 + 1000 * i) for i in range(20)] + [fin]), stop, symbols=syms,
         clock=lambda: 1_000.0)
    assert len(calls) <= 2  # one per connect, not one per message


def test_get_symbols_error_keeps_previous_list_and_connection():
    state, stop, now, n = MarketState(), asyncio.Event(), [1_000.0], [0]

    def syms():
        n[0] += 1
        if n[0] > 1:
            raise RuntimeError("cache broke")
        return ["BTC/USDT"]

    def tick():
        now[0] += 1.5
        return _kline(11_000)

    def fin():
        stop.set()
        return _closed()

    conn = Connector([_kline(), tick, _kline(12_000), fin])
    _run(state, conn, stop, symbols=syms, clock=lambda: now[0])
    assert len(conn.urls) == 1  # not treated as a lost connection
    assert state.symbol_errors >= 1
    assert [b.close for b in state.symbols["BTC/USDT"].bars][-1] == 100.0


def test_get_symbols_error_before_first_connect_does_not_kill_feed():
    state, stop, n = MarketState(), asyncio.Event(), [0]

    def syms():
        n[0] += 1
        if n[0] == 1:
            raise RuntimeError("boom")
        return ["BTC/USDT"]

    def fin():
        stop.set()
        return _closed()

    conn = Connector([_kline(), fin])
    _run(state, conn, stop, symbols=syms)
    assert len(conn.urls) == 1 and state.symbol_errors == 1


async def _until(cond, timeout=2.0):
    end = asyncio.get_running_loop().time() + timeout
    while not cond():
        assert asyncio.get_running_loop().time() < end, "condition never became true"
        await asyncio.sleep(0.01)


def test_stop_while_socket_is_idle_closes_it_and_exits(monkeypatch):
    from agents.A005_Market_Data_Intelligence.core import feed
    monkeypatch.setattr(feed, "POLL_S", 0.05)

    async def go():
        state, stop = MarketState(), asyncio.Event()
        conn = Connector([_kline()])  # then recv blocks forever
        task = asyncio.ensure_future(_feed(state, stop, connect=conn))
        await _until(lambda: state.feed_state == "live")
        stop.set()
        await asyncio.wait_for(task, 1.0)
        assert conn.sockets[0].closed and state.feed_state == "down" and len(conn.urls) == 1

    asyncio.run(go())


def test_stop_during_backoff_wakes_immediately_without_reconnecting():
    async def slow_sleep(d):
        await asyncio.sleep(30)

    async def go():
        state, stop = MarketState(), asyncio.Event()
        conn = Connector([_closed()])
        task = asyncio.ensure_future(_feed(state, stop, connect=conn, sleep=slow_sleep))
        await _until(lambda: conn.sockets and conn.sockets[0].closed)
        await asyncio.sleep(0.05)  # now inside the backoff pause
        assert not task.done()
        stop.set()
        await asyncio.wait_for(task, 0.5)
        assert len(conn.urls) == 1 and state.feed_state == "down"

    asyncio.run(go())


# --- B0: connectivity ---------------------------------------------------------

def test_failed_endpoint_rotates_to_the_next_one():
    state, stop = MarketState(), asyncio.Event()

    def fin():
        stop.set()
        return _closed()

    urls = []

    def connect(url):
        urls.append(url)
        if len(urls) == 1:
            raise TimeoutError("timed out during opening handshake")
        return FakeWS([_kline(), fin])

    _run(state, connect, stop, endpoints=["wss://a/stream?streams=", "wss://b/stream?streams="])
    assert [u.split("?")[0] for u in urls] == ["wss://a/stream", "wss://b/stream"]


def test_working_endpoint_is_kept_across_reconnects():
    state, stop = MarketState(), asyncio.Event()

    def fin():
        stop.set()
        return _closed()

    conn = Connector([_kline(), _closed()], [fin])
    _run(state, conn, stop, endpoints=["wss://a/stream?streams=", "wss://b/stream?streams="])
    assert all(u.startswith("wss://a/") for u in conn.urls) and len(conn.urls) == 2


def test_default_endpoints_and_handshake_timeout():
    from agents.A005_Market_Data_Intelligence.core import feed
    from agents.A005_Market_Data_Intelligence.core.symbols import SPOT_ENDPOINTS
    assert SPOT_ENDPOINTS[0].startswith("wss://data-stream.binance.vision/")
    assert SPOT_ENDPOINTS[1].startswith("wss://stream.binance.com:443/")
    assert feed.CONNECT.keywords["open_timeout"] >= 20  # measured: 13 s handshake on this network


def test_a_message_for_a_coin_just_dropped_is_no_error():
    """2026-12-23: every change of the watched coins logged "bad feed message dropped: KeyError"."""
    state = MarketState()
    state.set_symbols(["BTC/USDT", "MEME/USDT"])
    state.set_symbols(["BTC/USDT"])
    apply = spot_apply(state)
    for kind in ("miniTicker", "aggTrade", "kline_1s", "depth20@100ms"):
        apply(f"memeusdt@{kind}", {}, 1)
    for stream in ("neverseenusdt@kline_1s", "btcusdt@nonsense"):
        try:
            apply(stream, {}, 1)
        except (KeyError, ValueError):
            continue
        raise AssertionError(f"{stream} was accepted")

