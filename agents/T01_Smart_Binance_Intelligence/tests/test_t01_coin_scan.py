"""The spot bot watches every coin with a 1 USDT smallest order, not only the one on screen (2026-12-23).
Once per closed candle, paper only. Paper buys pay the ask, sales get the bid, and the spread counts as cost.

Run:  python -m pytest agents/T01_Smart_Binance_Intelligence/tests/test_t01_coin_scan.py -q
"""
import asyncio
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend import bot as bot_module, config
from backend.analysis import signals
from backend.analysis.signals import Signal
from backend.bot import TradingBot
from backend.data import collector, database as db, market_source as ms
from backend.trading.paper_engine import PaperEngine

REAL_LIST = getattr(collector, "small_order_symbols", None)
CANDLE = 900_000


@pytest.fixture
def desk(tmp_path, monkeypatch):
    """A running bot on DOGE plus a market: coins[symbol] = (price, action, net score) or an Exception."""
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "scan.db")
    monkeypatch.setattr(config, "MAX_CONCURRENT_POSITIONS", 3)
    db.init_db()
    coins, spread = {}, {}

    def bars(symbol, *a, **k):
        if isinstance(coins[symbol], Exception):
            raise coins[symbol]
        p = coins[symbol][0]
        return [[i * CANDLE, p, p, p, p, 1.0] for i in range(60)]

    def signal(df, params):
        price = float(df.iloc[-1]["close"])
        action, net = next(c[1:] for c in coins.values() if not isinstance(c, Exception) and c[0] == price)
        return Signal(action, 0.5, "test", price, {"net_score": net})

    def market(symbol):
        p, half = coins[symbol][0], spread.get(symbol, 0.0) / 2
        return ms.MarketView(p, p * (1 - half), p * (1 + half), [], [], "rest-fallback", {})

    monkeypatch.setattr(collector, "scan_symbols", lambda: list(coins), raising=False)
    monkeypatch.setattr(collector, "fetch_ohlcv", bars)
    monkeypatch.setattr(signals, "generate_signal", signal)
    monkeypatch.setattr(ms, "get_market", market)
    bot = TradingBot()
    bot.symbol, bot.running, bot.coins, bot.spread = "DOGE/USDT", True, coins, spread
    return bot


def held():
    return sorted(t["symbol"] for t in db.get_open_trades("paper"))


def scan(bot):
    return asyncio.run(bot.scan_once())


def test_best_scores_fill_the_slots_and_the_coin_on_screen_is_left_to_its_own_cycle(desk):
    desk.coins.update({"DOGE/USDT": (1.0, "buy", 9.0), "A/USDT": (2.0, "buy", 2.0), "B/USDT": (3.0, "buy", 5.0),
                       "C/USDT": (4.0, "buy", 4.0), "D/USDT": (5.0, "buy", 3.0), "E/USDT": (6.0, "hold", 1.0)})
    out = scan(desk)
    assert held() == ["B/USDT", "C/USDT", "D/USDT"]
    assert (out["scanned"], out["buys"], out["opened"]) == (5, 4, ["B/USDT", "C/USDT", "D/USDT"])


def test_a_coin_already_held_is_not_bought_again(desk):
    desk.coins["A/USDT"] = (2.0, "buy", 2.0)
    scan(desk), scan(desk)
    assert held() == ["A/USDT"]


def test_a_sell_signal_closes_a_held_coin_that_is_not_on_screen(desk):
    desk.coins["A/USDT"] = (2.0, "buy", 2.0)
    scan(desk)
    desk.coins["A/USDT"] = (2.0, "sell", -2.0)
    scan(desk)
    assert held() == [] and db.get_closed_trades("paper")[0]["exit_reason"] == "signal_sell"


def test_a005_is_told_about_a_new_coin_and_again_when_it_is_sold(desk):
    names = lambda: json.loads(Path(config.MARKET_WATCHLIST_PATH).read_text(encoding="utf-8"))["symbols"]
    desk.coins["A/USDT"] = (2.0, "buy", 2.0)
    scan(desk)
    assert names() == ["A/USDT", "DOGE/USDT"]
    desk.coins["A/USDT"] = (2.0, "sell", -2.0)
    scan(desk)
    assert names() == ["DOGE/USDT"]


def test_nothing_is_scanned_when_stopped_in_trend_mode_or_with_the_real_engine(desk, monkeypatch):
    desk.coins["A/USDT"] = (2.0, "buy", 2.0)
    desk.running = False
    assert scan(desk) is None
    desk.running = True
    monkeypatch.setattr(config, "ENTRY_MODE", "trend")
    assert scan(desk) is None
    monkeypatch.setattr(config, "ENTRY_MODE", "vote")
    monkeypatch.setattr(desk, "_active_engine", lambda: (None, "real"))
    assert scan(desk) is None and held() == []


def test_loss_limit_pause_flag_and_t03_veto_each_stop_an_entry(desk, monkeypatch):
    desk.coins["A/USDT"] = (2.0, "buy", 2.0)
    monkeypatch.setattr(bot_module.circuit_breaker, "trading_allowed", lambda *a: (False, "daily loss"))
    scan(desk)
    monkeypatch.setattr(bot_module.circuit_breaker, "trading_allowed", lambda *a: (True, "ok"))
    monkeypatch.setattr(bot_module.pause_flags, "reason", lambda s: "delisting")
    scan(desk)
    monkeypatch.setattr(bot_module.pause_flags, "reason", lambda s: None)
    asked = []
    monkeypatch.setattr(bot_module.engine, "apply_t03_veto",
                        lambda sig, symbol: asked.append(symbol) or Signal("hold", 0, "veto", sig.price, {"t03_veto": True}))
    scan(desk)
    assert held() == [] and asked == ["A/USDT"]


def test_one_unreadable_coin_does_not_stop_the_rest_but_a_dead_feed_is_an_error(desk):
    desk.coins.update({"A/USDT": OSError("down"), "B/USDT": (3.0, "buy", 2.0)})
    assert scan(desk)["errors"] == 1 and held() == ["B/USDT"]
    desk.coins.update({f"{c}/USDT": OSError("down") for c in "ABCDEFGH"})
    with pytest.raises(RuntimeError):
        scan(desk)


def test_a_candle_is_scanned_once_and_a_failed_scan_is_tried_again(desk, monkeypatch):
    results, ran = [{"scanned": 1}, OSError("down"), None, {"scanned": 1}], []

    async def scan_once():
        ran.append(1)
        r = results.pop(0)
        if isinstance(r, Exception):
            raise r
        return r

    monkeypatch.setattr(desk, "scan_once", scan_once)

    async def ticks():
        await desk._scan_tick(10 * CANDLE)
        await desk._scan_tick(10 * CANDLE + 60_000)        # same candle
        assert len(ran) == 1
        for n in range(4):                                  # next candle: fails, not running, works, done
            await desk._scan_tick(11 * CANDLE + n * 30_000)
        assert len(ran) == 4

    asyncio.run(ticks())


def test_paper_buys_at_the_ask_and_sells_at_the_bid(desk):
    desk.coins["A/USDT"], desk.spread["A/USDT"] = (2.0, "buy", 2.0), 0.002
    scan(desk)
    assert db.get_open_trades("paper")[0]["entry_price"] == pytest.approx(2.002)
    desk.coins["A/USDT"] = (2.0, "sell", -2.0)
    scan(desk)
    assert db.get_closed_trades("paper")[0]["exit_price"] == pytest.approx(1.998)


def test_the_cycle_of_the_coin_on_screen_uses_ask_and_bid_too(desk, monkeypatch):
    monkeypatch.setattr(desk, "_closed_bars", lambda b: b)
    desk.coins["DOGE/USDT"], desk.spread["DOGE/USDT"] = (2.0, "buy", 2.0), 0.002
    asyncio.run(desk._cycle())
    assert db.get_open_trades("paper")[0]["entry_price"] == pytest.approx(2.002)
    desk.coins["DOGE/USDT"] = (2.0, "sell", -2.0)
    asyncio.run(desk._cycle())
    assert db.get_closed_trades("paper")[0]["exit_price"] == pytest.approx(1.998)


def test_a_wide_spread_counts_as_cost_in_the_target_gate(desk):
    engine = PaperEngine()                       # target 3 x ATR = 0.9 % away; the fees alone need 0.6 %
    assert engine.open_trade("A/USDT", 2.0, atr=0.006, meta={"spread": 0.005}) is None
    assert engine.open_trade("A/USDT", 2.0, atr=0.006, meta={"spread": 0.0005}) is not None


def test_market_view_falls_back_to_the_last_price_without_a_book():
    assert (ms.MarketView(2.0, None, None, [], [], "x").buy, ms.MarketView(2.0, 0, 0, [], [], "x").sell) == (2.0, 2.0)
    view = ms.MarketView(2.0, 1.99, 2.01, [], [], "x")
    assert (view.buy, view.sell, view.spread) == (2.01, 1.99, pytest.approx(0.01, rel=0.01))


def test_the_coin_list_is_binance_spot_usdt_with_a_small_enough_order(monkeypatch):
    def market(cost, spot=True, active=True, quote="USDT"):
        return {"spot": spot, "active": active, "quote": quote, "limits": {"cost": {"min": cost}}}

    class Exchange:
        id = "binance"

        def load_markets(self):
            return {"PEPE/USDT": market(1.0), "BTC/USDT": market(5.0), "OFF/USDT": market(1.0, active=False),
                    "DOGE/USDT:USDT": market(1.0, spot=False), "DOGE/EUR": market(1.0, quote="EUR"),
                    "ODD/USDT": market(None)}

    monkeypatch.setattr(collector, "get_exchange", Exchange)
    assert REAL_LIST(1.0) == ["PEPE/USDT"]
    monkeypatch.setattr(Exchange, "id", "kraken")            # another venue's limits are not Binance's
    assert REAL_LIST(1.0) == []


def test_busy_coins_with_a_5_usdt_order_are_scanned_too_but_not_thin_or_pegged_ones(monkeypatch):
    """The operator's wish of 2026-12-24, with the wallet at 100 USDT."""
    market = lambda cost: {"spot": True, "active": True, "quote": "USDT", "limits": {"cost": {"min": cost}}}  # noqa: E731
    ticker = lambda volume, high=2.2: {"last": 2.0, "high": high, "low": 2.0, "quoteVolume": volume}  # noqa: E731

    class Exchange:
        id = "binance"
        down = False

        def load_markets(self):
            return {"PEPE/USDT": market(1.0), "SOL/USDT": market(5.0), "THIN/USDT": market(5.0), "USDC/USDT": market(5.0), "NEW/USDT": market(5.0), "HUGE/USDT": market(10.0), "NVDAB/USDT": market(5.0)}

        def fetch_tickers(self):
            if Exchange.down:
                raise OSError("down")
            return {"PEPE/USDT": ticker(1.0), "SOL/USDT": ticker(9e6), "THIN/USDT": ticker(4e5), "USDC/USDT": ticker(9e8, high=2.001), "HUGE/USDT": ticker(9e9), "NVDAB/USDT": ticker(9e9)}

    monkeypatch.setattr(collector, "get_exchange", Exchange)
    monkeypatch.setattr(collector, "small_order_symbols", REAL_LIST)
    monkeypatch.setattr(collector, "_retry", lambda f, *a, **k: f())
    assert collector.scan_symbols() == ["PEPE/USDT", "SOL/USDT"]
    Exchange.down = True
    assert collector.scan_symbols() == ["PEPE/USDT"]       # no tickers: scan what we did before, never guess the volume


def _move_last_close(minutes_ago):
    from datetime import datetime, timedelta, timezone
    at = (datetime.now(timezone.utc) - timedelta(minutes=minutes_ago)).isoformat()
    with db.get_conn() as con:
        con.execute("UPDATE trades SET closed_at=? WHERE status='closed'", (at,))
        con.commit()


def test_a_coin_is_not_bought_again_on_the_candle_its_trade_closed_on(desk):
    desk.coins["DOGE/USDT"] = (2.0, "buy", 2.0)
    asyncio.run(desk._cycle())
    desk.paper.close_trade(db.get_open_trades("paper")[0], 1.9, "stop_loss")
    _move_last_close(-1)       # a minute ahead: the candle cannot change under the test
    asyncio.run(desk._cycle()), asyncio.run(desk._cycle())
    assert held() == []
    assert len([a for a in desk.activity if "next candle" in a["message"]]) == 1     # said once, not every 12 s
    _move_last_close(16)
    asyncio.run(desk._cycle())
    assert held() == ["DOGE/USDT"]


def test_another_coins_close_does_not_hold_this_one_back(desk):
    desk.coins["A/USDT"] = (2.0, "buy", 2.0)
    scan(desk)
    desk.paper.close_trade(db.get_open_trades("paper")[0], 1.9, "stop_loss")
    _move_last_close(-1)       # a minute ahead: the candle cannot change under the test
    desk.coins["B/USDT"] = (3.0, "buy", 1.0)
    scan(desk)
    assert held() == ["B/USDT"]
