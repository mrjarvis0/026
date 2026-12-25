"""Behavior tests for the daemon loop and CLI: scripted fake socket, real (short) clock, tmp dirs."""
import asyncio
import json
import time

import pytest

from agents.A005_Market_Data_Intelligence import cli
from agents.A005_Market_Data_Intelligence.core import daemon
from agents.A005_Market_Data_Intelligence.core.daemon import run_daemon
from agents.A005_Market_Data_Intelligence.core.lock import acquire_lock
from agents.A005_Market_Data_Intelligence.tests.test_feed import Connector, _depth

FAST = {"refresh_symbols_min": 0.005}  # 0.3 s, so refresh behaviour is testable in real time


def _bar(i, vol, pair="btcusdt"):
    return json.dumps({"stream": f"{pair}@kline_1s", "data": {"s": pair.upper(), "k": {
        "t": 1_000_000 + i * 1000, "o": "100", "h": "100", "l": "100", "c": "100",
        "v": str(vol), "V": "0.5"}}})


def _burst_script(pair="btcusdt"):
    return ([_bar(i, 1 + i % 2, pair) for i in range(300)] + [_bar(300 + i, 100, pair) for i in range(5)]
            + ([_depth()] if pair == "btcusdt" else []))


async def _until(cond, timeout=5.0):
    end = time.monotonic() + timeout
    while not cond():
        assert time.monotonic() < end, "condition not reached in time"
        await asyncio.sleep(0.01)


def _run(driver, **kw):
    async def go():
        stop = asyncio.Event()
        task = asyncio.create_task(run_daemon(stop, **kw))
        try:
            await asyncio.wait_for(driver(stop), 10)
        finally:
            stop.set()
            await asyncio.wait_for(task, 10)
    asyncio.run(go())


def test_daemon_writes_snapshot_each_tick_and_events_on_burst(tmp_path):
    snap, logs = tmp_path / "live.json", tmp_path / "events"
    files = lambda: sorted(logs.glob("*-a005.json")) if logs.exists() else []

    async def driver(stop):
        await _until(lambda: files())
        await asyncio.sleep(0.2)  # several more ticks: the burst holds, so no second event

    _run(driver, symbols=["BTC/USDT"], connect=Connector(_burst_script()), snapshot_path=snap,
         log_dir=logs, interval_s=0.02)
    assert len(files()) == 1
    events = json.loads(files()[0].read_text(encoding="utf-8"))
    assert [e["event_type"] for e in events] == ["VOLUME_BURST"] and events[0]["symbol"] == "BTC/USDT"
    live = json.loads(snap.read_text(encoding="utf-8"))
    assert live["schema"] == 1 and "BTC/USDT" in live["symbols"]
    assert live["symbols"]["BTC/USDT"]["volume_burst_z"] >= 5
    assert live["feed"]["state"] == "down"  # the final snapshot after stop() says so honestly


def test_daemon_survives_a_failing_tick(tmp_path, monkeypatch):
    snap, calls, real = tmp_path / "live.json", [], daemon.build_snapshot

    def flaky(state, now_ms):
        calls.append(1)
        if len(calls) == 2:
            raise RuntimeError("boom")
        return real(state, now_ms)

    monkeypatch.setattr(daemon, "build_snapshot", flaky)

    async def driver(stop):
        await _until(lambda: len(calls) >= 4)  # kept ticking past the failure
        await _until(snap.exists)

    _run(driver, symbols=["BTC/USDT"], connect=Connector(_burst_script()), snapshot_path=snap,
         log_dir=tmp_path / "events", interval_s=0.02)
    assert json.loads(snap.read_text(encoding="utf-8"))["schema"] == 1


def test_symbol_refresh_failure_keeps_previous_list(tmp_path):
    phase, fails = ["ok"], []

    def refresh():
        if phase[0] == "down":
            fails.append(1)
            raise RuntimeError("REST down")
        return ["BTC/USDT"] if phase[0] == "ok" else ["BTC/USDT", "ETH/USDT"]

    conn = Connector(_burst_script())

    async def driver(stop):
        await _until(lambda: len(conn.urls) >= 1)
        phase[0] = "down"
        await _until(lambda: len(fails) >= 2)  # REST failed, and was retried
        await asyncio.sleep(1.3)  # longer than the feed's 1 s symbol check
        assert len(conn.urls) == 1 and "ethusdt" not in conn.urls[0]  # previous list kept, no reconnect
        live = json.loads((tmp_path / "live.json").read_text(encoding="utf-8"))
        assert live["feed"]["state"] == "live" and list(live["symbols"]) == ["BTC/USDT"]
        phase[0] = "back"
        # next successful refresh is applied on the same socket; ETH is light-only (not selected)
        await _until(lambda: conn.sockets[0].sent)
        assert conn.sockets[0].sent[0]["params"] == ["ethusdt@miniTicker"]

    _run(driver, refresh=refresh, config=FAST, connect=conn, snapshot_path=tmp_path / "live.json",
         log_dir=tmp_path / "events", interval_s=0.02, watchlist_path=tmp_path / "wl.json")


def test_empty_top_n_is_treated_as_a_failed_refresh(tmp_path):
    phase, calls = ["ok"], []

    def refresh():
        calls.append(phase[0])
        return ["BTC/USDT"] if phase[0] == "ok" else []  # a 200 with no usable rows: no exception

    conn = Connector(_burst_script())

    async def driver(stop):
        await _until(lambda: len(conn.urls) >= 1)
        phase[0] = "empty"
        await _until(lambda: calls.count("empty") >= 2)  # retried on the short schedule, not in 60 min
        await asyncio.sleep(1.3)
        assert len(conn.urls) == 1  # previous list kept: no reconnect, no wipe
        live = json.loads((tmp_path / "live.json").read_text(encoding="utf-8"))
        assert live["feed"]["state"] == "live" and list(live["symbols"]) == ["BTC/USDT"]

    _run(driver, refresh=refresh, config={"refresh_symbols_min": 0.005}, connect=conn,
         snapshot_path=tmp_path / "live.json", log_dir=tmp_path / "events", interval_s=0.02,
         watchlist_path=tmp_path / "wl.json")


def test_failed_append_is_retried_next_tick_without_losing_the_event(tmp_path, monkeypatch):
    logs, calls, failed, real = tmp_path / "events", [], [], daemon.append_events

    def flaky(reports, log_dir, now):
        calls.append(len(reports))
        if reports and not failed:
            failed.append(1)  # fail the first write that actually carries an event
            raise OSError("disk full")
        return real(reports, log_dir, now)

    monkeypatch.setattr(daemon, "append_events", flaky)
    files = lambda: sorted(logs.glob("*-a005.json")) if logs.exists() else []

    async def driver(stop):
        await _until(lambda: files())
        await asyncio.sleep(0.2)

    _run(driver, symbols=["BTC/USDT"], connect=Connector(_burst_script()),
         snapshot_path=tmp_path / "live.json", log_dir=logs, interval_s=0.02)
    assert len(files()) == 1
    events = json.loads(files()[0].read_text(encoding="utf-8"))
    assert [e["event_type"] for e in events] == ["VOLUME_BURST"]


def test_one_symbols_detect_failure_does_not_drop_anothers_report(tmp_path, monkeypatch):
    logs, real = tmp_path / "events", daemon.EventDetector.detect

    def detect(self, symbol, row, now):
        if symbol == "ETH/USDT":
            raise RuntimeError("odd row")
        return real(self, symbol, row, now)

    monkeypatch.setattr(daemon.EventDetector, "detect", detect)
    files = lambda: sorted(logs.glob("*-a005.json")) if logs.exists() else []

    async def driver(stop):
        await _until(lambda: files())

    _run(driver, symbols=["ETH/USDT", "BTC/USDT"],  # ETH first: its failure must not skip BTC
         connect=Connector(_burst_script("ethusdt") + _burst_script("btcusdt")),
         snapshot_path=tmp_path / "live.json", log_dir=logs, interval_s=0.02)
    events = [e for f in files() for e in json.loads(f.read_text(encoding="utf-8"))]
    assert [e["symbol"] for e in events] == ["BTC/USDT"]


def test_symbol_maintenance_failure_does_not_end_the_loop(tmp_path, monkeypatch):
    snap, calls, real = tmp_path / "live.json", [], daemon._mtime

    def flaky(path):
        calls.append(1)
        if len(calls) == 1:
            raise RuntimeError("stat exploded")
        return real(path)

    monkeypatch.setattr(daemon, "_mtime", flaky)

    async def driver(stop):
        await _until(lambda: len(calls) >= 3)
        await _until(snap.exists)

    _run(driver, refresh=lambda: ["BTC/USDT"], connect=Connector(_burst_script()), snapshot_path=snap,
         log_dir=tmp_path / "events", interval_s=0.02, watchlist_path=tmp_path / "wl.json")


class FakeTime:
    """Fake monotonic clock + sleep: sleeping just moves the clock; work is simulated by `spend`."""
    def __init__(self):
        self.now = 1000.0

    def monotonic(self):
        return self.now

    async def sleep(self, delay):
        self.now += delay
        await asyncio.sleep(0)

    def spend(self, seconds):
        self.now += seconds


def _scheduled_ticks(tmp_path, monkeypatch, work, n_ticks):
    """Run the daemon on a fake monotonic clock; return tick start offsets (s since loop start)."""
    ft, starts, real = FakeTime(), [], daemon.build_snapshot
    t0 = ft.now

    def build(state, now_ms):
        if len(starts) < n_ticks:
            starts.append(ft.now - t0)
            ft.spend(work(len(starts) - 1))
        return real(state, now_ms)

    monkeypatch.setattr(daemon, "build_snapshot", build)

    async def driver(stop):
        await _until(lambda: len(starts) >= n_ticks)

    _run(driver, symbols=["BTC/USDT"], connect=Connector(), snapshot_path=tmp_path / "live.json",
         log_dir=tmp_path / "events", interval_s=1.0, monotonic=ft.monotonic, sleep=ft.sleep)
    return starts


def test_ticks_stay_on_absolute_deadlines_despite_work_time(tmp_path, monkeypatch):
    starts = _scheduled_ticks(tmp_path, monkeypatch, lambda i: 0.07, 100)
    assert len(starts) == 100
    assert starts[99] == pytest.approx(99.0, abs=0.001)  # a work+sleep loop would be at ~106.9
    assert all(b - a == pytest.approx(1.0, abs=0.001) for a, b in zip(starts, starts[1:]))


def test_overrunning_tick_skips_deadlines_without_bursting(tmp_path, monkeypatch, caplog):
    caplog.set_level("INFO", logger="a005.daemon")
    starts = _scheduled_ticks(tmp_path, monkeypatch, lambda i: 2.5 if i == 0 else 0.01, 4)
    # tick 0 ends at 2.5 s: deadlines 1.0 and 2.0 are missed, the next tick is at 3.0, not a burst at 2.5
    assert starts == [pytest.approx(v, abs=0.001) for v in (0.0, 3.0, 4.0, 5.0)]
    assert "ticks_skipped=2" in caplog.text


def test_watchlist_change_is_picked_up_without_a_rest_refresh(tmp_path):
    wl, conn = tmp_path / "wl.json", Connector()

    async def driver(stop):
        await _until(lambda: len(conn.urls) >= 1)
        wl.write_text(json.dumps({"symbols": ["SOL/USDT"]}), encoding="utf-8")
        await _until(lambda: conn.sockets[0].sent)
        assert "solusdt@kline_1s" in conn.sockets[0].sent[0]["params"] and len(conn.urls) == 1

    refreshes = []
    _run(driver, refresh=lambda: refreshes.append(1) or ["BTC/USDT"], connect=conn,
         snapshot_path=tmp_path / "live.json", log_dir=tmp_path / "events", interval_s=0.02,
         watchlist_path=wl)
    assert len(refreshes) == 1  # config default is 60 min: only the startup refresh ran


def test_second_lock_is_refused(tmp_path):
    first = acquire_lock(tmp_path / "a005.lock")
    try:
        assert first is not None
        assert acquire_lock(tmp_path / "a005.lock") is None
    finally:
        first.close()
    again = acquire_lock(tmp_path / "a005.lock")  # released when the holder goes away
    assert again is not None
    again.close()


def test_cli_run_prints_already_running_and_exits_zero_when_locked(monkeypatch, capsys):
    monkeypatch.setattr(cli, "acquire_lock", lambda *a, **k: None)
    monkeypatch.setattr(cli.asyncio, "run", lambda *a, **k: pytest.fail("daemon must not start"))
    assert cli.main(["run"]) == 0
    assert "already running" in capsys.readouterr().out


def test_cli_snapshot_prints_summary_and_fails_without_a_file(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(cli, "SNAPSHOT_PATH", tmp_path / "live.json")
    assert cli.main(["snapshot"]) == 1
    assert "no snapshot" in capsys.readouterr().out
    (tmp_path / "live.json").write_text(json.dumps({
        "schema": 1, "as_of": "2020-01-01T00:00:00+00:00",
        "feed": {"state": "live", "since": "x", "symbols_live": 1},
        "symbols": {"BTC/USDT": {"price": 100.0, "spread_bps": 1.5, "stale_ms": 120}}}), encoding="utf-8")
    assert cli.main(["snapshot"]) == 0
    out = capsys.readouterr().out
    assert "BTC/USDT" in out and "STALE" in out and "symbols_live=1" in out


def test_cli_snapshot_prints_the_turbulence_level_with_its_record(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(cli, "SNAPSHOT_PATH", tmp_path / "live.json")
    meter = {"level": "high", "followed_pct": 14.0, "any_hour_pct": 4.0, "move_pct": 3.0, "ahead_h": 4}
    (tmp_path / "live.json").write_text(json.dumps({
        "schema": 1, "as_of": "2020-01-01T00:00:00+00:00", "feed": {"state": "live"},
        "symbols": {"BTC/USDT": {"turbulence": meter}}}), encoding="utf-8")
    assert cli.main(["snapshot"]) == 0
    out = capsys.readouterr().out
    assert "turbulence=high" in out and "3.0% move within 4h after 14.0% of such hours (any hour 4.0%)" in out


def test_cli_doctor_reports_each_websocket_endpoint(monkeypatch, tmp_path, capsys):
    from agents.A005_Market_Data_Intelligence.tests.test_feed import FakeWS, _kline

    def connect(url):
        if "data-stream" in url:
            raise TimeoutError("handshake")
        return FakeWS([_kline()])

    monkeypatch.setattr(cli, "CONNECT", connect)
    monkeypatch.setattr(cli, "SNAPSHOT_PATH", tmp_path / "live.json")
    monkeypatch.setattr(cli, "_ping_rest", lambda: "answers")
    assert cli.main(["doctor"]) == 0  # one working endpoint is enough
    out = capsys.readouterr().out
    assert "data-stream.binance.vision" in out and "NO ANSWER" in out and "stream.binance.com:443" in out

    monkeypatch.setattr(cli, "CONNECT", lambda url: (_ for _ in ()).throw(OSError("blocked")))
    assert cli.main(["doctor"]) == 1  # no endpoint at all: FAIL


def test_cli_doctor_fails_when_a_futures_stream_does_not_answer(monkeypatch, tmp_path, capsys):
    from agents.A005_Market_Data_Intelligence.tests.test_feed import FakeWS, _kline

    def connect(url):
        if "fstream.binance.com/public" in url:
            raise TimeoutError("handshake")
        return FakeWS([_kline()])

    monkeypatch.setattr(cli, "CONNECT", connect)
    monkeypatch.setattr(cli, "SNAPSHOT_PATH", tmp_path / "live.json")
    monkeypatch.setattr(cli, "_ping_rest", lambda: "answers")
    assert cli.main(["doctor"]) == 1
    out = capsys.readouterr().out
    assert "futures public" in out and "NO ANSWER" in out and "futures market" in out

    monkeypatch.setattr(cli, "load_config", lambda: {"futures": False})
    assert cli.main(["doctor"]) == 0  # futures switched off: not checked


def test_cli_doctor_require_live_fails_on_a_stale_snapshot(monkeypatch, tmp_path, capsys):
    from agents.A005_Market_Data_Intelligence.tests.test_feed import FakeWS, _kline
    monkeypatch.setattr(cli, "CONNECT", lambda url: FakeWS([_kline()]))
    monkeypatch.setattr(cli, "_ping_rest", lambda: "answers")
    snap = tmp_path / "live.json"
    snap.write_text(json.dumps({"schema": 1, "as_of": "2020-01-01T00:00:00+00:00", "symbols": {}}), encoding="utf-8")
    monkeypatch.setattr(cli, "SNAPSHOT_PATH", snap)
    assert cli.main(["doctor"]) == 0
    assert cli.main(["doctor", "--require-live"]) == 1


def test_operator_selection_gets_full_data_and_deselection_drops_it(tmp_path):
    conn, snap = Connector(), tmp_path / "live.json"
    selected = tmp_path / "selected.json"

    def sent():
        return [p for m in conn.sockets[0].sent if m["method"] == "SUBSCRIBE" for p in m["params"]]

    async def driver(stop):
        await _until(lambda: len(conn.urls) >= 1)
        selected.write_text(json.dumps({"symbols": ["SOL/USDT"]}), encoding="utf-8")
        await _until(lambda: "solusdt@kline_1s" in sent())
        await _until(lambda: "SOL/USDT" in json.loads(snap.read_text(encoding="utf-8"))["symbols"])
        selected.write_text(json.dumps({"symbols": []}), encoding="utf-8")
        await _until(lambda: any(m["method"] == "UNSUBSCRIBE" for m in conn.sockets[0].sent))
        await _until(lambda: "SOL/USDT" not in json.loads(snap.read_text(encoding="utf-8"))["symbols"])

    _run(driver, refresh=lambda: ["BTC/USDT", "SOL/USDT"], connect=conn, snapshot_path=snap,
         log_dir=tmp_path / "events", interval_s=0.02, watchlist_path=tmp_path / "watchlist.json")


def test_full_coins_get_a_turbulence_meter_in_the_snapshot(tmp_path):
    snap, hour = tmp_path / "live.json", 3_600_000
    first = (int(time.time() * 1000) // hour - 200 * 24) * hour

    def klines(pair, start_ms):
        start = max(first, start_ms)
        return [[t, "100", "100.1", "99.9", "100"] for t in range(start, start + 1000 * hour, hour)
                if t + hour <= time.time() * 1000]

    def ready():
        row = json.loads(snap.read_text(encoding="utf-8"))["symbols"] if snap.exists() else {}
        return row.get("BTC/USDT", {}).get("turbulence")

    async def driver(stop):
        await _until(ready)
        assert ready()["level"] == "calm" and ready()["followed_pct"] == 0.0

    _run(driver, symbols=["BTC/USDT"], connect=Connector([_depth()]), snapshot_path=snap,
         log_dir=tmp_path / "events", interval_s=0.02, candles=klines)


def test_every_perpetual_gets_its_crowding_in_the_snapshot(tmp_path):
    snap, hour = tmp_path / "live.json", 3_600_000
    now = int(time.time() * 1000) // (2 * hour) * (2 * hour)

    def history(contract):
        two_hourly = [now - i * 2 * hour for i in range(359, -1, -1)]
        return {"funding": [(now - i * 8 * hour, 0.0001) for i in range(269, -1, -1)],
                "oi": [(t, 1000.0 if t < now else 1500.0) for t in two_hourly], "long_short": [(t, 1.0) for t in two_hourly]}

    def ready():
        rows = json.loads(snap.read_text(encoding="utf-8")).get("futures", {}).get("symbols", {}) if snap.exists() else {}
        return rows.get("BTC/USDT", {}).get("crowding")

    async def driver(stop):
        await _until(ready)
        assert ready()["oi_change"]["state"] == "high" and ready()["funding"]["state"] == "usual"

    _run(driver, refresh=lambda: ["BTC/USDT"], connect=Connector([_depth()]), snapshot_path=snap, log_dir=tmp_path / "events",
         interval_s=0.02, perps=lambda: {"BTCUSDT"}, stats=lambda c: {"open_interest": None, "long_short_ratio": None},
         history=history, watchlist_path=tmp_path / "watchlist.json")
