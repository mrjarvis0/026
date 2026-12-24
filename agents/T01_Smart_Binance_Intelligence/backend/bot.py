"""Background trading bot loop — analyzes the selected symbol, scans the other small-order coins, paper-trades."""
import asyncio
import time
from collections import deque
from datetime import datetime, timezone

from backend import config
from backend.analysis import indicators, risk, signals
from backend.data import collector, database as db, market_source
from backend.strategy import engine, reflection
from backend.safety import circuit_breaker, orchestrator_view, pause_flags, rule_book
from backend.trading.paper_engine import TREND, PaperEngine
from backend.trading.real_engine import RealEngine

# Ensure tables exist before any engine/bot reads persisted state at import time.
db.init_db()

# Timeframe -> milliseconds, for detecting a still-forming last candle.
_TF_MS = {
    "1m": 60_000, "3m": 180_000, "5m": 300_000, "15m": 900_000, "30m": 1_800_000,
    "1h": 3_600_000, "2h": 7_200_000, "4h": 14_400_000, "6h": 21_600_000,
    "8h": 28_800_000, "12h": 43_200_000, "1d": 86_400_000,
}


# F4: how many failed cycles in a row before the bot auto-pauses itself, and how
# old a completed cycle may be before the feed counts as stale (seconds).
MAX_CONSECUTIVE_ERRORS = 5
STALE_FEED_SECONDS = 60.0
# T03's consensus may download bars the first time; a slow T03 means "no veto", never a stalled cycle.
T03_TIMEOUT_S = 20.0

def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class TradingBot:
    # "a005" | "rest-fallback" for the last cycle's price; None until a cycle gets a price, and again
    # while get_market fails (never claims a source it did not just use). Class default so __new__-built bots work.
    price_source: str | None = None
    last_scan: dict | None = None      # what the last scan of the other coins saw
    _scanned: tuple | None = None      # (timeframe, candle) that scan covered
    _said: dict = {}                   # (symbol, timeframe, candle) -> what the rule book said; one answer per candle

    def __init__(self):
        self.symbol = db.get_state("active_symbol", config.DEFAULT_SYMBOL)
        self.timeframe = config.tradeable_timeframe(db.get_state("active_timeframe", config.DEFAULT_TIMEFRAME))
        self.running = db.get_state("bot_running", "false") == "true"
        self.interval = 12  # seconds between analysis cycles
        self.paper = PaperEngine()
        self.real = RealEngine()
        self.active_mode = "paper"   # which engine last handled a cycle
        self.last_signal: dict | None = None
        self.last_price: float | None = None
        self.last_indicators: dict | None = None
        self.last_ticker: dict | None = None
        self.activity: deque = deque(maxlen=120)   # live terminal feed
        self._subscribers: set[asyncio.Queue] = set()
        # F4: liveness telemetry — when the last cycle completed, and how many
        # cycles in a row have raised. N consecutive failures auto-pause the bot
        # (purana/stale feed par trade nahi) instead of trading blind.
        self.last_cycle_ts: str | None = None
        self.consecutive_errors: int = 0
        # True only while the bot is paused by the stale-feed guard (not by the operator):
        # the loop keeps probing and resumes by itself once a cycle succeeds again.
        self.auto_paused: bool = False
        # Serialises the engine sections of _cycle (check_exits; entry/signal-sell) with the
        # per-second exit loop, so a position can close only once. Never held across _decide
        # (it may wait T03_TIMEOUT_S) or across the learning block (own lock, never nested).
        self._trade_lock = asyncio.Lock()
        self._learn_lock = asyncio.Lock()

    # ---------- pub/sub for websocket ----------
    def subscribe(self) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=80)
        self._subscribers.add(q)
        return q

    def unsubscribe(self, q: asyncio.Queue):
        self._subscribers.discard(q)

    async def _broadcast(self, event: dict):
        for q in list(self._subscribers):
            try:
                q.put_nowait(event)
            except asyncio.QueueFull:
                pass

    def log(self, level: str, message: str):
        entry = {"ts": _now_iso(), "level": level, "message": message}
        self.activity.append(entry)
        return entry

    # ---------- control ----------
    def set_symbol(self, symbol: str, timeframe: str | None = None):
        self.symbol = symbol
        db.set_state("active_symbol", symbol)
        if timeframe:
            self.timeframe = config.tradeable_timeframe(timeframe)
            db.set_state("active_timeframe", self.timeframe)
        self.log("info", f"Instrument switched to {symbol} @ {self.timeframe}")
        self.publish_watchlist()

    def publish_watchlist(self):
        """Tell A005 which symbols to cover: the active one plus every open position
        (paper AND real), so a held symbol keeps a live feed after a switch."""
        try:
            held = [t["symbol"] for t in db.get_open_trades() if t["mode"] != "paper_futures"]   # perps are not A005's spot feed
        except Exception as exc:   # a DB hiccup must not stop the symbol switch
            # keep A005's last good list: an active-symbol-only list would drop held positions' feeds
            self.log("warn", f"watchlist: could not read open positions, keeping the last list: {exc}")
            return
        market_source.write_watchlist([self.symbol, *held])

    def start(self):
        self.running = True
        self.auto_paused = False
        db.set_state("bot_running", "true")
        self.log("ok", "Engine STARTED — scanning market")

    def stop(self):
        self.running = False
        self.auto_paused = False
        db.set_state("bot_running", "false")
        self.log("warn", "Engine STOPPED")

    # ---------- F4: liveness ----------
    def feed_fresh(self) -> tuple[bool, float | None]:
        """(fresh, age_seconds). A bot that never completed a cycle has no
        telemetry yet — fresh only when explicitly running is False (idle, not
        stale). A RUNNING bot with an old/no cycle is stale: do not trust its
        last price or signal."""
        if self.last_cycle_ts is None:
            return (not self.running), None
        try:
            age = (datetime.now(timezone.utc)
                   - datetime.fromisoformat(self.last_cycle_ts)).total_seconds()
        except ValueError:
            return False, None
        return age <= STALE_FEED_SECONDS, round(age, 1)

    def _note_cycle_ok(self):
        self.last_cycle_ts = _now_iso()
        self.consecutive_errors = 0
        if self.auto_paused:
            self.start()
            self.log("ok", "feed recovered — resumed automatically")

    def _note_cycle_error(self):
        self.consecutive_errors += 1
        if self.consecutive_errors >= MAX_CONSECUTIVE_ERRORS and self.running:
            self.stop()
            self.auto_paused = True   # after stop(), which clears it
            self.log("error",
                     f"feed stale ({self.consecutive_errors} failed cycles) — "
                     "auto-paused, retrying until the feed is back")

    # ---------- decision data ----------
    def _closed_bars(self, ohlcv: list) -> list:
        """Drop the still-forming last candle so signals act on CLOSED bars only.

        ccxt returns the in-progress candle as the last element; its OHLC repaint
        until the bar closes. Deciding on it makes entries fire on values that
        revert intrabar. A candle opening at ts covers [ts, ts+tf); it is closed
        once now >= ts+tf.
        """
        if len(ohlcv) < 2:
            return ohlcv
        tf_ms = _TF_MS.get(self.timeframe, 0)
        if not tf_ms:
            return ohlcv
        now_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
        last_open = ohlcv[-1][0]
        if now_ms < last_open + tf_ms:      # last candle still forming -> drop it
            return ohlcv[:-1]
        return ohlcv

    # ---------- engine routing ----------
    def _active_engine(self):
        """Real engine only when fully gated-on; otherwise the paper engine."""
        ok, _ = self.real.ready()
        return (self.real, "real") if ok else (self.paper, "paper")

    def _real_daily_base(self, equity_now: float) -> float:
        """Real account size the daily-loss % applies to, snapshot at day start."""
        today = datetime.now(timezone.utc).date().isoformat()
        if db.get_state("real_base_date") != today:
            db.set_state("real_base_date", today)
            db.set_state("real_base_equity", str(equity_now))
        return float(db.get_state("real_base_equity", str(equity_now)))

    async def _decide(self, df, params: dict):
        """T01's signal, then the T03 soft veto and the rule book's witnesses on an entry."""
        return await self._rule_check(await self._t03_check(signals.generate_signal(df, params), self.symbol), self.symbol)

    async def _rule_check(self, sig, symbol: str):
        """What the rule book says about the coin goes into the trade's diary; only a rule that passed its exam can stop the entry.
        Off the event loop and never under _trade_lock. A slow or silent engine stops nothing (the safety rules in _enter do)."""
        if sig.action != "buy" or not config.RULE_BOOK_ENABLED:
            return sig
        key = (symbol, self.timeframe, int(time.time() * 1000) // _TF_MS.get(self.timeframe, _TF_MS[config.MIN_TIMEFRAME]))
        if key not in self._said:
            def ask():
                return rule_book.voices(self._closed_bars(collector.fetch_ohlcv(symbol, self.timeframe, 500)), self.timeframe)
            try:
                said = await asyncio.wait_for(asyncio.to_thread(ask), T03_TIMEOUT_S)
            except Exception as exc:  # includes the timeout
                self.log("warn", f"rule book not read for {symbol} ({type(exc).__name__})")
                said = None
            self._said = {**{k: v for k, v in self._said.items() if k[2] == key[2]}, key: said}
        said = self._said[key]
        why = rule_book.against(said, "buy")
        if why:
            self.log("info", f"[RULES] BUY {symbol} skipped: {why}")
            return signals.Signal(action="hold", confidence=0.0, reason=why, price=sig.price, details={**(sig.details or {}), "rules": said})
        return signals.Signal(action=sig.action, confidence=sig.confidence, reason=sig.reason, price=sig.price, details={**(sig.details or {}), "rules": said})

    async def _t03_check(self, sig, symbol: str):
        """The T03 soft veto on an entry (off the event loop; a slow or failing T03 means no veto)."""
        if sig.action != "buy":
            return sig
        try:
            out = await asyncio.wait_for(
                asyncio.to_thread(engine.apply_t03_veto, sig, symbol), T03_TIMEOUT_S)
        except Exception as exc:  # includes the timeout
            self.log("warn", f"T03 veto not applied ({type(exc).__name__}): entry judged without it")
            return sig
        if out.details.get("t03_veto"):
            self.log("info", f"{out.reason}")
        return out

    async def warm_t03(self):
        """T03's first answer downloads bars and can outlast the veto limit: fetch them once at start."""
        if not config.T03_ENABLED:
            return
        started = time.monotonic()
        try:
            await asyncio.to_thread(engine._t03_consensus, self.symbol)
        except Exception as exc:
            self.log("warn", f"T03 warm-up failed: {exc}")
            return
        self.log("info", f"T03 ready in {time.monotonic() - started:.0f} s")

    async def _after_close(self, mode: str, did_close: bool):
        """Learn only when a trade actually resolved — not every wall-clock tick, which
        would drive the threshold to its clamp in minutes. self_tune moves the global
        net_threshold; reflection then diagnoses WHY recent trades lost and corrects the
        specific cause (different knobs, no collision). Both run off the event loop, under
        _learn_lock so the cycle and the exit loop never read-modify-write params at once."""
        if not did_close:
            return
        await asyncio.to_thread(self.publish_watchlist)     # A005 may drop the coin that was sold
        async with self._learn_lock:
            await asyncio.to_thread(engine.self_tune)
            corrections = await asyncio.to_thread(reflection.diagnose_and_correct, mode)
        if corrections:
            self.log("info", f"[{mode.upper()}] reflection tuned: {', '.join(corrections)}")

    # ---------- one entry / one exit, shared by the cycle and the coin scan ----------
    async def _enter(self, trader, mode: str, symbol: str, view, signal, atr: float, params: dict) -> dict | None:
        """One BUY through the pause flag and the engine's size and cost rules. Call with _trade_lock held."""
        tag, price = mode.upper(), view.buy if mode == "paper" else view.price
        paused = pause_flags.reason(symbol)
        if paused:
            self.log("info", f"[{tag}] [PAUSED] BUY {symbol} skipped: {paused}")
            return None
        if any(p["symbol"] == symbol for p in await asyncio.to_thread(trader.open_positions)):
            why = f"[{tag}] BUY {symbol}: already held, one trade a coin"
            if why not in (a["message"] for a in self.activity):      # not every 12 s
                self.log("info", why)
            return None
        if mode == "paper" and await asyncio.to_thread(self._closed_this_candle, symbol):
            why = f"[{tag}] BUY {symbol} waits: its last trade closed on this candle, next candle at the earliest"
            if why not in (a["message"] for a in self.activity):      # not every 12 s
                self.log("info", why)
            return None
        wide = min(float(params.get("atr_stop_mult", 0.0) or 0.0), config.ATR_TP_MULT / config.MIN_REWARD_RISK)  # as the paper engine places it
        fee = config.PAPER_FEE_PCT if mode == "paper" else config.REAL_FEE_PCT
        broken = await asyncio.to_thread(rule_book.refusal, mode, price, risk.stop_loss_price(price, "buy", atr, wide), risk.take_profit_price(price, "buy", atr),
                                         2 * fee + (view.spread or 0.0), config.RISK_PER_TRADE_PAPER if mode == "paper" else config.RISK_PER_TRADE_REAL)
        if broken:
            why = f"[{tag}] [RULES] BUY {symbol} skipped: {broken}"
            if why not in (a["message"] for a in self.activity):      # not every 12 s
                self.log("info", why)
            return None
        # Tag the entry with its loss-attribution context so reflection can
        # later say WHY it lost; stop_mult carries any reflection-widened stop.
        meta = {
            "factor": signal.details.get("dominant_factor"),
            "regime": signal.details.get("regime"),
            "adx": signal.details.get("adx"),
            "stop_mult": params.get("atr_stop_mult", 0.0),
            "spread": view.spread,
            "context": {**view.context, "source": view.source, **({"rules": signal.details["rules"]} if signal.details.get("rules") else {})},
        }
        opened = await asyncio.to_thread(trader.open_trade, symbol, price, signal.reason, atr, meta)
        if opened:
            self.log("trade", f"[{tag}] ENTRY BUY {symbol} @ {price:.8g} qty {opened['quantity']:.6f}")
            await asyncio.to_thread(self.publish_watchlist)     # A005 must cover it for the per-second exits
        else:
            why = (mode == "paper" and self.paper.refusal) or "limit/dup/halt/min-notional"
            if mode == "paper" and not risk.target_worth_it(price, atr, view.spread):
                why = "target too small to pay the fee and the spread"
                await asyncio.to_thread(db.set_state, "last_fee_block_at", _now_iso())
            self.log("info", f"[{tag}] BUY signal {symbol} — skipped ({why})")
        return opened

    def _closed_this_candle(self, symbol: str) -> bool:
        """True while the candle on which the last paper trade of ``symbol`` closed is still running: the
        signal is the same one, so buying again would only pay the costs twice (operator, 2026-12-23)."""
        at = db.last_close("paper", symbol)
        tf_ms = _TF_MS.get(self.timeframe, _TF_MS[config.MIN_TIMEFRAME])
        return bool(at) and datetime.fromisoformat(at).timestamp() * 1000 // tf_ms >= time.time() * 1000 // tf_ms

    async def _sell_on_signal(self, trader, mode: str, symbol: str, price: float) -> bool:
        """Close what is held of ``symbol``. Call with _trade_lock held."""
        did_close = False
        for pos in await asyncio.to_thread(trader.open_positions):
            if pos["symbol"] == symbol:
                res = await asyncio.to_thread(trader.close_trade, pos, price, "signal_sell")
                if not res:      # someone else closed it first
                    continue
                did_close = True
                self.log("trade", f"[{mode.upper()}] EXIT SELL {symbol} @ {price:.8g} PnL {res['pnl']:+.4f}")
        return did_close

    # ---------- the other small-order coins, once per closed candle ----------
    async def scan_once(self) -> dict | None:
        """The vote on every small-order coin except the one on screen (the cycle has that one). Paper only.
        Best score first until the position slots are full. None when the bot may not trade this way now."""
        if not self.running or config.ENTRY_MODE == "trend":
            return None
        trader, mode = await asyncio.to_thread(self._active_engine)
        if mode != "paper":
            return None
        params = await asyncio.to_thread(engine.load_params)

        def look(sym):
            df = indicators.compute_all(self._closed_bars(collector.fetch_ohlcv(sym, self.timeframe, 250)))
            return sym, signals.generate_signal(df, params), signals._safe(df.iloc[-1].get("atr"), 0.0)

        found, errors = [], 0
        for sym in await asyncio.to_thread(collector.small_order_symbols, config.SCAN_MIN_ORDER_USDT):
            if sym == self.symbol:
                continue
            try:
                found.append(await asyncio.to_thread(look, sym))
            except Exception:
                errors += 1
                if errors >= 5 and not found:      # the feed is down, not one coin
                    break
        if errors and not found:
            raise RuntimeError(f"no candles ({errors} coins failed)")

        did_close, opened = False, []
        held = {p["symbol"] for p in await asyncio.to_thread(trader.open_positions)}
        for sym, _, _ in [f for f in found if f[1].action == "sell" and f[0] in held]:
            try:
                view = await asyncio.to_thread(market_source.get_market, sym)
                async with self._trade_lock:
                    did_close = await self._sell_on_signal(trader, mode, sym, view.sell) or did_close
            except Exception as exc:
                self.log("warn", f"scan: could not sell {sym}: {exc}")

        buys = sorted((f for f in found if f[1].action == "buy"), key=lambda f: -(f[1].details.get("net_score") or 0))
        for sym, sig, atr in buys:
            held = {p["symbol"] for p in await asyncio.to_thread(trader.open_positions)}
            allowed, _ = await asyncio.to_thread(circuit_breaker.trading_allowed, "paper")
            if not (allowed and self.running and risk.can_open_position(len(held))):
                break
            if sym in held:
                continue
            try:
                sig = await self._rule_check(await self._t03_check(sig, sym), sym)
                if sig.action != "buy":
                    continue
                view = await asyncio.to_thread(market_source.get_market, sym)
                async with self._trade_lock:
                    if await self._enter(trader, mode, sym, view, sig, atr, params):
                        opened.append(sym)
            except Exception as exc:
                self.log("warn", f"scan: could not buy {sym}: {exc}")
        await self._after_close("paper", did_close)
        self.last_scan = {"ts": _now_iso(), "timeframe": self.timeframe, "scanned": len(found), "errors": errors,
                          "buys": len(buys), "opened": opened}
        self.log("scan", f"SCAN {self.timeframe}: {len(found)} coins, {len(buys)} buy signals, "
                         f"opened {', '.join(opened) or 'none'}" + (f", {errors} unreadable" if errors else ""))
        return self.last_scan

    async def _scan_tick(self, now_ms: int | None = None):
        """One scan per closed candle; one that failed or was not allowed is tried again on the next tick."""
        tf_ms = _TF_MS.get(self.timeframe)
        if not tf_ms:
            return
        now_ms = now_ms if now_ms is not None else int(time.time() * 1000)
        candle = (self.timeframe, now_ms // tf_ms)
        if candle == self._scanned:
            return
        try:
            if await self.scan_once() is not None:
                self._scanned = candle
        except Exception as exc:       # never end the loop
            self.log("warn", f"coin scan failed, trying again: {exc}")

    async def scan_forever(self, every_s: float = 30.0):
        while True:
            await asyncio.sleep(every_s)
            await self._scan_tick()

    # ---------- per-second paper exits ----------
    async def _exit_tick(self, rest: bool = False) -> list[dict]:
        """Check paper stops/targets on A005's fresh snapshot between 12 s cycles, also while the bot is
        stopped: Stop only blocks new entries (operator, 2026-12-23), as on the futures desk.
        Paper only: in real mode it returns [] and touches nothing on the real engine.
        A symbol without a fresh snapshot is skipped — the cycle covers it via REST, and while
        no cycle runs ``rest=True`` does."""
        # Cheap checks first: the gate check (real.ready) loads the whole paper history.
        positions = await asyncio.to_thread(self.paper.open_positions)
        if not positions:
            return []
        if (await asyncio.to_thread(self._active_engine))[1] != "paper":
            return []
        mark = {}
        for sym in {p["symbol"] for p in positions}:
            try:
                view = await asyncio.to_thread(market_source.get_market if rest else market_source.snapshot_view, sym)
            except Exception as exc:      # one unreadable coin must not leave the others unwatched
                self.log("warn", f"exit check: no price for {sym}: {exc}")
                continue
            if view is not None:
                mark[sym] = view.sell
        if not mark:
            return []
        if rest:      # the cycle does this while it runs: the price an "app closed" booking uses
            await asyncio.to_thread(self.paper.remember_marks, mark)
        async with self._trade_lock:
            closed = await asyncio.to_thread(self.paper.check_exits, mark)
        for c in closed:
            self.log("trade", f"EXIT {c['symbol']} @ {mark[c['symbol']]:.8g} "
                              f"{c['exit_reason']} PnL {c['pnl']:+.4f}")
        await self._after_close("paper", bool(closed))
        return closed

    async def heartbeat_forever(self, every_s: float = 10.0):
        """Proof the service is alive, with the freshest local price of anything held."""
        while True:
            try:
                marks = {}
                for pos in await asyncio.to_thread(self.paper.open_positions):
                    view = await asyncio.to_thread(market_source.snapshot_view, pos["symbol"])
                    if view is not None:
                        marks[pos["symbol"]] = view.price
                await asyncio.to_thread(self.paper.remember_marks, marks)
                await asyncio.to_thread(self.paper.heartbeat)
            except Exception as exc:   # never end the loop
                self.log("warn", f"heartbeat failed: {exc}")
            await asyncio.sleep(every_s)

    async def exit_watch_forever(self):
        logged: dict[str, float] = {}   # message -> monotonic ts of its last log; one log per message per minute
        while True:
            await asyncio.sleep(config.EXIT_CHECK_S)
            try:
                await self._exit_tick()
            except Exception as exc:   # never end the loop
                msg, now = f"exit watch error: {exc}", time.monotonic()
                if now - logged.get(msg, -60.0) >= 60:
                    logged.pop(msg, None)
                    logged[msg] = now       # re-insert: dict order = oldest log first
                    if len(logged) > 50:
                        del logged[next(iter(logged))]
                    self.log("error", msg)

    # ---------- trend mode: do what the orchestrator says ----------
    async def _trend_step(self, price: float, mark: dict, allowed: bool) -> bool:
        """Buy BTC when the orchestrator says allow, sell when it says the trend is down. Not knowing keeps
        whatever is held. Returns True if a position was closed."""
        base, _, quote = self.symbol.partition("/")
        view = (await asyncio.to_thread(orchestrator_view.read, base) if quote == "USDT"
                else {"allow": False, "regime": "unknown", "reason": f"{self.symbol} is not a USDT market"})
        action, closed = "hold", False
        async with self._trade_lock:
            held = [p for p in await asyncio.to_thread(self.paper.open_positions) if p.get("entry_factor") == TREND]
            # each held coin is judged by ITS OWN verdict, not by whichever symbol is on screen
            for pos in held:
                own = view if pos["symbol"] == self.symbol else await asyncio.to_thread(
                    orchestrator_view.read, pos["symbol"].partition("/")[0])
                p = mark.get(pos["symbol"])
                if own["regime"] != "down" or not p:
                    continue
                res = await asyncio.to_thread(self.paper.close_trade, pos, p, "trend_off")
                if res:
                    action, closed = "sell", True
                    self.log("trade", f"[PAPER] TREND SELL {pos['symbol']} @ {p:.2f} PnL {res['pnl']:+.2f}: {own['reason']}")
            mine = [p for p in held if p["symbol"] == self.symbol]
            if not mine and view["allow"] and allowed and not pause_flags.reason(self.symbol):
                opened = await asyncio.to_thread(self.paper.open_trend_trade, self.symbol, price,
                                                 f"TREND: {view['reason']}", {"orchestrator": view["reason"]})
                if opened:
                    action = "buy"
                    self.log("trade", f"[PAPER] TREND BUY {self.symbol} @ {price:.2f}: {view['reason']}")
        why = f"TREND {'holding' if mine and action == 'hold' else action.upper()} - {view['reason']}"
        self.last_signal = {"action": action, "confidence": 0.0, "reason": why, "price": price,
                            "details": (self.last_signal or {}).get("details", {})}
        if action == "hold":
            self.log("scan", f"{self.symbol} {price:.2f} · {why}")
        return closed

    # ---------- main loop ----------
    async def run_forever(self):
        while True:
            try:
                if not self.running:
                    await self._exit_tick(rest=True)
                if self.running or self.auto_paused:
                    await self._cycle()
                    self._note_cycle_ok()
            except Exception as exc:  # keep the loop alive on transient errors
                self._note_cycle_error()
                self.log("error", f"cycle error: {exc}")
                await self._broadcast({"type": "error", "message": str(exc),
                                       "consecutive_errors": self.consecutive_errors})
            await asyncio.sleep(self.interval)

    async def _cycle(self):
        # Fetch market data (blocking ccxt calls off the event loop)
        ohlcv = await asyncio.to_thread(
            collector.fetch_ohlcv, self.symbol, self.timeframe, 250
        )
        # Price + book: A005's live snapshot, else T01's own REST collector (labelled).
        self.price_source = None
        view = await asyncio.to_thread(market_source.get_market, self.symbol)
        self.price_source = view.source
        ticker = {"symbol": self.symbol, "last": view.price, "bid": view.bid, "ask": view.ask}
        order_book = {"bids": view.bids, "asks": view.asks}

        raw = ticker["last"]   # get_market guarantees a positive finite price on the fallback path
        try:
            price = float(raw)
        except (TypeError, ValueError):
            price = 0.0
        self.last_ticker = ticker

        # A zero/NaN price would make every stop-loss compare True and liquidate
        # the whole book at price 0. Never act on a non-positive price — skip the
        # entire cycle (no exits, no entries) and surface it.
        if not (price > 0):
            self.log("warn", f"skipped cycle: invalid price ({raw!r}) for {self.symbol}")
            await self._broadcast({"type": "error",
                                   "message": f"invalid price for {self.symbol}; cycle skipped"})
            return
        self.last_price = price

        # Route to the real engine only when the gate is unlocked, the operator
        # enabled it, creds exist and nothing is halted — otherwise paper.
        trader, mode = self._active_engine()
        self.active_mode = mode
        sell_at = view.sell if mode == "paper" else price
        mark = {self.symbol: sell_at}

        # Mark EVERY held symbol, not just the active one: the coin scan holds others,
        # and the operator can switch symbols while a position stays open.
        # Without its own mark price, check_exits() skips
        # that position (price is None) and its stop-loss / take-profit never
        # fire — a stranded, unmanaged position. Pull a fresh price for each
        # other held symbol so its exits are always evaluated.
        try:
            for pos in await asyncio.to_thread(trader.open_positions):
                sym = pos["symbol"]
                if sym in mark:
                    continue
                try:
                    held_view = await asyncio.to_thread(market_source.get_market, sym)
                    mp = held_view.sell if mode == "paper" else held_view.price
                    if mp and float(mp) > 0:
                        mark[sym] = float(mp)
                except Exception as exc:
                    self.log("warn", f"mark price fetch failed for {sym}: {exc}")
        except Exception as exc:
            self.log("warn", f"could not enumerate open positions: {exc}")

        # remembered so a position left by a closed app is booked at what the bot last saw
        try:
            await asyncio.to_thread(self.paper.remember_marks, mark)
        except Exception as exc:
            self.log("warn", f"paper housekeeping failed: {exc}")

        # DB (and, in real mode, network) work runs off the event loop so a slow
        # query/order never stalls the WebSocket broadcasts or the API.
        if mode == "real":
            try:
                eq = await asyncio.to_thread(trader.equity, mark)
                base = self._real_daily_base(eq)
            except Exception as exc:
                self.log("error", f"real equity read failed: {exc}")
                base = None
            allowed, msg = await asyncio.to_thread(circuit_breaker.trading_allowed, "real", base)
        else:
            allowed, msg = await asyncio.to_thread(circuit_breaker.trading_allowed, "paper")

        # a halt (loss limit, emergency stop) is why there are no trades then, not strict filters
        if mode == "paper" and allowed and not pause_flags.reason(self.symbol):
            try:
                async with self._learn_lock:
                    await asyncio.to_thread(engine.relax_if_idle)
            except Exception as exc:
                self.log("warn", f"filter relax failed: {exc}")

        # Manage existing positions first (stop-loss / take-profit)
        try:
            async with self._trade_lock:
                closed = await asyncio.to_thread(trader.check_exits, mark)
        except Exception as exc:
            self.log("error", f"exit check failed ({mode}): {exc}")
            closed = []
        did_close = bool(closed)   # did any position resolve this cycle?
        for c in closed:
            self.log("trade", f"EXIT {c['symbol']} @ {mark.get(c['symbol'], 0):.8g} "
                              f"{c['exit_reason']} PnL {c['pnl']:+.4f}")

        # Analyze on CLOSED bars only (the forming candle repaints).
        bars = self._closed_bars(ohlcv)
        df = indicators.compute_all(bars)
        cur_params = engine.load_params()
        signal = await self._decide(df, cur_params)
        # Latest ATR feeds volatility-adaptive stops/sizing; NaN while warming up.
        atr_v = signals._safe(df.iloc[-1].get("atr"), 0.0) if len(df) else 0.0
        # Non-acting foresight (conservative/standard/aggressive) for the dashboard.
        predictions = engine.predict_scenarios(df)
        self.last_indicators = signal.details.get("indicators", {})
        self.last_signal = {
            "action": signal.action,
            "confidence": round(signal.confidence, 2),
            "reason": signal.reason,
            "price": price,
            "details": signal.details,
        }

        opened = None
        trend_mode = mode == "paper" and config.ENTRY_MODE == "trend"
        if trend_mode:
            try:
                did_close = await self._trend_step(price, mark, allowed) or did_close
            except Exception as exc:
                self.log("error", f"trend step failed: {exc}")
        try:
            # positions are re-read inside the lock: one the exit loop just closed is gone
            async with self._trade_lock:
                if trend_mode:      # the vote is still shown on the dashboard, but it places nothing
                    signal = signals.Signal("hold", signal.confidence, signal.reason, price, signal.details)
                if allowed and signal.action == "buy":
                    opened = await self._enter(trader, mode, self.symbol, view, signal, atr_v, cur_params)
                elif signal.action == "sell":
                    did_close = await self._sell_on_signal(trader, mode, self.symbol, sell_at) or did_close
                elif not trend_mode:
                    self.log("scan", f"{self.symbol} {price:.8g} · {signal.reason}")
        except Exception as exc:
            self.log("error", f"order failed ({mode}): {exc}")

        await self._after_close(mode, did_close)
        params = engine.load_params()

        await self._broadcast({
            "type": "tick",
            "symbol": self.symbol,
            "timeframe": self.timeframe,
            "price": price,
            "ticker": ticker,
            "order_book": order_book,
            "signal": self.last_signal,
            "indicators": self.last_indicators,
            "predictions": predictions,
            "params": params,
            "opened": opened,
            "closed": closed,
            "mode": mode,
            "running": self.running,
            "trading_allowed": allowed,
            "halt_reason": None if allowed else msg,
            "activity": list(self.activity)[-12:],
            "ts": _now_iso(),
        })


bot = TradingBot()
