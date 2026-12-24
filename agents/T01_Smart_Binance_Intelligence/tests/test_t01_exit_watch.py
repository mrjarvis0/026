"""Per-second paper exit loop: stops/targets checked on A005's snapshot between 12 s cycles.

Each test names the defect it guards. Real mode must stay untouched.

Run:  python -m pytest agents/T01_Smart_Binance_Intelligence/tests/test_t01_exit_watch.py -q
"""
import asyncio
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend import config
from backend.bot import TradingBot
from backend.data import collector, database as db, market_source as ms
from backend.strategy import engine, reflection
from backend.trading import performance
from backend.trading.real_engine import RealEngine


@pytest.fixture
def temp_db(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "t01_exit_watch.db")
    monkeypatch.setattr(config, "MARKET_SNAPSHOT_PATH", tmp_path / "live.json")
    db.init_db()
    return db


@pytest.fixture
def real_unlocked(temp_db, monkeypatch):
    """Everything except the operator's enable flag is satisfied (copied from test_t01_wiring.py)."""
    monkeypatch.setattr(performance, "is_real_trading_unlocked", lambda: True)
    monkeypatch.setattr(config, "BINANCE_API_KEY", "k")
    monkeypatch.setattr(config, "BINANCE_API_SECRET", "s")
    db.set_state("real_start_equity", "100")  # skip the balance fetch in enable()


def _snapshot(price, age_s=0.0, symbol="BTC/USDT"):
    as_of = datetime.fromtimestamp(time.time() - age_s, timezone.utc).isoformat()
    row = {"price": price, "bid": price - 0.01, "ask": price + 0.01, "stale_ms": 100,
           "book": {"bids": [[price - 0.01, 1.0]], "asks": [[price + 0.01, 1.0]]}}
    Path(config.MARKET_SNAPSHOT_PATH).write_text(
        json.dumps({"schema": 1, "as_of": as_of, "symbols": {symbol: row}}), encoding="utf-8")


def _bot_with_position(stop=99.0):
    b = TradingBot()
    b.symbol = "BTC/USDT"
    b.running = True
    opened = b.paper.open_trade("BTC/USDT", 100.0, "t", 1.0, {})
    assert opened is not None
    db.update_trade_stop_loss(opened["id"], stop)
    return b


def test_exit_tick_closes_position_when_snapshot_crosses_stop(temp_db):
    b = _bot_with_position()
    _snapshot(98.5)
    closed = asyncio.run(b._exit_tick())
    assert [c["exit_reason"] for c in closed] == ["stop_loss"]
    assert [t["exit_reason"] for t in db.get_closed_trades("paper")] == ["stop_loss"]
    assert any(e["level"] == "trade" and e["message"].startswith("EXIT BTC/USDT @ 98.49 stop_loss")
               for e in b.activity)


def test_exit_tick_ignores_stale_snapshot(temp_db):
    b = _bot_with_position()
    _snapshot(98.5, age_s=config.MARKET_STALE_S + 5)
    assert asyncio.run(b._exit_tick()) == []
    assert [t["symbol"] for t in db.get_open_trades("paper")] == ["BTC/USDT"]


@pytest.mark.parametrize("emergency", [False, True])
def test_stop_blocks_new_buys_but_an_open_trade_keeps_its_stop_loss(temp_db, emergency):
    """Operator, 2026-12-23: Stop means no new entries, as on the futures desk; it used to leave trades unwatched."""
    b = _bot_with_position()
    if emergency:
        db.set_state("emergency_stop", "true")
    b.stop()
    _snapshot(98.5)
    assert [c["exit_reason"] for c in asyncio.run(b._exit_tick())] == ["stop_loss"]
    assert b.running is False and db.get_open_trades("paper") == []


def _one_pass(b, monkeypatch):
    """One turn of run_forever."""
    class Done(BaseException):
        pass

    async def end(_):
        raise Done
    monkeypatch.setattr("backend.bot.asyncio.sleep", end)
    with pytest.raises(Done):
        asyncio.run(b.run_forever())


def test_a_stopped_bot_checks_coins_without_a_live_snapshot_over_rest(temp_db, monkeypatch):
    b = _bot_with_position()
    assert b.paper.open_trade("ETH/USDT", 100.0, "t", 1.0, {})
    b.stop()

    def market(sym):
        if sym == "BTC/USDT":
            raise OSError("one coin is down")
        return ms.MarketView(90.0, 90.0, 90.1, [], [], "rest-fallback", {})
    monkeypatch.setattr(ms, "get_market", market)

    async def no_cycle():
        raise AssertionError("a stopped bot must not run a cycle")
    monkeypatch.setattr(b, "_cycle", no_cycle)
    _one_pass(b, monkeypatch)
    assert [t["symbol"] for t in db.get_open_trades("paper")] == ["BTC/USDT"]
    assert b.consecutive_errors == 0


def test_a_running_bot_leaves_the_rest_check_to_its_cycle(temp_db, monkeypatch):
    b, seen = _bot_with_position(), []

    async def cycle():
        seen.append("cycle")

    async def tick(rest=False):
        seen.append("tick")
    monkeypatch.setattr(b, "_cycle", cycle)
    monkeypatch.setattr(b, "_exit_tick", tick)
    _one_pass(b, monkeypatch)
    assert seen == ["cycle"]


def test_exit_tick_never_touches_real_engine(real_unlocked, monkeypatch):
    b = _bot_with_position()
    RealEngine().enable()
    assert b._active_engine()[1] == "real"

    def boom(*a, **k):
        raise AssertionError("the exit loop must never call the real engine")
    for name in ("check_exits", "close_trade", "open_trade", "open_positions"):
        monkeypatch.setattr(RealEngine, name, boom)
    _snapshot(98.5)
    assert asyncio.run(b._exit_tick()) == []   # no raise
    assert [t["symbol"] for t in db.get_open_trades("paper")] == ["BTC/USDT"]


def _bars(n=250):
    return [[1_700_000_000_000 + i * 60_000, 100.0, 101.0, 99.0, 100.0, 10.0] for i in range(n)]


def test_cycle_and_exit_tick_do_not_double_close(temp_db, monkeypatch):
    from backend.analysis.signals import Signal
    b = _bot_with_position()
    balance_before = b.paper.balance
    _snapshot(98.5)
    monkeypatch.setattr(ms, "get_market", lambda sym, **k: ms.MarketView(98.5, 98.49, 98.51, [], [], "a005", {}))
    monkeypatch.setattr(collector, "fetch_ohlcv", lambda *a, **k: _bars())

    async def sell(df, params):   # the cycle also wants out via the signal-sell path
        return Signal("sell", 0.9, "test", 98.5, {})
    monkeypatch.setattr(b, "_decide", sell)

    async def both():
        return await asyncio.gather(b._cycle(), b._exit_tick())
    asyncio.run(both())

    assert len(db.get_closed_trades("paper")) == 1 and not db.get_open_trades("paper")
    exits = [e for e in b.activity if e["level"] == "trade" and "EXIT" in e["message"]]
    assert len(exits) == 1, exits
    qty = db.get_closed_trades("paper")[0]["quantity"]
    from backend.trading import fees
    assert b.paper.balance == pytest.approx(
        balance_before + fees.exit_proceeds(qty, 98.49, config.PAPER_FEE_PCT))   # credited once, at the bid


def test_exit_tick_skips_gate_check_without_open_positions(temp_db, monkeypatch):
    # regression: the real-mode gate check loads up to 10k trades; it ran every second for nothing
    b = TradingBot()
    b.running = True
    calls = []
    monkeypatch.setattr(b, "_active_engine", lambda: calls.append(1) or (b.paper, "paper"))
    _snapshot(98.5)
    assert asyncio.run(b._exit_tick()) == []
    assert calls == []


def test_exit_check_interval_is_clamped():
    # regression: EXIT_CHECK_S=0 (or negative) would busy-spin the exit loop
    import os
    import subprocess
    root = Path(__file__).resolve().parent.parent
    out = subprocess.run([sys.executable, "-c", "from backend import config; print(config.EXIT_CHECK_S)"],
                         cwd=root, env={**os.environ, "EXIT_CHECK_S": "0"},
                         capture_output=True, text=True, check=True)
    assert float(out.stdout.strip()) == 0.2


def test_exit_watch_throttles_alternating_errors(temp_db, monkeypatch):
    # regression: only the last message was remembered, so alternating errors logged every tick
    monkeypatch.setattr(config, "EXIT_CHECK_S", 0)
    b = TradingBot()
    n = {"i": 0}

    async def failing():
        n["i"] += 1
        if n["i"] > 20:
            raise asyncio.CancelledError
        raise RuntimeError("feed A" if n["i"] % 2 else "feed B")
    monkeypatch.setattr(b, "_exit_tick", failing)
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(b.exit_watch_forever())
    errors = [e["message"] for e in b.activity if e["level"] == "error"]
    assert sorted(errors) == ["exit watch error: feed A", "exit watch error: feed B"]


def test_learning_runs_after_exit_tick_close(temp_db, monkeypatch):
    calls = []
    monkeypatch.setattr(engine, "self_tune", lambda: calls.append("tune"))
    monkeypatch.setattr(reflection, "diagnose_and_correct", lambda mode: calls.append(mode) or [])
    b = _bot_with_position()
    _snapshot(98.5)
    assert asyncio.run(b._exit_tick())
    assert calls == ["tune", "paper"]
