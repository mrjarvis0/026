"""Futures-style PAPER desk: scans the most liquid USDT perpetuals and goes long OR short.  BUILD-NEW 2026-12-16.

Operator ask: "market gire ya pump kare, dono taraf trade" and "ek coin band ho to doosra chuno".
Paper only. Public Binance futures data (no key, no order path), its own wallet, and its own trade mode
``paper_futures`` so the real-mode accuracy gate (mode ``paper`` only) can never count a short.

Honest limits, on purpose: the signal is T01's indicator vote mirrored (net >= +thr long, <= -thr short).
That vote showed no edge in research/t01_study; this desk is how the fleet gathers MORE evidence faster
(many coins, both sides), not a claim that it earns. Fills pay fee + slippage. Funding is not charged.
It learns one safe thing by itself: a (side, regime) or (side, factor) bucket that loses with evidence
(n >= 30 and t <= -2) is blocked for 7 days, then re-tested from scratch. Everything it does is logged.
"""
import asyncio
import json
import logging
import math
import re
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

from backend import config
from backend.analysis import indicators, risk, signals
from backend.data import database as db
from backend.safety import circuit_breaker, pause_flags, rule_book
from backend.trading import performance

log = logging.getLogger("trading.futures")
MODE = "paper_futures"
FAPI = "https://fapi.binance.com/fapi/v1"
_TF_MS = {"5m": 300_000, "15m": 900_000, "30m": 1_800_000, "1h": 3_600_000}
_STABLE = {"USDC", "FDUSD", "TUSD", "USDP", "DAI", "USDE", "USD1", "BUSD"}
_PERP = re.compile(r"^[A-Z0-9]+USDT$")          # drops quarterly contracts such as BTCUSDT_250328
MIN_BUCKET_N, BLOCK_T, BLOCK_DAYS = 30, -2.0, 7
DIARY = config.BASE_DIR.parents[1] / "data" / "study" / "futures_diary.jsonl"


def _get(path: str, **query):
    url = f"{FAPI}/{path}" + (("?" + urllib.parse.urlencode(query)) if query else "")
    with urllib.request.urlopen(url, timeout=15) as resp:
        return json.load(resp)


def to_pair(perp: str) -> str:
    return perp[:-4] + "/USDT"


def to_perp(pair: str) -> str:
    return pair.replace("/", "")


# ---------- pure maths (tested directly) ----------
def fill_price(price: float, opening: bool, side: str, slip: float) -> float:
    """Buying (opening a long, closing a short) pays up; selling gets less."""
    buying = (side == "buy") == opening
    return price * (1 + slip) if buying else price * (1 - slip)


def gross(side: str, entry: float, exit_: float, qty: float) -> float:
    return (exit_ - entry) * qty if side == "buy" else (entry - exit_) * qty


def liq_price(side: str, entry: float, lev: int) -> float:
    move = 1.0 / lev - 0.005                       # 0.5 % maintenance margin
    return entry * (1 - move) if side == "buy" else entry * (1 + move)


def exit_for(pos: dict, price: float) -> str | None:
    """Why this position must close at ``price``, or None. Stop/target are side-aware."""
    long = pos["side"] == "buy"
    stop, tp = pos.get("stop_loss"), pos.get("take_profit")
    if stop and (price <= stop if long else price >= stop):
        return "stop_loss"
    if tp and (price >= tp if long else price <= tp):
        return "take_profit"
    return None


def trail_stop(pos: dict, price: float) -> float | None:
    """A better stop once in profit (up for a long, down for a short); never loosens one."""
    if not config.TRAIL_ENABLED:
        return None
    stop, entry = pos.get("stop_loss"), pos["entry_price"]
    if pos["side"] == "buy":
        cand = round(price * (1 - config.TRAIL_PCT), 8)
        return cand if price > entry and (stop is None or cand > stop) else None
    cand = round(price * (1 + config.TRAIL_PCT), 8)
    return cand if price < entry and (stop is None or cand < stop) else None


def _ctx(pos: dict) -> dict:
    try:
        return json.loads(pos.get("entry_context") or "{}")
    except (TypeError, ValueError):
        return {}


def evaluate(ohlcv: list, now_ms: int | None = None):
    """(signal, atr) on CLOSED bars only: the forming last candle repaints, so it is dropped."""
    tf = _TF_MS.get(config.FUT_TIMEFRAME, 0)
    now_ms = now_ms if now_ms is not None else int(datetime.now(timezone.utc).timestamp() * 1000)
    if tf and len(ohlcv) >= 2 and now_ms < ohlcv[-1][0] + tf:
        ohlcv = ohlcv[:-1]
    df = indicators.compute_all(ohlcv)
    sig = signals.generate_signal(df, {"net_threshold": config.FUT_NET_THRESHOLD})
    atr = signals._safe(df.iloc[-1].get("atr"), 0.0) if len(df) else 0.0
    return sig, atr


def pick_universe(tickers: list, trading: set | None) -> list[str]:
    """Top-N perpetuals by 24 h USDT volume; stables and thin coins out. ``trading`` None = unknown, keep all."""
    rows = []
    for t in tickers:
        sym = t.get("symbol", "")
        vol = float(t.get("quoteVolume") or 0)
        if (_PERP.match(sym) and sym[:-4] not in _STABLE and vol >= config.FUT_MIN_QUOTE_VOL
                and (trading is None or sym in trading)):
            rows.append((vol, sym))
    return [s for _, s in sorted(rows, reverse=True)[:config.FUT_UNIVERSE]]


def bucket_stats(trades: list[dict], since: dict) -> dict:
    """{bucket: (n, mean pnl %, t)} over closed trades; a bucket only counts trades closed after its ``since``."""
    acc: dict[str, list[float]] = {}
    for t in trades:
        for key in (f"{t['side']}|regime={t.get('entry_regime')}", f"{t['side']}|factor={t.get('entry_factor')}"):
            if (t.get("closed_at") or "") >= since.get(key, ""):
                acc.setdefault(key, []).append(float(t.get("pnl_pct") or 0.0))
    out = {}
    for key, xs in acc.items():
        n = len(xs)
        mean = sum(xs) / n
        sd = math.sqrt(sum((x - mean) ** 2 for x in xs) / (n - 1)) if n > 1 else 0.0
        out[key] = (n, mean, mean / (sd / math.sqrt(n)) if sd > 0 else 0.0)
    return out


class FuturesBook:
    """Wallet and positions. Sync and DB-backed: the same shape as PaperEngine, short-aware."""

    refusal: str | None = None     # why the last entry was refused by the trade rules

    def balance(self) -> float:
        return float(db.get_state("fut_balance") or config.FUT_START_BALANCE)

    def _save(self, value: float) -> None:
        db.set_state("fut_balance", repr(value))

    def open_positions(self) -> list[dict]:
        return db.get_open_trades(mode=MODE)

    def equity(self, marks: dict[str, float]) -> float:
        eq = self.balance()
        for p in self.open_positions():
            lev = _ctx(p).get("lev", 1)
            price = marks.get(to_perp(p["symbol"]), p["entry_price"])
            eq += p["quantity"] * p["entry_price"] / lev + gross(p["side"], p["entry_price"], price, p["quantity"])
        return eq

    def open(self, symbol: str, side: str, price: float, atr: float, meta: dict | None = None) -> dict | None:
        self.refusal = None
        held = self.open_positions()
        if len(held) >= config.FUT_MAX_POSITIONS or any(p["symbol"] == symbol for p in held):
            return None
        if not (price > 0 and atr > 0):
            return None
        meta = meta or {}
        entry = fill_price(price, True, side, config.FUT_SLIP_PCT)
        stop = risk.stop_loss_price(entry, side, atr)
        target = risk.take_profit_price(entry, side, atr)
        dist, lev = abs(entry - stop), config.FUT_LEVERAGE
        cost_pct = 2 * (config.FUT_FEE_PCT + config.FUT_SLIP_PCT)
        if abs(target - entry) / entry < config.MIN_TARGET_FEE_MULT * cost_pct:
            return None                                   # the target could not pay its own fees
        if dist >= 0.8 * (1.0 / lev - 0.005) * entry:
            return None                                   # the stop must sit well inside the liquidation price
        bal = self.balance()
        slots_left = max(1, config.FUT_MAX_POSITIONS - len(held))
        capital = bal + sum(p["quantity"] * p["entry_price"] / _ctx(p).get("lev", 1) for p in held)
        qty = min(bal * config.FUT_RISK_PCT / (dist + entry * cost_pct),
                  (bal / slots_left) / (entry * (1.0 / lev + config.FUT_FEE_PCT)),
                  risk.size_limit(capital, db.count_wins(MODE), config.MIN_ORDER_USDT) / entry)
        self.refusal = risk.refusal(entry, qty * entry, capital, config.MIN_ORDER_USDT)
        if self.refusal or qty <= 0:
            return None
        margin, fee = qty * entry / lev, qty * entry * config.FUT_FEE_PCT
        self._save(bal - margin - fee)
        trade = {"mode": MODE, "symbol": symbol, "side": side, "entry_price": entry, "quantity": qty,
                 "stop_loss": stop, "take_profit": target, "entry_reason": meta.get("reason", ""),
                 "entry_factor": meta.get("factor"), "entry_regime": meta.get("regime"), "entry_adx": meta.get("adx"),
                 "entry_context": json.dumps({"lev": lev, "fee_in": fee, "net": meta.get("net"),
                                              "src": "futures_desk", "change_24h_pct": meta.get("change_24h_pct"), "rules": meta.get("rules")}),
                 "opened_at": datetime.now(timezone.utc).isoformat()}
        try:
            trade["id"] = db.insert_trade(trade)
        except Exception:
            self._save(bal)                               # nothing was booked: give the margin back
            raise
        db.record_equity(MODE, self.balance(), self.balance() + sum(
            p["quantity"] * p["entry_price"] / _ctx(p).get("lev", 1) for p in self.open_positions()))
        return trade

    def close(self, pos: dict, price: float, reason: str, filled: bool = False) -> dict | None:
        """None when it was already closed (nothing is paid twice). ``filled`` = ``price`` is already the fill."""
        side, qty, entry, ctx = pos["side"], pos["quantity"], pos["entry_price"], _ctx(pos)
        exit_ = price if filled else fill_price(price, False, side, config.FUT_SLIP_PCT)
        margin = qty * entry / ctx.get("lev", 1)
        g = max(-margin, gross(side, entry, exit_, qty))   # a leveraged loss stops at the margin
        fee_out = qty * exit_ * config.FUT_FEE_PCT
        pnl = g - ctx.get("fee_in", 0.0) - fee_out
        if not db.close_trade(pos["id"], exit_, pnl, pnl / (qty * entry) * 100, reason):
            return None
        self._save(self.balance() + margin + g - fee_out)
        db.record_equity(MODE, self.balance(), self.balance() + sum(
            p["quantity"] * p["entry_price"] / _ctx(p).get("lev", 1) for p in self.open_positions()))
        return {"id": pos["id"], "symbol": pos["symbol"], "side": side, "pnl": round(pnl, 4), "exit_reason": reason}

    def check_exits(self, marks: dict[str, float]) -> list[dict]:
        closed = []
        for pos in self.open_positions():
            price = marks.get(to_perp(pos["symbol"]))
            if not price or price <= 0:
                continue
            new_stop = trail_stop(pos, price)
            if new_stop is not None:
                pos["stop_loss"] = new_stop
                db.update_trade_stop_loss(pos["id"], new_stop)
            liq = liq_price(pos["side"], pos["entry_price"], _ctx(pos).get("lev", 1))
            if (price <= liq) if pos["side"] == "buy" else (price >= liq):
                closed.append(self.close(pos, liq, "liquidated", filled=True))
            elif (why := exit_for(pos, price)):
                closed.append(self.close(pos, price, why))
        return [c for c in closed if c]


class FuturesDesk:
    """The loops around the book: a slow scan that decides, a fast loop that only manages exits."""

    def __init__(self, running=lambda: True):
        self.book = FuturesBook()
        self.running = running                  # the operator's Start/Stop switch: Stop = no new entries (exits still run)
        self.lock = asyncio.Lock()
        self.activity: list[str] = []
        self.marks: dict[str, float] = {}       # last prices of what is held, for the status view only
        self._trading: set | None = None
        self._trading_at = datetime.min.replace(tzinfo=timezone.utc)

    def _say(self, msg: str) -> None:
        log.info(msg)
        self.activity = (self.activity + [f"{datetime.now(timezone.utc):%H:%M:%S} {msg}"])[-40:]

    def _state(self, key: str) -> dict:
        try:
            return json.loads(db.get_state(key) or "{}")
        except ValueError:
            return {}

    def _trading_set(self) -> set | None:
        if datetime.now(timezone.utc) - self._trading_at > timedelta(hours=6):
            try:
                info = _get("exchangeInfo")
                self._trading = {s["symbol"] for s in info["symbols"]
                                 if s.get("contractType") == "PERPETUAL" and s.get("status") == "TRADING"}
            except Exception as exc:                       # keep the last list; None = filter off
                self._say(f"exchangeInfo failed ({type(exc).__name__}): {'last list kept' if self._trading else 'no status filter'}")
            self._trading_at = datetime.now(timezone.utc)
        return self._trading

    # ---- self-learning: block a bucket that loses with evidence, re-test it later ----
    def learn(self, now: datetime | None = None) -> list[str]:
        now = now or datetime.now(timezone.utc)
        blocked, since = self._state("fut_blocked"), self._state("fut_since")
        for key, b in list(blocked.items()):               # expired blocks reopen, and their evidence restarts
            if b["until"] <= now.isoformat():
                del blocked[key]
                since[key] = b["until"]
        notes = []
        for key, (n, mean, t) in bucket_stats(db.get_closed_trades(mode=MODE, limit=5000), since).items():
            if key not in blocked and n >= MIN_BUCKET_N and mean < 0 and t <= BLOCK_T:
                blocked[key] = {"until": (now + timedelta(days=BLOCK_DAYS)).isoformat(), "n": n,
                                "mean_pnl_pct": round(mean, 4), "t": round(t, 2)}
                notes.append(f"BLOCK {key} for {BLOCK_DAYS} d: n={n} mean {mean:+.3f}% t={t:.1f}")
        db.set_state("fut_blocked", json.dumps(blocked))
        db.set_state("fut_since", json.dumps(since))
        for note in notes:
            self._say(note)
            try:
                DIARY.parent.mkdir(parents=True, exist_ok=True)
                with DIARY.open("a", encoding="utf-8") as f:
                    f.write(json.dumps({"ts": now.isoformat(), "event": "block", "note": note}) + "\n")
            except OSError:
                pass
        return notes

    def _blocked(self, side: str, sig) -> str | None:
        blocked = self._state("fut_blocked")
        for key in (f"{side}|regime={sig.details.get('regime')}", f"{side}|factor={sig.details.get('dominant_factor')}"):
            if key in blocked:
                return key
        return None

    # ---- one scan: decide ----
    def _act(self, cands: list[dict]) -> None:
        allowed, why = circuit_breaker.trading_allowed(MODE, config.FUT_START_BALANCE)
        by_pair = {c["pair"]: c for c in cands}
        closed = []
        for pos in self.book.open_positions():              # an opposite signal closes it; the other side may then open
            c = by_pair.get(pos["symbol"])
            if c and c["sig"].action in ("buy", "sell") and c["sig"].action != pos["side"]:
                if (res := self.book.close(pos, c["price"], "signal_flip")):
                    closed.append(res)
        for res in closed:
            self._say(f"EXIT {res['side']} {res['symbol']} {res['exit_reason']} PnL {res['pnl']:+.2f}")
        if closed:
            self.learn()
        scan = {"ts": datetime.now(timezone.utc).isoformat(), "scanned": len(cands), "allowed": allowed,
                "top": [{"symbol": c["pair"], "action": c["sig"].action, "net": c["sig"].details.get("net_score")}
                        for c in sorted(cands, key=lambda c: -abs(c["sig"].details.get("net_score") or 0))[:8]]}
        db.set_state("fut_last_scan", json.dumps(scan))
        if not (allowed and self.running()):
            return
        skipped: dict[str, int] = {}
        for c in sorted(cands, key=lambda c: -abs(c["sig"].details.get("net_score") or 0)):
            sig = c["sig"]
            if sig.action not in ("buy", "sell"):
                continue
            if self._blocked(sig.action, sig):
                continue                                     # learned: this bucket loses with evidence
            if pause_flags.reason(c["pair"]):
                continue
            why = rule_book.against(c.get("rules"), sig.action) or rule_book.refusal(
                MODE, c["price"], risk.stop_loss_price(c["price"], sig.action, c["atr"]), risk.take_profit_price(c["price"], sig.action, c["atr"]),
                2 * (config.FUT_FEE_PCT + config.FUT_SLIP_PCT), config.FUT_RISK_PCT)
            if why:
                skipped[why.split(":")[0]] = skipped.get(why.split(":")[0], 0) + 1
                continue
            meta = {"rules": c.get("rules"), "reason": sig.reason, "factor": sig.details.get("dominant_factor"), "regime": sig.details.get("regime"),
                    "adx": sig.details.get("adx"), "net": sig.details.get("net_score"), "change_24h_pct": c["chg"]}
            if (t := self.book.open(c["pair"], sig.action, c["price"], c["atr"], meta)):
                self._say(f"ENTRY {'LONG' if sig.action == 'buy' else 'SHORT'} {c['pair']} @ {t['entry_price']:.6g} · {sig.reason}")
        if skipped:
            self._say("[RULES] entries skipped: " + ", ".join(f"{n} by {rule}" for rule, n in sorted(skipped.items())))

    async def scan_once(self) -> dict:
        tickers = await asyncio.to_thread(_get, "ticker/24hr")
        chg = {t["symbol"]: float(t.get("priceChangePercent") or 0) for t in tickers}
        trading = await asyncio.to_thread(self._trading_set)
        cands, errors = [], 0
        for perp in pick_universe(tickers, trading):
            try:
                raw = await asyncio.to_thread(_get, "klines", symbol=perp, interval=config.FUT_TIMEFRAME, limit=250)
                ohlcv = [[int(k[0]), *map(float, k[1:6])] for k in raw]
                sig, atr = evaluate(ohlcv)
                cands.append({"pair": to_pair(perp), "sig": sig, "atr": atr, "price": float(raw[-1][4]), "chg": chg.get(perp), "bars": ohlcv[:-1]})
            except Exception:
                errors += 1
        if not cands:
            raise RuntimeError(f"futures scan got no candles ({errors} errors)")
        wanted = sorted((c for c in cands if c["sig"].action in ("buy", "sell")), key=lambda c: -abs(c["sig"].details.get("net_score") or 0))
        for c in wanted[:2 * config.FUT_MAX_POSITIONS]:      # before the lock: the engine takes a moment, exits must not wait for it
            c["rules"] = await asyncio.to_thread(rule_book.voices, c["bars"], config.FUT_TIMEFRAME)
        async with self.lock:
            await asyncio.to_thread(self._act, cands)
        return {"scanned": len(cands), "errors": errors}

    async def exit_once(self) -> None:
        if not await asyncio.to_thread(self.book.open_positions):
            return
        marks = {r["symbol"]: float(r["price"]) for r in await asyncio.to_thread(_get, "ticker/price")}
        self.marks = marks
        async with self.lock:
            closed = await asyncio.to_thread(self.book.check_exits, marks)
            if closed:
                await asyncio.to_thread(self.learn)
        for c in closed:
            self._say(f"EXIT {c['side']} {c['symbol']} {c['exit_reason']} PnL {c['pnl']:+.2f}")

    async def scan_forever(self):
        while True:
            try:
                await self.scan_once()
            except Exception as exc:                        # one bad scan must not kill the desk
                self._say(f"scan failed: {type(exc).__name__}: {exc}")
            await asyncio.sleep(config.FUT_SCAN_S)

    async def exit_forever(self):
        while True:
            try:
                await self.exit_once()
            except Exception as exc:
                self._say(f"exit check failed: {type(exc).__name__}: {exc}")
            await asyncio.sleep(config.FUT_EXIT_S)

    def status(self) -> dict:
        pos = self.book.open_positions()
        for p in pos:                                        # live view only: marks come from the 10 s exit loop
            m = self.marks.get(to_perp(p["symbol"]))
            p["mark"] = m
            p["unrealized"] = round(gross(p["side"], p["entry_price"], m, p["quantity"]), 4) if m else None
        return {"enabled": config.FUT_ENABLED, "mode": MODE, "balance": round(self.book.balance(), 2),
                "equity": round(self.book.equity(self.marks), 2),
                "open": pos, "metrics": performance.compute_metrics(MODE), "blocked": self._state("fut_blocked"),
                "last_scan": self._state("fut_last_scan"), "activity": self.activity[-15:],
                "settings": {"leverage": config.FUT_LEVERAGE, "max_positions": config.FUT_MAX_POSITIONS,
                             "risk_pct": config.FUT_RISK_PCT, "net_threshold": config.FUT_NET_THRESHOLD,
                             "timeframe": config.FUT_TIMEFRAME, "universe": config.FUT_UNIVERSE,
                             "fee_pct": config.FUT_FEE_PCT, "slip_pct": config.FUT_SLIP_PCT}}
