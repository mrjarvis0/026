"""Paper trading engine — simulated wallet, real market prices, no real money."""
import json
from datetime import datetime, timezone

from backend import config
from backend.analysis import risk
from backend.data import database as db
from backend.trading import fees

MODE = "paper"


class PaperEngine:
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
        if not risk.can_open_position(len(self.open_positions())):
            return None
        # one position per symbol at a time
        if any(p["symbol"] == symbol for p in self.open_positions()):
            return None

        if not risk.target_worth_it(price, atr):
            return None

        meta = meta or {}
        stop_mult = float(meta.get("stop_mult", 0.0) or 0.0)
        stop_mult = min(stop_mult, config.ATR_TP_MULT / config.MIN_REWARD_RISK)  # 0 stays "default"
        qty = risk.position_size(self.balance, price, mode=MODE,
                                 open_count=len(self.open_positions()),
                                 atr=atr, stop_mult=stop_mult)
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
            "stop_loss": risk.stop_loss_price(price, "buy", atr, stop_mult),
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
        # equity = free cash + value of every open position (this one included)
        db.record_equity(MODE, self.balance, self.balance + self._open_cost())
        return trade

    def close_trade(self, position: dict, price: float, reason: str = "") -> dict:
        qty = position["quantity"]
        entry = position["entry_price"]
        # Both legs bear the fee: proceeds are net of the exit fee, and the entry
        # cost basis includes the entry fee — so PnL is the true round-trip result.
        pnl, pnl_pct = fees.round_trip_pnl(entry, price, qty, config.PAPER_FEE_PCT)

        self.balance += fees.exit_proceeds(qty, price, config.PAPER_FEE_PCT)
        self._save_balance()

        db.close_trade(position["id"], price, pnl, pnl_pct, reason)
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
            if price is None:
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
        return closed
