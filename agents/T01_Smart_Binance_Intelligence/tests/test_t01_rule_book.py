"""The rule book at T01's door: it can stop a new entry and nothing else.

Run:  python -m pytest agents/T01_Smart_Binance_Intelligence/tests/test_t01_rule_book.py -q
"""
import asyncio
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend import config
from backend.analysis.signals import Signal
from backend.bot import TradingBot
from backend.data import collector, database as db, market_source as ms
from backend.safety import rule_book as rb
from backend.trading import futures_desk as fd

NOW = datetime(2026, 12, 23, 12, tzinfo=timezone.utc)
FINE = dict(price=100.0, stop=97.0, target=106.0, cost_pct=.002, risk_pct=.01, now=NOW)


@pytest.fixture(autouse=True)
def book(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "t01_rules.db")
    monkeypatch.setattr(config, "PAUSE_FLAGS_PATH", tmp_path / "pause_flags.json")
    monkeypatch.setattr(config, "RULE_BOOK_ENABLED", True)
    db.init_db()


def closed(pnl, minutes_ago):
    at = (NOW - timedelta(minutes=minutes_ago)).isoformat()
    tid = db.insert_trade({"mode": "paper", "symbol": "X/USDT", "side": "buy", "entry_price": 1.0, "quantity": 1.0, "stop_loss": .9, "take_profit": 1.2, "opened_at": at})
    with db.get_conn() as con:
        con.execute("UPDATE trades SET status='closed', pnl=?, closed_at=? WHERE id=?", (pnl, at, tid))
        con.commit()


def test_a_sound_trade_passes():
    assert rb.refusal("paper", **FINE) is None


@pytest.mark.parametrize("change, rule", [({"stop": 99.0}, "R06"), ({"target": 103.0}, "R07"), ({"stop": 100.0}, "R03"), ({"cost_pct": .004}, "R06")])
def test_each_price_rule_refuses_and_names_itself(change, rule):
    assert rb.refusal("paper", **{**FINE, **change}).startswith(rule)


def calendar(as_of=NOW, quiet=(-30, 60)):
    at = NOW + timedelta(minutes=20)
    config.MACRO_CALENDAR_PATH.write_text(json.dumps({"schema": 1, "as_of": as_of.isoformat(), "events": [
        {"id": "gdp:x", "title": "US economic growth (GDP)", "at": NOW.isoformat(), "quiet": None},
        {"id": "cpi:x", "title": "US consumer prices (CPI)", "at": at.isoformat(), "quiet": [(at + timedelta(minutes=m)).isoformat() for m in quiet]}]}), encoding="utf-8")


def test_no_new_trade_around_big_news():
    calendar()
    said = rb.refusal("paper", **FINE)
    assert said == "R11: US consumer prices (CPI) at 12:20 UTC, no new trade until 13:20 UTC"
    assert rb.refusal("paper_futures", **FINE) == said
    at = lambda m: rb.refusal("paper", **{**FINE, "now": NOW + timedelta(minutes=m)})  # noqa: E731
    assert (at(-11), at(80)) == (None, None) and at(-10) and at(79), "from 30 minutes before to 60 after, and not a minute more"


@pytest.mark.parametrize("text", [None, "{torn", '{"as_of": "2026-12-23T12:00:00+00:00"}'])
def test_without_a_calendar_t01_trades_as_before_and_says_so_once(text, caplog):
    if text:
        config.MACRO_CALENDAR_PATH.write_text(text, encoding="utf-8")
    rb._told.clear()
    assert [rb.refusal("paper", **FINE) for _ in range(3)] == [None] * 3
    assert sum("R11 is not checked" in r.getMessage() for r in caplog.records) == 1


def test_an_old_calendar_counts_as_none():
    calendar(as_of=NOW - timedelta(days=9))
    assert rb.refusal("paper", **FINE) is None


def test_three_losses_in_a_row_mean_an_hour_off():
    for m in (50, 40, 30):
        closed(-1.0, m)
    assert rb.refusal("paper", **FINE).startswith("R12")
    assert rb.refusal("paper", **{**FINE, "now": NOW + timedelta(minutes=31)}) is None
    assert rb.refusal("paper_futures", **FINE) is None  # each desk has its own streak
    closed(+1.0, 5)
    assert rb.refusal("paper", **FINE) is None


def test_a_wallet_far_under_its_best_and_too_much_open_risk_stop_new_trades():
    db.record_equity("paper", 10.0, 10.0)
    db.record_equity("paper", 7.9, 7.9)
    assert rb.refusal("paper", **FINE).startswith("R16")
    db.record_equity("paper", 9.9, 9.9)
    db.insert_trade({"mode": "paper", "symbol": "Y/USDT", "side": "buy", "entry_price": 1.0, "quantity": 2.5, "stop_loss": .9, "take_profit": 1.2, "opened_at": NOW.isoformat()})
    assert rb.refusal("paper", **FINE).startswith("R13")  # 0.25 of 9.9 is at risk, 1 % more is over 3 %


def test_when_the_rules_cannot_be_checked_the_entry_stays_out(monkeypatch):
    monkeypatch.setattr(db, "get_closed_trades", lambda *a: 1 / 0)
    assert "could not be checked" in rb.refusal("paper", **FINE)


def test_only_a_rule_that_passed_its_exam_can_stop_a_trade():
    said = {"up": ["I01"], "down": ["S03", "J07", "O01"], "passed_up": [], "passed_down": []}
    assert rb.against(said, "buy") is None
    assert "S03" in rb.against({**said, "passed_down": ["S03"]}, "buy")
    assert rb.against({**said, "passed_down": ["S03"]}, "sell") is None and rb.against(None, "buy") is None


def bars(n=400, price=100.0):
    return [[i * 900_000, price, price * 1.01, price * .99, price * (1 + .004 * ((i * 7) % 5 - 2)), 1.0] for i in range(n)]


def test_the_engine_answers_t01_and_a_broken_one_is_silent():
    said = rb.voices(bars(), "1h")
    assert set(said) == {"up", "down", "passed_up", "passed_down"} and said["up"] + said["down"]
    assert rb.voices([], "1h") is None


def cycle(monkeypatch, said=None, spread=0.0):
    monkeypatch.setattr(collector, "fetch_ohlcv", lambda *a, **k: bars())
    monkeypatch.setattr(ms, "get_market", lambda s: ms.MarketView(100.0, 100.0, 100.0, [], [], "a005", {}))
    monkeypatch.setattr(rb, "voices", lambda *a: said)
    bot = TradingBot()
    bot.symbol, bot.timeframe = "BTC/USDT", "1h"
    from backend.analysis import signals
    monkeypatch.setattr(signals, "generate_signal", lambda df, p: Signal("buy", .9, "test", 100.0, {}))
    asyncio.run(bot._cycle())
    return bot


def test_the_diary_of_a_trade_keeps_what_the_rules_said(monkeypatch):
    said = {"up": ["I01"], "down": ["S03"], "passed_up": [], "passed_down": []}
    cycle(monkeypatch, said)
    (t,) = db.get_open_trades("paper")
    assert json.loads(t["entry_context"])["rules"] == said


def test_a_silent_engine_stops_nothing_but_the_safety_rules_still_stand(monkeypatch):
    cycle(monkeypatch, None)
    assert len(db.get_open_trades("paper")) == 1


def test_a_proven_rule_against_it_stops_the_buy_and_says_so(monkeypatch):
    bot = cycle(monkeypatch, {"up": [], "down": ["J07"], "passed_up": [], "passed_down": ["J07"]})
    assert db.get_open_trades("paper") == [] and any("[RULES]" in a["message"] and "J07" in a["message"] for a in bot.activity)


def test_fees_too_big_for_the_risk_stop_the_buy_and_say_so(monkeypatch):
    monkeypatch.setattr(config, "PAPER_FEE_PCT", .003)
    monkeypatch.setattr(config, "MIN_TARGET_FEE_MULT", 0.0)
    bot = cycle(monkeypatch, None)
    assert db.get_open_trades("paper") == [] and any("[RULES]" in a["message"] and "R06" in a["message"] for a in bot.activity)


def test_the_futures_desk_asks_too():
    from backend.analysis.signals import Signal as Sig
    cand = lambda pair, side, atr, rules=None: {"pair": pair, "price": 100.0, "atr": atr, "chg": 0.0, "rules": rules,  # noqa: E731
                                                "sig": Sig(side, .9, "test", 100.0, {"net_score": 3.0, "regime": "up", "dominant_factor": "x"})}
    desk = fd.FuturesDesk()
    desk._act([cand("CALM/USDT", "buy", .4), cand("WILD/USDT", "sell", 2.0, {"up": [], "down": ["S03"], "passed_up": [], "passed_down": []}),
               cand("AGAINST/USDT", "sell", 2.0, {"up": ["J07"], "down": [], "passed_up": ["J07"], "passed_down": []})])
    (t,) = desk.book.open_positions()
    assert t["symbol"] == "WILD/USDT" and json.loads(t["entry_context"])["rules"]["down"] == ["S03"]


def test_the_rule_book_has_no_way_to_trade_or_to_loosen_a_limit():
    """Read as text: the module may not name an order, a key, a wallet change or the real-money gate."""
    src = Path(rb.__file__).read_text(encoding="utf-8").split('"""', 2)[2]
    assert not re.search(r"(?<!get_)open_trade|close_trade|insert_trade|update_|set_state|record_equity|API_KEY|SECRET|real_engine|create_order|setattr|config\.\w+\s*=", src)
    root = Path(rb.__file__).resolve().parents[4] / "A009_Technical_Pattern_Intelligence" / "rulebook"
    for path in root.glob("*.py"):
        assert not re.search(r"urllib|requests|socket|subprocess|os\.environ|eval\(|exec\(|API_KEY|\bopen\(", path.read_text(encoding="utf-8")), path.name
    assert "rule_book" not in (Path(rb.__file__).parents[1] / "trading" / "real_engine.py").read_text(encoding="utf-8")
