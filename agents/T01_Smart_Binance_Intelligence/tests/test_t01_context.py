"""T01 records where its prices came from: price_source, trades.entry_context, snapshot-driven cycle.

Run:  python -m pytest agents/T01_Smart_Binance_Intelligence/tests/test_t01_context.py -q
"""
import asyncio
import json
import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.bot import TradingBot
from backend.data import collector, database as db, market_source as ms
from backend.trading.paper_engine import PaperEngine


@pytest.fixture
def temp_db(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "t01_context.db")
    db.init_db()
    return db


def _columns():
    with db.get_conn() as c:
        return [r["name"] for r in c.execute("PRAGMA table_info(trades)")]


def test_migration_adds_entry_context_idempotently(tmp_path, monkeypatch):
    old = tmp_path / "old.db"
    con = sqlite3.connect(old)
    con.execute("CREATE TABLE trades (id INTEGER PRIMARY KEY AUTOINCREMENT, mode TEXT NOT NULL, "
                "symbol TEXT NOT NULL, side TEXT NOT NULL, entry_price REAL NOT NULL, exit_price REAL, "
                "quantity REAL NOT NULL, stop_loss REAL, take_profit REAL, status TEXT NOT NULL DEFAULT 'open', "
                "pnl REAL, pnl_pct REAL, entry_reason TEXT, exit_reason TEXT, opened_at TEXT NOT NULL, closed_at TEXT)")
    con.commit(); con.close()
    monkeypatch.setattr(db, "DB_PATH", old)
    db.init_db()
    db.init_db()   # twice: the second ALTER must be swallowed
    assert _columns().count("entry_context") == 1


def test_insert_trade_without_entry_context_still_works(temp_db):
    # the real engine builds its trade dict without the key and is not allowed to change
    tid = db.insert_trade({"mode": "real", "symbol": "BTC/USDT", "side": "buy", "entry_price": 1.0,
                           "quantity": 1.0, "stop_loss": 0.9, "take_profit": 1.1, "entry_reason": "t",
                           "entry_factor": None, "entry_regime": None, "entry_adx": None,
                           "opened_at": "2026-11-04T00:00:00+00:00"})
    row = [t for t in db.get_open_trades() if t["id"] == tid][0]
    assert row["entry_context"] is None


def test_paper_entry_stores_context_json(temp_db):
    ctx = {"spread_bps": 2.5, "imbalance_10": 0.1, "vol_1m": None, "ret_10s": 0.001, "source": "a005"}
    opened = PaperEngine(start_balance=10_000.0).open_trade("BTC/USDT", 100.0, "t", 1.0, {"context": ctx})
    assert opened is not None
    row = [t for t in db.get_open_trades() if t["id"] == opened["id"]][0]
    assert json.loads(row["entry_context"]) == ctx


def test_paper_entry_without_context_stores_null(temp_db):
    opened = PaperEngine(start_balance=10_000.0).open_trade("BTC/USDT", 100.0, "t", 1.0, {})
    row = [t for t in db.get_open_trades() if t["id"] == opened["id"]][0]
    assert row["entry_context"] is None


def test_status_reports_price_source(temp_db, monkeypatch):
    pytest.importorskip("fastapi.testclient")
    from fastapi.testclient import TestClient
    import backend.main as mainmod
    monkeypatch.setattr(mainmod.bot, "price_source", "rest-fallback")
    c = TestClient(mainmod.app, raise_server_exceptions=False, base_url="http://127.0.0.1:8000")
    assert c.get("/api/status").json()["price_source"] == "rest-fallback"


def test_price_source_defaults_to_none_without_init():
    assert TradingBot.__new__(TradingBot).price_source is None


def _bars(n=250):
    return [[1_700_000_000_000 + i * 60_000, 100.0, 101.0, 99.0, 100.0, 10.0] for i in range(n)]


def test_cycle_uses_snapshot_price(temp_db, monkeypatch):
    view = ms.MarketView(123.45, 123.4, 123.5, [[123.4, 1.0]], [[123.5, 1.0]], "a005",
                         {"spread_bps": 8.1})
    seen = []
    monkeypatch.setattr(ms, "get_market", lambda sym, **k: (seen.append(sym), view)[1])

    def boom(*a, **k):
        raise AssertionError("REST ticker must not be used when the snapshot is fresh")
    monkeypatch.setattr(collector, "fetch_ticker", boom)
    monkeypatch.setattr(collector, "fetch_order_book", boom)
    monkeypatch.setattr(collector, "fetch_ohlcv", lambda *a, **k: _bars())
    b = TradingBot()
    b.symbol = "BTC/USDT"
    asyncio.run(b._cycle())
    assert b.last_price == 123.45 and b.price_source == "a005" and seen[0] == "BTC/USDT"
    assert b.last_ticker == {"symbol": "BTC/USDT", "last": 123.45, "bid": 123.4, "ask": 123.5}


def test_cycle_entry_records_context_with_source(temp_db, monkeypatch):
    from backend.analysis.signals import Signal
    view = ms.MarketView(100.0, 99.9, 100.1, [], [], "a005", {"spread_bps": 8.1, "vol_1m": None})
    monkeypatch.setattr(ms, "get_market", lambda sym, **k: view)
    monkeypatch.setattr(collector, "fetch_ohlcv", lambda *a, **k: _bars())
    b = TradingBot()
    b.symbol = "BTC/USDT"

    async def buy(df, params):
        return Signal("buy", 0.9, "test", 100.0, {})
    monkeypatch.setattr(b, "_decide", buy)
    asyncio.run(b._cycle())
    rows = [t for t in db.get_open_trades("paper") if t["symbol"] == "BTC/USDT"]
    assert rows and json.loads(rows[0]["entry_context"]) == {"spread_bps": 8.1, "vol_1m": None, "source": "a005"}


def _held_eth_setup(monkeypatch, get_market):
    PaperEngine(start_balance=10_000.0).open_trade("ETH/USDT", 50.0, "t", 1.0, {})
    monkeypatch.setattr(ms, "get_market", get_market)
    monkeypatch.setattr(collector, "fetch_ohlcv", lambda *a, **k: _bars())
    monkeypatch.setattr(collector, "fetch_ticker", lambda *a, **k: (_ for _ in ()).throw(AssertionError("REST")))
    b = TradingBot()
    b.symbol = "BTC/USDT"
    return b


def test_held_symbol_mark_uses_get_market(temp_db, monkeypatch):
    calls = []

    def fake(sym, **k):
        calls.append(sym)
        return ms.MarketView(40.0 if sym == "ETH/USDT" else 100.0, 1.0, 1.0, [], [], "a005", {})
    b = _held_eth_setup(monkeypatch, fake)
    asyncio.run(b._cycle())
    assert "ETH/USDT" in calls
    # mark 40 vs entry 50 (ATR 1) is below the stop: the held position closed on that mark
    assert not [t for t in db.get_open_trades("paper") if t["symbol"] == "ETH/USDT"]
    assert [t["exit_reason"] for t in db.get_closed_trades("paper")] == ["stop_loss"]


def test_failing_mark_for_one_held_symbol_only_warns(temp_db, monkeypatch):
    def fake(sym, **k):
        if sym == "ETH/USDT":
            raise RuntimeError("eth feed down")
        return ms.MarketView(100.0, 1.0, 1.0, [], [], "a005", {})
    b = _held_eth_setup(monkeypatch, fake)
    asyncio.run(b._cycle())   # must not raise
    assert b.last_price == 100.0
    assert any(e["level"] == "warn" and "ETH/USDT" in e["message"] for e in b.activity)
    assert "ETH/USDT" in [t["symbol"] for t in db.get_open_trades("paper")]   # unmarked, still open


def test_rest_fallback_cycle_with_failing_book_still_evaluates_exits(temp_db, monkeypatch, tmp_path):
    from backend import config
    monkeypatch.setattr(config, "MARKET_SNAPSHOT_PATH", tmp_path / "no_live.json")   # forces the fallback
    PaperEngine(start_balance=10_000.0).open_trade("BTC/USDT", 50.0, "t", 1.0, {})
    monkeypatch.setattr(collector, "fetch_ohlcv", lambda *a, **k: _bars())
    monkeypatch.setattr(collector, "fetch_ticker", lambda s: {"last": 40.0, "bid": 39.9, "ask": 40.1})

    def book_down(*a, **k):
        raise RuntimeError("book down")
    monkeypatch.setattr(collector, "fetch_order_book", book_down)
    b = TradingBot()
    b.symbol = "BTC/USDT"
    asyncio.run(b._cycle())
    assert b.price_source == "rest-fallback" and b.last_price == 40.0
    assert [t["exit_reason"] for t in db.get_closed_trades("paper")] == ["stop_loss"]


def test_price_source_cleared_when_get_market_raises(temp_db, monkeypatch):
    monkeypatch.setattr(collector, "fetch_ohlcv", lambda *a, **k: _bars())

    def down(sym, **k):
        raise RuntimeError("everything down")
    monkeypatch.setattr(ms, "get_market", down)
    b = TradingBot()
    b.price_source = "a005"      # left over from a previous good cycle
    with pytest.raises(RuntimeError):
        asyncio.run(b._cycle())
    assert b.price_source is None


def test_publish_watchlist_keeps_last_list_when_positions_unreadable(temp_db, monkeypatch):
    from backend import config
    b = TradingBot()
    b.set_symbol("BTC/USDT")
    before = Path(config.MARKET_WATCHLIST_PATH).read_text()
    monkeypatch.setattr(db, "get_open_trades", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("db locked")))
    b.symbol = "SOL/USDT"
    b.publish_watchlist()
    assert Path(config.MARKET_WATCHLIST_PATH).read_text() == before


def test_absurd_number_in_snapshot_falls_back(tmp_path):
    # a 400-digit integer overflows float()/isfinite(): that is OverflowError, not ValueError
    p = tmp_path / "live.json"
    row = {"price": 10 ** 400, "bid": 1.0, "ask": 1.0, "stale_ms": 1, "book": {"bids": [], "asks": []}}
    p.write_text(json.dumps({"schema": 1, "as_of": "2027-01-15T08:00:00+00:00", "symbols": {"BTC/USDT": row}}))
    assert ms.snapshot_view("BTC/USDT", now=1_800_000_000.0, path=p) is None


def test_cycle_tests_do_not_leak_t03_core_into_sys_modules(temp_db, monkeypatch):
    # Defect: a BUY cycle ran the real T03 veto, which put T03's dir on sys.path and imported its
    # `core` package, shadowing A001's `core` for every later test in the process.
    core_before = sys.modules.get("core")
    path_before = list(sys.path)
    monkeypatch.setattr(ms, "get_market", lambda sym, **k: ms.MarketView(100.0, 99.9, 100.1, [], [], "a005", {}))
    monkeypatch.setattr(collector, "fetch_ohlcv", lambda *a, **k: _bars())
    from backend.analysis.signals import Signal
    b = TradingBot()
    b.symbol = "BTC/USDT"
    monkeypatch.setattr("backend.analysis.signals.generate_signal", lambda df, params: Signal("buy", 0.9, "t", 100.0, {}))
    asyncio.run(b._cycle())
    assert [t for t in db.get_open_trades("paper") if t["symbol"] == "BTC/USDT"]   # the BUY really happened
    assert sys.modules.get("core") is core_before and sys.path == path_before
