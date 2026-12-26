"""Central configuration, loaded from environment variables (.env)."""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def _get_float(key: str, default: float) -> float:
    try:
        return float(os.getenv(key, default))
    except (TypeError, ValueError):
        return default


def _get_int(key: str, default: int) -> int:
    try:
        return int(os.getenv(key, default))
    except (TypeError, ValueError):
        return default


def _get_bool(key: str, default: bool) -> bool:
    val = os.getenv(key)
    if val is None:
        return default
    return val.strip().lower() in ("1", "true", "yes", "on")


# --- Operator's trade rules (2026-12-22), paper books. Not read from .env: change them here. ---
MIN_TIMEFRAME = "15m"                 # no trade on anything shorter
PRICE_BELOW_CAPITAL = True            # only coins priced below the wallet's capital
POS_CAP_PCT = 0.10                    # most of the capital one trade may use ...
POS_CAP_PCT_PROVEN = 0.26             # ... and after this many profitable trades
PROVEN_AFTER_WINS = 100
MIN_ORDER_USDT = 5.0                  # Binance rejects smaller orders, so paper does too (used when unknown)
MIN_ORDER_MAX_PCT = 0.12              # an order may be rounded up to that minimum, but no further than this
SCAN_MIN_ORDER_USDT = 1.0             # the spot bot also watches every USDT coin that accepts an order this small
SCAN_BIG_MIN_ORDER_USDT = 5.0         # ... and, with the 100 USDT wallet (operator, 2026-12-24), coins with this smallest order
# Tokenized shares, funds and gold trade like coins on Binance but are none, and the exchange list does not mark them.
# ponytail: a name list (as in research/green_run/runup.py); a new listing needs adding here.
SCAN_NOT_COINS = frozenset(("PAXG XAUT ANTB AVGOB BABAB BMNRB BNCB COINB CRCLB CRWVB DRAMB EWYB GOOGLB INTCB IRENB KORUB LITEB MINIMAXB MRVLB MSTRB MUB "
                            "MUUB NBISB NVDAB QQQB SKDDB SKHYB SNDKB SNXXB SOXLB SOXSB SPCXB TQQQB TSLAB TSMB AMDB AXTIB HOODB METAB MRNAB QNTB").split())
SCAN_BIG_MIN_VOLUME = 5_000_000.0     # ... when they trade this much USDT a day: a thin coin's spread eats the trade


def tradeable_timeframe(tf: str) -> str:
    """``tf`` if it is MIN_TIMEFRAME or longer, else MIN_TIMEFRAME (also for anything unreadable)."""
    minutes = {"m": 1, "h": 60, "d": 1440, "w": 10080}
    try:
        long_enough = int(tf[:-1]) * minutes[tf[-1]] >= 15
    except (KeyError, ValueError, TypeError, IndexError):
        long_enough = False
    return tf if long_enough else MIN_TIMEFRAME


# --- Binance credentials (only used for real trading) ---
BINANCE_API_KEY = os.getenv("BINANCE_API_KEY", "")
BINANCE_API_SECRET = os.getenv("BINANCE_API_SECRET", "")
BINANCE_TESTNET = _get_bool("BINANCE_TESTNET", True)

# --- Paper trading ---
PAPER_START_BALANCE = _get_float("PAPER_START_BALANCE", 100.0)   # operator, 2026-12-24 (was 10)
# Round-trip trading fee applied to paper fills so simulated PnL is net-of-fee
# (0.001 = 0.10 %, Binance spot taker default).
PAPER_FEE_PCT = _get_float("PAPER_FEE_PCT", 0.001)
# Fee used when recording REAL fills. The exchange charges the real account on
# both legs, so the DB-recorded PnL subtracts the same round-trip fee — set this
# to your actual VIP/maker tier so paper and real metrics stay comparable (F2).
REAL_FEE_PCT = _get_float("REAL_FEE_PCT", 0.001)

# --- Accuracy gate ---
ACCURACY_UNLOCK_THRESHOLD = _get_float("ACCURACY_UNLOCK_THRESHOLD", 70.0)
ACCURACY_MIN_TRADES = _get_int("ACCURACY_MIN_TRADES", 50)

# --- Risk ---
RISK_PER_TRADE_PAPER = _get_float("RISK_PER_TRADE_PAPER", 0.01)
RISK_PER_TRADE_REAL = _get_float("RISK_PER_TRADE_REAL", 0.01)
STOP_LOSS_PCT = _get_float("STOP_LOSS_PCT", 0.02)
TAKE_PROFIT_PCT = _get_float("TAKE_PROFIT_PCT", 0.04)
MAX_CONCURRENT_POSITIONS = _get_int("MAX_CONCURRENT_POSITIONS", 3)
DAILY_LOSS_LIMIT_PCT = _get_float("DAILY_LOSS_LIMIT_PCT", 0.03)

# --- Adaptive (ATR) stops & trailing ---
# When enabled and an ATR reading is available, stop/target distances scale with
# recent volatility (ATR * multiplier) instead of a flat % of price — tighter in
# calm tape, wider in volatile tape. Falls back to STOP_LOSS_PCT/TAKE_PROFIT_PCT
# whenever ATR is missing (e.g. too few bars), so behaviour is never worse than
# the fixed-% baseline.
USE_ATR_STOPS = _get_bool("USE_ATR_STOPS", True)
ATR_PERIOD = _get_int("ATR_PERIOD", 14)
ATR_STOP_MULT = _get_float("ATR_STOP_MULT", 1.5)    # stop distance = ATR * this
ATR_TP_MULT = _get_float("ATR_TP_MULT", 3.0)        # target distance = ATR * this (2:1 RR)
# Paper entries only: the target must be at least this many round-trip fees away, and a stop that
# reflection widened is capped so the reward stays this many times the risk.
MIN_TARGET_FEE_MULT = _get_float("MIN_TARGET_FEE_MULT", 3.0)
MIN_REWARD_RISK = _get_float("MIN_REWARD_RISK", 1.5)
# Trailing stop: once a long is in profit, ratchet the stop up to lock gains.
# Never loosens a stop; only moves it in the profitable direction.
TRAIL_ENABLED = _get_bool("TRAIL_ENABLED", True)
TRAIL_PCT = _get_float("TRAIL_PCT", 0.015)          # trail distance below peak (1.5%)

# --- Regime & loss-reflection (roadmap #16) ---
# ADX at/above this reads as a trending regime; below it as chop/range. Used to
# label each trade's entry regime so the reflection engine can tell "lost in chop"
# apart from "lost in a trend" and correct the specific cause.
ADX_TREND_MIN = _get_float("ADX_TREND_MIN", 20.0)
# Reflection only acts once it has at least this many recent closed trades and the
# recent loss rate is elevated — so it reacts to a real losing streak, not noise.
REFLECT_MIN_TRADES = _get_int("REFLECT_MIN_TRADES", 8)
REFLECT_LOSS_RATE = _get_float("REFLECT_LOSS_RATE", 0.4)   # >40% recent losses -> diagnose

# --- Bot lifecycle ---
# Start the bot loop (paper unless the real gate is fully open) as soon as the service is up.
# An emergency stop still wins: it is never auto-cleared.
AUTO_START = _get_bool("AUTO_START", True)

# --- Server ---
HOST = os.getenv("HOST", "127.0.0.1")
PORT = _get_int("PORT", 8000)
# Extra hostnames allowed to reach the API (comma-separated), e.g. a LAN IP.
# Leave empty to restrict to localhost only (secure default).
TRUSTED_HOSTS = [h.strip() for h in os.getenv("TRUSTED_HOSTS", "").split(",") if h.strip()]

# --- T03 Strategy Intelligence Hub integration ---
# Set T03_ENABLED=true in .env to activate T03 consensus as a soft veto on entries (engine.apply_t03_veto).
# T03 is located automatically (fleet layout: agents/T01_... and agents/T03_... are siblings).
# T03_SYMBOL is only the fallback; the veto asks T03 about the symbol T01 is trading.
T03_ENABLED = _get_bool("T03_ENABLED", True)
T03_SYMBOL = os.getenv("T03_SYMBOL", "BTC/USDT")
T03_TIMEFRAME = os.getenv("T03_TIMEFRAME", "1h")

# --- A005 market feed (live snapshot read by T01; REST collector is the fallback) ---
_MARKET_DIR = BASE_DIR.parents[1] / "data" / "market"   # <repo root>/data/market
MARKET_SNAPSHOT_PATH = Path(os.getenv("MARKET_SNAPSHOT_PATH") or _MARKET_DIR / "live.json")
MARKET_WATCHLIST_PATH = Path(os.getenv("MARKET_WATCHLIST_PATH") or _MARKET_DIR / "watchlist.json")
MARKET_STALE_S = _get_float("MARKET_STALE_S", 5.0)   # snapshot older than this -> REST fallback
# --- Entry pause flags written by the platform (A015 delisting/halt facts). Blocks new BUYs only. ---
# --- what opens a paper trade ---
# "trend": follow the orchestrator (daily trend rule, vetoes). "vote": the old indicator vote, which showed no
# edge in research/t01_study. Real mode always uses the vote path and stays locked behind its own gate.
ENTRY_MODE = os.getenv("ENTRY_MODE", "trend").strip().lower()
ORCHESTRATOR_PATH = Path(os.getenv("ORCHESTRATOR_PATH") or BASE_DIR.parents[1] / "data" / "orchestrator" / "assessment.json")
ORCHESTRATOR_MAX_AGE_S = _get_float("ORCHESTRATOR_MAX_AGE_S", 1800.0)

# The rule book (docs/rules) may stop a new entry; it can never open one. safety/rule_book.py
RULE_BOOK_ENABLED = _get_bool("RULE_BOOK_ENABLED", True)

# Rule R11: A006's calendar of economic releases. Read only; it can stop a new entry around big news.
MACRO_CALENDAR_PATH = Path(os.getenv("MACRO_CALENDAR_PATH") or BASE_DIR.parents[1] / "data" / "macro" / "calendar.json")
MACRO_MAX_AGE_DAYS = _get_float("MACRO_MAX_AGE_DAYS", 8.0)   # official dates are known months ahead; after this a moved one could be missed

PAUSE_FLAGS_ENABLED = _get_bool("PAUSE_FLAGS_ENABLED", True)
PAUSE_FLAGS_PATH = Path(os.getenv("PAUSE_FLAGS_PATH") or BASE_DIR.parents[1] / "data" / "risk" / "pause_flags.json")
EXIT_CHECK_S = max(0.2, _get_float("EXIT_CHECK_S", 1.0))   # paper exit-check cadence; floor stops a busy-spin

# --- Futures desk (PAPER only, 2026-12-16): long AND short on the most liquid USDT perpetuals ---
# Public Binance futures data only: no key, no order path. Its trades carry mode "paper_futures", so the
# real-mode accuracy gate (which counts mode "paper" only) never sees them.
FUT_ENABLED = _get_bool("FUT_ENABLED", True)
FUT_START_BALANCE = _get_float("FUT_START_BALANCE", 100.0)   # operator, 2026-12-24: at 10 a 10 % order is under the exchange minimum of 5
FUT_FEE_PCT = _get_float("FUT_FEE_PCT", 0.0005)          # USDT-M taker fee per side
FUT_SLIP_PCT = _get_float("FUT_SLIP_PCT", 0.0002)        # every fill is a little worse than the mark
FUT_LEVERAGE = min(5, max(1, _get_int("FUT_LEVERAGE", 1)))   # 1 = no leverage; paper cap 5
FUT_MAX_POSITIONS = _get_int("FUT_MAX_POSITIONS", 5)
FUT_RISK_PCT = _get_float("FUT_RISK_PCT", 0.01)          # a full stop-out costs at most this much of the wallet
FUT_NET_THRESHOLD = _get_float("FUT_NET_THRESHOLD", 2.0)  # fixed, pre-set: not touched by the spot self-tuner
FUT_TIMEFRAME = tradeable_timeframe(os.getenv("FUT_TIMEFRAME", "15m"))
FUT_SCAN_S = _get_float("FUT_SCAN_S", 300.0)
FUT_EXIT_S = max(2.0, _get_float("FUT_EXIT_S", 10.0))
FUT_UNIVERSE = _get_int("FUT_UNIVERSE", 60)               # top-N perpetuals by 24 h USDT volume
FUT_MIN_QUOTE_VOL = _get_float("FUT_MIN_QUOTE_VOL", 20_000_000.0)   # thin coins are skipped: wide spread, easy to push

# --- Paths ---
DATA_DIR = BASE_DIR / "data"
LOGS_DIR = BASE_DIR / "logs"
FRONTEND_DIR = BASE_DIR / "frontend"
DB_PATH = DATA_DIR / "trades.db"

DATA_DIR.mkdir(exist_ok=True)
LOGS_DIR.mkdir(exist_ok=True)

# Default symbol shown on first load (user can pick any Binance pair)
DEFAULT_SYMBOL = "BTC/USDT"
DEFAULT_TIMEFRAME = MIN_TIMEFRAME
