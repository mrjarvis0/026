"""T01 market_source: A005 snapshot first, REST fallback, watchlist for A005.

Run:  python -m pytest agents/T01_Smart_Binance_Intelligence/tests/test_t01_market_source.py -q
"""
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend import config
from backend.bot import TradingBot
from backend.data import database as db
from backend.data import market_source as ms

NOW = 1_800_000_000.0


@pytest.fixture
def temp_db(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "t01_market_source.db")
    db.init_db()
    return db


def _iso(epoch: float) -> str:
    return datetime.fromtimestamp(epoch, tz=timezone.utc).isoformat()


def _row(**kw):
    row = {
        "ts_ms": 1, "price": 100.5, "bid": 100.4, "ask": 100.6, "spread_bps": 19.9,
        "book": {"bids": [[100.4, 1.0], [100.3, 2.0]], "asks": [[100.6, 1.5]]},
        "imbalance_10": 0.2, "vol_1m": None, "ret_10s": 0.001, "stale_ms": 200,
    }
    row.update(kw)
    return row


def _write(path, symbols, as_of=NOW, schema=1):
    path.write_text(json.dumps({"schema": schema, "as_of": _iso(as_of), "symbols": symbols}))
    return path


class FakeRest:
    def __init__(self, fail=False):
        self.fail, self.calls = fail, []

    def fetch_ticker(self, symbol):
        self.calls.append(("ticker", symbol))
        if self.fail:
            raise RuntimeError("rest down")
        return {"last": 99.0, "bid": 98.9, "ask": 99.1}

    def fetch_order_book(self, symbol, limit=20):
        self.calls.append(("book", symbol, limit))
        return {"bids": [[98.9, 1.0]], "asks": [[99.1, 1.0]]}


def test_fresh_snapshot_gives_a005_view(tmp_path):
    p = _write(tmp_path / "live.json", {"BTC/USDT": _row()})
    rest = FakeRest()
    v = ms.get_market("BTC/USDT", now=NOW + 1, path=p, rest=rest)
    assert v.source == "a005" and v.price == 100.5 and v.bid == 100.4 and v.ask == 100.6
    assert v.bids == [[100.4, 1.0], [100.3, 2.0]] and v.asks == [[100.6, 1.5]]
    # values straight from the row; None stays None, never 0
    assert v.context == {"spread_bps": 19.9, "imbalance_10": 0.2, "vol_1m": None, "ret_10s": 0.001}
    assert rest.calls == []


def test_stale_snapshot_falls_back_and_is_labelled(tmp_path):
    p = _write(tmp_path / "live.json", {"BTC/USDT": _row()})
    rest = FakeRest()
    v = ms.get_market("BTC/USDT", now=NOW + 5.5, path=p, rest=rest)
    assert v.source == "rest-fallback" and v.price == 99.0 and v.bid == 98.9 and v.ask == 99.1
    assert v.bids == [[98.9, 1.0]] and v.context == {}
    assert ("book", "BTC/USDT", 12) in rest.calls
    assert ms.snapshot_view("BTC/USDT", now=NOW + 5.5, path=p) is None


def test_future_as_of_is_stale(tmp_path):
    p = _write(tmp_path / "live.json", {"BTC/USDT": _row()}, as_of=NOW + 60)
    assert ms.snapshot_view("BTC/USDT", now=NOW, path=p) is None
    assert ms.get_market("BTC/USDT", now=NOW, path=p, rest=FakeRest()).source == "rest-fallback"


def test_silent_symbol_falls_back_even_when_file_fresh(tmp_path):
    # Review Focus 2: file as_of is fresh but this symbol's own feed went quiet
    p = _write(tmp_path / "live.json", {"BTC/USDT": _row(stale_ms=9000)})
    assert ms.snapshot_view("BTC/USDT", now=NOW, path=p) is None
    assert ms.get_market("BTC/USDT", now=NOW, path=p, rest=FakeRest()).source == "rest-fallback"


def test_corrupt_or_locked_file_falls_back(tmp_path, monkeypatch):
    p = tmp_path / "live.json"
    rest = FakeRest()
    p.write_text('{"schema": 1, "as_of": ')           # partial write
    assert ms.get_market("BTC/USDT", now=NOW, path=p, rest=rest).source == "rest-fallback"
    p.write_text("[1, 2]")                              # not a dict
    assert ms.snapshot_view("BTC/USDT", now=NOW, path=p) is None
    _write(p, {"BTC/USDT": _row()}, schema=2)           # wrong schema
    assert ms.snapshot_view("BTC/USDT", now=NOW, path=p) is None
    _write(p, {"BTC/USDT": _row()})                      # Review Focus 1: Windows lock
    import builtins
    real_open = builtins.open

    def locked(file, *a, **k):
        if str(file) == str(p):
            raise PermissionError("locked")
        return real_open(file, *a, **k)

    monkeypatch.setattr(Path, "open", lambda self, *a, **k: locked(self, *a, **k))
    monkeypatch.setattr(Path, "read_text", lambda self, *a, **k: locked(self, *a, **k))
    monkeypatch.setattr(builtins, "open", locked)
    assert ms.snapshot_view("BTC/USDT", now=NOW, path=p) is None
    assert ms.get_market("BTC/USDT", now=NOW, path=p, rest=rest).source == "rest-fallback"


def test_missing_file_symbol_or_price_falls_back(tmp_path):
    assert ms.snapshot_view("BTC/USDT", now=NOW, path=tmp_path / "nope.json") is None
    p = _write(tmp_path / "live.json", {"ETH/USDT": _row(), "SOL/USDT": _row(price=None),
                                        "XRP/USDT": _row(ask=None)})
    for sym in ("BTC/USDT", "SOL/USDT", "XRP/USDT"):   # absent / no price / no ask
        assert ms.snapshot_view(sym, now=NOW, path=p) is None


def test_missing_symbol_falls_back(tmp_path):
    p = _write(tmp_path / "live.json", {"ETH/USDT": _row()})
    assert ms.get_market("BTC/USDT", now=NOW, path=p, rest=FakeRest()).source == "rest-fallback"


def test_rest_failure_propagates(tmp_path):
    with pytest.raises(RuntimeError):
        ms.get_market("BTC/USDT", now=NOW, path=tmp_path / "nope.json", rest=FakeRest(fail=True))


def test_watchlist_includes_held_symbols_after_switch(temp_db, tmp_path, monkeypatch):
    # Review Focus 3: a position held on ETH must stay watched after switching to BTC
    wl = tmp_path / "market" / "watchlist.json"
    monkeypatch.setattr(config, "MARKET_WATCHLIST_PATH", wl)
    for mode, sym in (("paper", "ETH/USDT"), ("real", "SOL/USDT")):
        db.insert_trade({"mode": mode, "symbol": sym, "side": "buy", "entry_price": 1.0,
                         "quantity": 1.0, "stop_loss": 0.9, "take_profit": 1.1,
                         "entry_reason": "t", "entry_factor": None, "entry_regime": None,
                         "entry_adx": None, "opened_at": "2026-11-04T00:00:00+00:00"})
    b = TradingBot()
    b.set_symbol("BTC/USDT")
    assert json.loads(wl.read_text())["symbols"] == ["BTC/USDT", "ETH/USDT", "SOL/USDT"]


def test_watchlist_written_atomically(tmp_path, monkeypatch):
    wl = tmp_path / "sub" / "watchlist.json"
    seen = []
    real_replace = os.replace
    monkeypatch.setattr(os, "replace", lambda a, b: (seen.append((Path(a), Path(b))), real_replace(a, b))[1])
    ms.write_watchlist(["B/USDT", "A/USDT", "B/USDT"], path=wl)
    assert json.loads(wl.read_text()) == {"symbols": ["A/USDT", "B/USDT"]}
    (src, dst), = seen
    assert dst == wl and src.parent == wl.parent and src != wl
    assert [p.name for p in wl.parent.iterdir()] == ["watchlist.json"]   # no temp left behind


def test_watchlist_failure_never_raises(tmp_path, monkeypatch):
    def boom(*a, **k):
        raise PermissionError("locked")
    monkeypatch.setattr(os, "replace", boom)
    ms.write_watchlist(["A/USDT"], path=tmp_path / "w.json")   # must not raise
    assert [p.name for p in tmp_path.iterdir()] == []            # temp cleaned up


def test_rest_book_failure_keeps_rest_price_with_empty_book(tmp_path):
    class BookDown(FakeRest):
        def fetch_order_book(self, symbol, limit=20):
            raise RuntimeError("book down")
    v = ms.get_market("BTC/USDT", now=NOW, path=tmp_path / "nope.json", rest=BookDown())
    assert v.source == "rest-fallback" and v.price == 99.0 and v.bids == [] and v.asks == []


@pytest.mark.parametrize("last", [None, 0, -1.0])
def test_rest_ticker_without_usable_last_raises_clear_error(tmp_path, last):
    class NoLast(FakeRest):
        def fetch_ticker(self, symbol):
            return {"last": last, "bid": None, "ask": None}
    with pytest.raises(ValueError, match="REST ticker has no last price"):
        ms.get_market("BTC/USDT", now=NOW, path=tmp_path / "nope.json", rest=NoLast())


def test_file_age_plus_symbol_stale_ms_is_judged_together(tmp_path):
    """Each check alone passed (3 s file + 3 s silence) while the data was ~6 s old; the sum must fit MARKET_STALE_S."""
    p = _write(tmp_path / "live.json", {"BTC/USDT": _row(stale_ms=3000)})
    assert ms.snapshot_view("BTC/USDT", now=NOW + 3, path=p) is None
    p = _write(tmp_path / "live.json", {"BTC/USDT": _row(stale_ms=1000)})
    assert ms.snapshot_view("BTC/USDT", now=NOW + 1, path=p) is not None
