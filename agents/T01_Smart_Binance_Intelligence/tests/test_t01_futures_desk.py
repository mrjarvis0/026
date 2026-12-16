"""Futures desk (paper, long AND short, many coins): the maths, the wallet, the isolation from the real gate.

Run:  python -m pytest agents/T01_Smart_Binance_Intelligence/tests/test_t01_futures_desk.py -q
"""
import asyncio
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend import config
from backend.analysis import signals
from backend.data import database as db
from backend.trading import futures_desk as fd, performance

START = 1000.0


@pytest.fixture
def book(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "fut.db")
    monkeypatch.setattr(fd, "DIARY", tmp_path / "diary.jsonl")
    for k, v in {"USE_ATR_STOPS": True, "TRAIL_ENABLED": True, "FUT_LEVERAGE": 1, "FUT_START_BALANCE": START,
                 "FUT_MAX_POSITIONS": 5, "PAUSE_FLAGS_ENABLED": False}.items():
        monkeypatch.setattr(config, k, v)
    db.init_db()
    return fd.FuturesBook()


def sig(action, regime="trend", factor="macd", net=3.0):
    return signals.Signal(action, 0.5, f"{action} test", 100.0,
                          {"regime": regime, "dominant_factor": factor, "net_score": net, "adx": 30.0})


def test_fills_are_always_a_little_worse():
    assert fd.fill_price(100, True, "buy", 0.001) == pytest.approx(100.1)     # open long pays up
    assert fd.fill_price(100, False, "buy", 0.001) == pytest.approx(99.9)     # close long gets less
    assert fd.fill_price(100, True, "sell", 0.001) == pytest.approx(99.9)     # open short gets less
    assert fd.fill_price(100, False, "sell", 0.001) == pytest.approx(100.1)   # close short pays up


def test_a_short_wins_when_price_falls_and_the_wallet_matches_pnl(book):
    t = book.open("ETH/USDT", "sell", 100.0, 1.0)
    assert t["side"] == "sell" and t["stop_loss"] > t["entry_price"] > t["take_profit"]
    res = book.close(db.get_open_trades(mode=fd.MODE)[0], 95.0, "take_profit")
    assert res["pnl"] > 0
    assert book.balance() == pytest.approx(START + res["pnl"])               # no money appears or vanishes


def test_a_short_loses_when_price_rises_and_the_wallet_matches_pnl(book):
    book.open("ETH/USDT", "sell", 100.0, 1.0)
    res = book.close(db.get_open_trades(mode=fd.MODE)[0], 103.0, "stop_loss")
    assert res["pnl"] < 0
    assert book.balance() == pytest.approx(START + res["pnl"])


def test_a_long_round_trip_pays_both_fees(book):
    book.open("BTC/USDT", "buy", 100.0, 1.0)
    res = book.close(db.get_open_trades(mode=fd.MODE)[0], 100.0, "signal_flip")   # flat price: only costs remain
    assert res["pnl"] < 0
    assert book.balance() == pytest.approx(START + res["pnl"])


def test_stops_are_side_aware(book):
    long = {"side": "buy", "stop_loss": 98.0, "take_profit": 104.0}
    short = {"side": "sell", "stop_loss": 102.0, "take_profit": 96.0}
    assert fd.exit_for(long, 97.9) == "stop_loss" and fd.exit_for(long, 104.1) == "take_profit"
    assert fd.exit_for(short, 102.1) == "stop_loss" and fd.exit_for(short, 95.9) == "take_profit"
    assert fd.exit_for(long, 100) is None and fd.exit_for(short, 100) is None


def test_trailing_only_ratchets_toward_profit(book):
    short = {"side": "sell", "entry_price": 100.0, "stop_loss": 101.5}
    assert fd.trail_stop(short, 98.0) == pytest.approx(98.0 * (1 + config.TRAIL_PCT))   # price fell: stop comes down
    assert fd.trail_stop({**short, "stop_loss": 98.5}, 98.0) is None                   # never loosens
    assert fd.trail_stop(short, 101.0) is None                                          # not in profit
    long = {"side": "buy", "entry_price": 100.0, "stop_loss": 98.5}
    assert fd.trail_stop(long, 102.0) == pytest.approx(102.0 * (1 - config.TRAIL_PCT))


def test_check_exits_closes_a_short_on_a_gap_through_the_stop(book):
    book.open("SOL/USDT", "sell", 100.0, 1.0)
    done = book.check_exits({"SOLUSDT": 110.0})                                          # gapped far past the 101.5 stop
    assert [d["exit_reason"] for d in done] == ["stop_loss"]
    assert done[0]["pnl"] < -5                                                           # the gap is paid, not hidden


def test_leverage_loss_stops_at_the_margin_and_the_wallet_never_goes_negative(book, monkeypatch):
    monkeypatch.setattr(config, "FUT_LEVERAGE", 5)
    monkeypatch.setattr(config, "TRAIL_ENABLED", False)
    t = book.open("DOGE/USDT", "buy", 100.0, 0.2)
    assert t is not None
    liq = fd.liq_price("buy", t["entry_price"], 5)
    done = book.check_exits({"DOGEUSDT": liq - 1})
    assert done[0]["exit_reason"] == "liquidated"
    margin = t["quantity"] * t["entry_price"] / 5
    assert done[0]["pnl"] >= -(margin + 1.0) and book.balance() > 0


def test_a_stop_beyond_the_liquidation_price_is_refused(book, monkeypatch):
    monkeypatch.setattr(config, "FUT_LEVERAGE", 5)
    assert book.open("X/USDT", "buy", 100.0, 20.0) is None      # 1.5 x ATR = 30 % away, liquidation is ~19.5 %


def test_one_position_per_symbol_and_a_slot_limit(book, monkeypatch):
    assert book.open("A/USDT", "buy", 100.0, 1.0) and book.open("A/USDT", "sell", 100.0, 1.0) is None
    monkeypatch.setattr(config, "FUT_MAX_POSITIONS", 2)
    assert book.open("B/USDT", "sell", 100.0, 1.0) and book.open("C/USDT", "buy", 100.0, 1.0) is None


def test_a_target_that_cannot_pay_its_fees_is_refused(book):
    assert book.open("X/USDT", "buy", 100.0, 0.05) is None      # 3 x ATR = 0.15 % < fees x 3


def test_futures_trades_never_unlock_the_real_gate(book):
    for i in range(60):                                          # 60 perfect futures trades
        t = book.open(f"C{i}/USDT", "sell", 100.0, 1.0)
        book.close(db.get_open_trades(mode=fd.MODE)[0], 90.0, "take_profit")
    assert performance.compute_metrics(fd.MODE)["total_trades"] == 60
    assert performance.compute_metrics("paper")["total_trades"] == 0
    assert performance.is_real_trading_unlocked() is False


def _closed(side, pnl_pct, regime="trend", factor="macd"):
    return {"side": side, "pnl_pct": pnl_pct, "entry_regime": regime, "entry_factor": factor,
            "closed_at": datetime.now(timezone.utc).isoformat()}


def test_bucket_blocked_only_with_enough_trades_and_clear_losses(book):
    desk = fd.FuturesDesk()
    for _ in range(29):
        db.insert_trade({"mode": fd.MODE, "symbol": "A/USDT", "side": "sell", "entry_price": 1, "quantity": 1,
                         "opened_at": "2026-01-01", "entry_regime": "chop", "entry_factor": "rsi"})
    rows = [(i, -0.5 - (i % 3) * 0.1) for i in range(29)]       # 29 trades: too few, however bad
    for (i, p), tr in zip(rows, db.get_open_trades(mode=fd.MODE)):
        db.close_trade(tr["id"], 1, p, p, "stop_loss")
    assert desk.learn() == []
    db.insert_trade({"mode": fd.MODE, "symbol": "B/USDT", "side": "sell", "entry_price": 1, "quantity": 1,
                     "opened_at": "2026-01-01", "entry_regime": "chop", "entry_factor": "rsi"})
    last = db.get_open_trades(mode=fd.MODE)[0]
    db.close_trade(last["id"], 1, -0.6, -0.6, "stop_loss")      # the 30th
    notes = desk.learn()
    assert any("sell|regime=chop" in n for n in notes) and any("sell|factor=rsi" in n for n in notes)
    assert desk._blocked("sell", sig("sell", regime="chop", factor="rsi")) is not None
    assert desk._blocked("buy", sig("buy", regime="chop", factor="rsi")) is None     # the long side is untouched


def test_a_winning_bucket_is_never_blocked(book):
    desk = fd.FuturesDesk()
    for i in range(40):
        db.insert_trade({"mode": fd.MODE, "symbol": f"W{i}/USDT", "side": "buy", "entry_price": 1, "quantity": 1,
                         "opened_at": "2026-01-01", "entry_regime": "trend", "entry_factor": "macd"})
    for tr in db.get_open_trades(mode=fd.MODE):
        db.close_trade(tr["id"], 1, 0.5, 0.5, "take_profit")
    assert desk.learn() == [] and desk._state("fut_blocked") == {}


def test_an_expired_block_reopens_and_its_evidence_restarts(book):
    desk = fd.FuturesDesk()
    old = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
    db.set_state("fut_blocked", json.dumps({"sell|regime=chop": {"until": old, "n": 30, "mean_pnl_pct": -1, "t": -3}}))
    desk.learn()
    assert desk._state("fut_blocked") == {} and "sell|regime=chop" in desk._state("fut_since")


def test_evaluate_drops_the_forming_candle(book, monkeypatch):
    monkeypatch.setattr(config, "FUT_TIMEFRAME", "15m")
    tf = 900_000
    bars = [[i * tf, 100 + i * 0.01, 101 + i * 0.01, 99 + i * 0.01, 100 + i * 0.01, 10.0] for i in range(260)]
    closed_price = bars[-2][4]
    s_forming, _ = fd.evaluate(bars, now_ms=bars[-1][0] + tf // 2)       # last bar still forming
    s_closed, _ = fd.evaluate(bars, now_ms=bars[-1][0] + tf + 1)         # last bar closed
    assert s_forming.price == pytest.approx(closed_price) and s_closed.price == pytest.approx(bars[-1][4])


def test_universe_skips_stables_thin_quarterly_and_non_trading_coins(book, monkeypatch):
    monkeypatch.setattr(config, "FUT_UNIVERSE", 3)
    monkeypatch.setattr(config, "FUT_MIN_QUOTE_VOL", 1_000_000.0)
    rows = [{"symbol": s, "quoteVolume": str(v)} for s, v in
            [("BTCUSDT", 9e9), ("USDCUSDT", 8e9), ("ETHUSDT", 7e9), ("BTCUSDT_250328", 6e9), ("DEADUSDT", 5e9),
             ("THINUSDT", 5e5), ("SOLUSDT", 4e9), ("XRPUSDT", 3e9)]]
    got = fd.pick_universe(rows, trading={"BTCUSDT", "ETHUSDT", "SOLUSDT", "XRPUSDT", "THINUSDT", "USDCUSDT"})
    assert got == ["BTCUSDT", "ETHUSDT", "SOLUSDT"]
    assert "DEADUSDT" in fd.pick_universe(rows, trading=None)           # status unknown: filter off, not trading blind


def _cand(pair, action, price=100.0, net=3.0, **kw):
    return {"pair": pair, "sig": sig(action, net=net, **kw), "atr": 1.0, "price": price, "chg": 1.5}


def test_scan_opens_both_sides_skips_when_stopped_and_flips_on_a_reversal(book):
    on = {"v": True}
    desk = fd.FuturesDesk(running=lambda: on["v"])
    desk._act([_cand("UP/USDT", "buy"), _cand("DOWN/USDT", "sell"), _cand("FLAT/USDT", "hold")])
    sides = {p["symbol"]: p["side"] for p in book.open_positions()}
    assert sides == {"UP/USDT": "buy", "DOWN/USDT": "sell"}              # long AND short, hold ignored
    desk._act([_cand("UP/USDT", "sell"), _cand("DOWN/USDT", "sell")])    # UP reverses: the long closes, a short opens next scan
    assert {p["symbol"] for p in book.open_positions()} == {"DOWN/USDT", "UP/USDT"} and \
        {p["side"] for p in book.open_positions() if p["symbol"] == "UP/USDT"} == {"sell"}
    on["v"] = False                                                      # operator pressed Stop: no new entries
    desk._act([_cand("NEW/USDT", "buy")])
    assert "NEW/USDT" not in {p["symbol"] for p in book.open_positions()}


def test_emergency_stop_blocks_entries(book):
    from backend.safety import circuit_breaker
    circuit_breaker.emergency_stop()
    desk = fd.FuturesDesk()
    desk._act([_cand("UP/USDT", "buy")])
    assert book.open_positions() == []


def test_a_blocked_bucket_is_skipped_by_the_scan(book):
    desk = fd.FuturesDesk()
    db.set_state("fut_blocked", json.dumps({"sell|regime=chop": {"until": "2999-01-01", "n": 30, "mean_pnl_pct": -1, "t": -3}}))
    desk._act([_cand("DOWN/USDT", "sell", regime="chop"), _cand("UP/USDT", "buy", regime="chop")])
    assert {p["symbol"] for p in book.open_positions()} == {"UP/USDT"}
