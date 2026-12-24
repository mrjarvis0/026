"""Position sizing and risk checks."""
from backend import config


def _stop_distance(price: float, atr: float, stop_mult: float = 0.0) -> float:
    """Absolute price distance to the stop.

    Volatility-adaptive when ATR stops are enabled and a real ATR reading is
    available (distance = ATR * multiplier); otherwise the flat STOP_LOSS_PCT of
    price. The multiplier is ATR_STOP_MULT unless the caller passes a wider
    ``stop_mult`` override (the loss-reflection engine raises it after a
    stop-out-driven losing streak). Keeping this in one place guarantees
    position_size and stop_loss_price always agree, so realized risk matches sizing.
    """
    if config.USE_ATR_STOPS and atr and atr > 0:
        mult = stop_mult if stop_mult and stop_mult > 0 else config.ATR_STOP_MULT
        return atr * mult
    return price * config.STOP_LOSS_PCT


def _target_distance(price: float, atr: float) -> float:
    """Absolute price distance to the take-profit (ATR-adaptive or flat %)."""
    if config.USE_ATR_STOPS and atr and atr > 0:
        return atr * config.ATR_TP_MULT
    return price * config.TAKE_PROFIT_PCT


def target_worth_it(price: float, atr: float, spread: float = 0.0) -> bool:
    """False when even hitting the take-profit would barely (or not) cover the fees and the spread."""
    round_trip = 2 * config.PAPER_FEE_PCT + spread
    return price > 0 and _target_distance(price, atr) / price >= config.MIN_TARGET_FEE_MULT * round_trip


def position_size(balance: float, price: float, mode: str = "paper",
                  open_count: int = 0, atr: float = 0.0,
                  stop_mult: float = 0.0) -> float:
    """Quantity to trade, sized by per-trade risk and capped by affordability.

    Two independent ceilings; the smaller wins:

    1. **Risk-based size** — a full stop-out costs at most ``risk_pct`` of
       balance:  ``qty = risk_pct * balance / stop_distance``. This is the
       knob the operator turns; realized risk never exceeds it. ``stop_distance``
       is the same volatility-adaptive (ATR) or flat-% distance the actual stop
       uses, so a wider volatility stop automatically shrinks the position.
    2. **Affordability cap** — split the *free* balance across the position
       slots still open, so ``MAX_CONCURRENT_POSITIONS`` can all fit in cash.
       This replaces the old fixed 0.30 notional cap, which silently dominated
       for every default and made the risk knob inert. The cap is now derived
       from concurrency, and the risk knob governs whenever the risk-based size
       is the smaller of the two (e.g. a wider stop or a lower risk_pct).
    """
    if price <= 0 or balance <= 0:
        return 0.0
    risk_pct = (config.RISK_PER_TRADE_PAPER if mode == "paper"
                else config.RISK_PER_TRADE_REAL)
    stop_distance = _stop_distance(price, atr, stop_mult)
    if stop_distance <= 0:
        return 0.0

    if mode == "paper":                      # the loss limit covers the two fees as well
        stop_distance += price * 2 * config.PAPER_FEE_PCT
    qty_risk = (balance * risk_pct) / stop_distance

    slots_left = max(1, config.MAX_CONCURRENT_POSITIONS - open_count)
    max_notional = balance / slots_left
    qty_cap = max_notional / price

    return round(min(qty_risk, qty_cap), 8)


def order_cap(capital: float, profitable_trades: int) -> float:
    """Most USDT one trade may use (operator's rule)."""
    proven = profitable_trades >= config.PROVEN_AFTER_WINS
    return capital * (config.POS_CAP_PCT_PROVEN if proven else config.POS_CAP_PCT)


def size_limit(capital: float, profitable_trades: int, needed: float) -> float:
    """``order_cap``, rounded up to ``needed`` (the exchange's smallest workable order) when that is close."""
    cap = order_cap(capital, profitable_trades)
    return needed if cap < needed <= capital * config.MIN_ORDER_MAX_PCT else cap


def refusal(price: float, notional: float, capital: float, needed: float) -> str | None:
    """Why the operator's rules or the exchange forbid this order, or None."""
    if config.PRICE_BELOW_CAPITAL and price >= capital:
        return f"coin price {price:g} is not below the capital {capital:.2f} USDT"
    if notional < needed - 1e-9:
        return f"order {notional:.2f} USDT is under the exchange minimum {needed:.2f} USDT"
    return None


def stop_loss_price(entry: float, side: str = "buy", atr: float = 0.0,
                    stop_mult: float = 0.0) -> float:
    dist = _stop_distance(entry, atr, stop_mult)
    if side == "buy":
        return round(entry - dist, 8)
    return round(entry + dist, 8)


def take_profit_price(entry: float, side: str = "buy", atr: float = 0.0) -> float:
    dist = _target_distance(entry, atr)
    if side == "buy":
        return round(entry + dist, 8)
    return round(entry - dist, 8)


def maybe_trail_stop(current_stop: float | None, price: float, entry: float,
                     side: str = "buy") -> float | None:
    """New stop for a profitable long that should trail, else None.

    Only ratchets the stop in the profitable direction (up, for a long) once the
    trade is in profit; it never loosens an existing stop. Returns None when
    trailing is disabled, the trade isn't in profit, or the trailed level would
    not improve on the current stop.
    """
    if not config.TRAIL_ENABLED or side != "buy" or price <= entry:
        return None
    candidate = round(price * (1 - config.TRAIL_PCT), 8)
    if current_stop is None or candidate > current_stop:
        return candidate
    return None


def can_open_position(open_count: int) -> bool:
    return open_count < config.MAX_CONCURRENT_POSITIONS
