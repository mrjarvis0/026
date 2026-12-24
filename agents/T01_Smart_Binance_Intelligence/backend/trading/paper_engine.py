"""Paper trading engine — simulated wallet, real market prices, no real money."""
import json
from datetime import datetime, timedelta, timezone

from backend import config
from backend.analysis import risk
from backend.data import collector, database as db
from backend.trading import fees

MODE = "paper"
# A trend position follows the daily rule: no stop, no target, no trailing, kept while the app is closed.
TREND = "trend_rule"
# A restart faster than this (crash, auto-restart) is not "the app was closed".
LEFT_OPEN_AFTER_S = 60
_MARKS = "paper_last_marks"
_BEAT = "paper_heartbeat"     # written while the service is alive, whether or not the bot trades


def _not_before_last_close(stamp: str) -> str:
    """The bus relay skips a close stamped earlier than one it already sent."""
    newest = db.get_closed_trades(limit=1)
    if not newest or not newest[0]["closed_at"] or newest[0]["closed_at"] < stamp:
        return stamp
    return (datetime.fromisoformat(newest[0]["closed_at"]) + timedelta(microseconds=1)).isoformat()


class PaperEngine:
    refusal: str | None = None     # why the last entry was refused by the trade rules

    def __init__(self, start_balance: float | None = None):
        stored = db.get_state("paper_balance")
        if stored is not None:
            self.balance = float(stored)
        else:
            self.balance = start_balance or config.PAPER_START_BALANCE
            db.set_state("paper_balance", str(self.balance))

    # ---------- balance helpers ----------
    def _save_balance(self):
        db.set_state("paper_balance", str(self.balance))

    def reset(self, start_balance: float | None = None):
        # Close any open paper positions at entry (0 PnL) so the wallet is a true
        # clean slate — no phantom holdings the reset cash no longer backs.
        for pos in self.open_positions():
            db.close_trade(pos["id"], pos["entry_price"], 0.0, 0.0, "reset")
        self.balance = start_balance or config.PAPER_START_BALANCE
        self._save_balance()
        db.record_equity(MODE, self.balance, self.balance)
        # A fresh wallet also resets the self-tuner's baseline (see engine.self_tune).
        db.set_state("tune_last_trades", "0")

    # ---------- app closed ----------
    def last_marks(self) -> dict:
        """{symbol: [price, iso time]} - the last price the bot saw for each held symbol."""
        try:
            return json.loads(db.get_state(_MARKS) or "{}")
        except json.JSONDecodeError:
            return {}

    def remember_marks(self, mark_prices: dict[str, float], at: str | None = None) -> None:
        held = {p["symbol"] for p in self.open_positions()}
        if not held:
            return
        at = at or datetime.now(timezone.utc).isoformat()
        marks = self.last_marks()
        marks.update({s: [p, at] for s, p in mark_prices.items() if s in held and p > 0})
        db.set_state(_MARKS, json.dumps(marks))

    def heartbeat(self, at: str | None = None) -> None:
        db.set_state(_BEAT, at or datetime.now(timezone.utc).isoformat())

    def _reload_balance(self) -> None:
        """The wallet on disk is the truth: another instance or loop may have changed it."""
        self.balance = float(db.get_state("paper_balance", str(self.balance)))

    def close_left_open(self) -> list[dict]:
        """On start: positions the app left behind are booked at the last price and time it saw
        (the operator's rule: app off = trade closed). The desktop app force-kills the service,
        so this cannot be done at shutdown."""
        self._reload_balance()
        now, closed = datetime.now(timezone.utc), []

        def age(stamp: str) -> float:
            return (now - datetime.fromisoformat(stamp)).total_seconds()

        try:
            beat = db.get_state(_BEAT)
            if beat and age(beat) < LEFT_OPEN_AFTER_S:   # a service was just alive: not "app closed"
                return []
        except (TypeError, ValueError):
            pass
        marks = self.last_marks()
        for pos in self.open_positions():
            if pos.get("entry_factor") == TREND:     # held for weeks: reselling on every restart pays fees daily
                continue
            try:
                price, seen_at = marks[pos["symbol"]]
                age(seen_at)
                price = float(price)
            except (KeyError, TypeError, ValueError):
                continue   # no usable price: leave it open for the cycle, never invent a loss
            result = self.close_trade(pos, price, "app_closed", closed_at=_not_before_last_close(seen_at))
            if result:
                closed.append(result)
        return closed

    def open_positions(self) -> list[dict]:
        return db.get_open_trades(mode=MODE)

    def equity(self, mark_prices: dict[str, float]) -> float:
        """balance + unrealized value of open positions at current prices."""
        eq = self.balance
        for pos in self.open_positions():
            price = mark_prices.get(pos["symbol"], pos["entry_price"])
            eq += pos["quantity"] * price
        return eq

    def _open_cost(self) -> float:
        """Cost-basis value of ALL open positions (qty * entry). Used for the
        equity-curve snapshot so it isn't understated when several are open."""
        return sum(p["quantity"] * p["entry_price"] for p in self.open_positions())

    # ---------- trade actions ----------
    def open_trade(self, symbol: str, price: float, reason: str = "",
                   atr: float = 0.0, meta: dict | None = None) -> dict | None:
        self.refusal = None
        if not risk.can_open_position(len(self.open_positions())):
            return None
        # one position per symbol at a time
        if any(p["symbol"] == symbol for p in self.open_positions()):
            return None

        meta = meta or {}
        if not risk.target_worth_it(price, atr, meta.get("spread", 0.0)):
            return None

        self._reload_balance()
        stop_mult = float(meta.get("stop_mult", 0.0) or 0.0)
        stop_mult = min(stop_mult, config.ATR_TP_MULT / config.MIN_REWARD_RISK)  # 0 stays "default"
        qty = risk.position_size(self.balance, price, mode=MODE,
                                 open_count=len(self.open_positions()),
                                 atr=atr, stop_mult=stop_mult)
        capital = self.balance + self._open_cost()
        stop = risk.stop_loss_price(price, "buy", atr, stop_mult)
        # large enough that even the sale at the stop is still an order the exchange accepts
        needed = (collector.min_order(symbol) or config.MIN_ORDER_USDT) * 1.01 * price / max(stop, price / 2)
        qty = min(qty, risk.size_limit(capital, db.count_wins(MODE), needed) / price)
        self.refusal = risk.refusal(price, qty * price, capital, needed)
        if self.refusal:
            return None
        # Entry cost includes the taker fee, so the wallet is debited what a real
        # fill would actually cost. The affordability check uses that same figure.
        cost = fees.entry_cost(qty, price, config.PAPER_FEE_PCT)
        if qty <= 0 or cost > self.balance:
            return None

        self.balance -= cost
        self._save_balance()

        trade = {
            "mode": MODE,
            "symbol": symbol,
            "side": "buy",
            "entry_price": price,
            "quantity": qty,
            "stop_loss": stop,
            "take_profit": risk.take_profit_price(price, "buy", atr),
            "entry_reason": reason,
            "entry_factor": meta.get("factor"),
            "entry_regime": meta.get("regime"),
            "entry_adx": meta.get("adx"),
            "entry_context": json.dumps(meta["context"]) if meta.get("context") else None,
            "opened_at": datetime.now(timezone.utc).isoformat(),
        }
        trade_id = db.insert_trade(trade)
        trade["id"] = trade_id
        self.remember_marks({symbol: price})
        # equity = free cash + value of every open position (this one included)
        db.record_equity(MODE, self.balance, self.balance + self._open_cost())
        return trade

    def open_trend_trade(self, symbol: str, price: float, reason: str, context: dict | None = None) -> dict | None:
        """Long until the trend rule turns down, within the same size rules as any entry."""
        positions = self.open_positions()
        if not price > 0 or any(p["symbol"] == symbol for p in positions) or not risk.can_open_position(len(positions)):
            return None
        self._reload_balance()
        capital = self.balance + self._open_cost()
        needed = collector.min_order(symbol) or config.MIN_ORDER_USDT
        qty = min(self.balance / (price * (1 + config.PAPER_FEE_PCT)),
                  risk.size_limit(capital, db.count_wins(MODE), needed) / price)
        self.refusal = risk.refusal(price, qty * price, capital, needed)
        if self.refusal or not qty > 0:
            return None
        self.balance -= fees.entry_cost(qty, price, config.PAPER_FEE_PCT)
        self._save_balance()
        trade = {"mode": MODE, "symbol": symbol, "side": "buy", "entry_price": price, "quantity": qty,
                 "stop_loss": None, "take_profit": None, "entry_reason": reason, "entry_factor": TREND,
                 "entry_regime": "trend", "entry_adx": None,
                 "entry_context": json.dumps(context) if context else None,
                 "opened_at": datetime.now(timezone.utc).isoformat()}
        trade["id"] = db.insert_trade(trade)
        self.remember_marks({symbol: price})
        db.record_equity(MODE, self.balance, self.balance + self._open_cost())
        return trade

    def close_trade(self, position: dict, price: float, reason: str = "",
                    closed_at: str | None = None) -> dict | None:
        """None when the trade was already closed (nothing is paid)."""
        qty = position["quantity"]
        entry = position["entry_price"]
        # Both legs bear the fee: proceeds are net of the exit fee, and the entry
        # cost basis includes the entry fee — so PnL is the true round-trip result.
        pnl, pnl_pct = fees.round_trip_pnl(entry, price, qty, config.PAPER_FEE_PCT)

        # mark it closed first: only the caller that actually closed it gets paid
        if not db.close_trade(position["id"], price, pnl, pnl_pct, reason, closed_at=closed_at):
            return None
        self._reload_balance()
        self.balance += fees.exit_proceeds(qty, price, config.PAPER_FEE_PCT)
        self._save_balance()
        # equity = free cash + value of positions STILL open after this close
        db.record_equity(MODE, self.balance, self.balance + self._open_cost())
        return {
            "id": position["id"],
            "symbol": position["symbol"],
            "pnl": round(pnl, 4),
            "pnl_pct": round(pnl_pct, 2),
            "exit_reason": reason,
        }

    def check_exits(self, mark_prices: dict[str, float]) -> list[dict]:
        """Trail profitable stops, then close positions that hit stop / target."""
        closed = []
        for pos in self.open_positions():
            price = mark_prices.get(pos["symbol"])
            if price is None or pos.get("entry_factor") == TREND:
                continue
            # Ratchet the stop up on a profitable long before testing exits, so a
            # pullback from a new high locks in gain instead of round-tripping.
            new_stop = risk.maybe_trail_stop(pos.get("stop_loss"), price, pos["entry_price"])
            if new_stop is not None:
                pos["stop_loss"] = new_stop
                db.update_trade_stop_loss(pos["id"], new_stop)
            if pos["stop_loss"] and price <= pos["stop_loss"]:
                closed.append(self.close_trade(pos, price, "stop_loss"))
            elif pos["take_profit"] and price >= pos["take_profit"]:
                closed.append(self.close_trade(pos, price, "take_profit"))
        return [c for c in closed if c]
