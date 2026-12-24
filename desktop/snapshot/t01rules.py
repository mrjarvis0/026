"""What T01's own rules allow now, asked from T01's code so the screen can never show an older copy of them,
and what its paper books had earned before the last reset (a reset must not hide a loss)."""
import sqlite3
import sys


def _before_reset(folder) -> dict | None:
    files = sorted(folder.glob("trades-before-reset-*.db"))
    if not files:
        return None
    con = sqlite3.connect(f"{files[-1].resolve().as_uri()}?mode=ro", uri=True, timeout=5)
    try:
        rows = con.execute("SELECT mode, COUNT(*), COALESCE(SUM(pnl > 0), 0), COALESCE(SUM(pnl), 0) FROM trades "
                           "WHERE status = 'closed' AND COALESCE(exit_reason, '') != 'reset' GROUP BY mode").fetchall()
    finally:
        con.close()
    return {"date": files[-1].stem[-10:], **{m: {"closed": n, "won": int(w), "pnl": round(p, 4)} for m, n, w, p in rows}}


def snapshot(root, args: dict) -> dict:
    home = root / "agents" / "T01_Smart_Binance_Intelligence"
    sys.path.insert(0, str(home))
    from backend import config
    from backend.analysis import risk

    def book(capital, wins, min_order, slots, start):
        return {"perTrade": round(risk.size_limit(capital, int(wins), min_order), 4), "minOrder": min_order, "slots": slots,
                "dayLossLimit": round(start * config.DAILY_LOSS_LIMIT_PCT, 4)}

    try:
        before = _before_reset(home / "data" / "archive")
    except sqlite3.Error:
        before = None
    return {
        # spot: the smallest order differs per coin, so only the cap is given
        "spot": {**book(args["spot"], args["spotWins"], 0.0, config.MAX_CONCURRENT_POSITIONS, config.PAPER_START_BALANCE), "minOrder": None},
        "futures": book(args["futures"], args["futuresWins"], config.MIN_ORDER_USDT, config.FUT_MAX_POSITIONS, config.FUT_START_BALANCE),
        "priceBelowCapital": config.PRICE_BELOW_CAPITAL, "before": before,
    }
