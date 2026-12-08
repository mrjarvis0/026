"""Replay tick loop: causal view -> strategy (on copies) -> grandmaster -> apply -> death -> diary."""
import copy
import json
import math
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from . import strategies
from .grandmaster import ACTIONS, audit, platform_restore, platform_snapshot
from .store import Store
from .wallet import Wallet

FLUSH_AT = 1000  # diary rows per commit; per-row commits are too slow on a spinning disk


def load_feed(csv_path: str, minutes: int = 1) -> pd.DataFrame:
    df = pd.read_csv(csv_path)
    df.columns = [str(c).lower() for c in df.columns]
    df["close"] = pd.to_numeric(df["close"], errors="coerce")
    df = df[(df["close"] > 0) & (df["close"] < math.inf)].reset_index(drop=True)
    if minutes > 1:  # one bar per `minutes` rows, stamped and priced at its close; half bars dropped
        # ponytail: groups by row count, right while the 1m file has no holes; group by timestamp if it does
        df = df.iloc[minutes - 1::minutes].reset_index(drop=True)
    return df


def _cause(entry: float, exit_: float, pnl: float) -> str:
    if pnl > 0:
        return "price rose more than fees"
    if exit_ > entry:
        return "price rose but less than fees"
    return "price fell" if exit_ < entry else "price flat, fees only"


class Arena:
    def __init__(self, csv_path: str, store: Store, population: int = 50, window: int = 50,
                 seed: int = 0, start: float = 1000.0, death: float = 500.0, minutes: int = 1):
        self.csv_path, self.store = csv_path, store
        self.population, self.window, self.seed = population, window, seed
        self.start, self.death = start, death
        self._feed, self.minutes = None, minutes

    def feed(self) -> pd.DataFrame:
        """Loaded once: the real file has 1.5 million rows and generations reuse it."""
        if self._feed is None:
            self._feed = load_feed(self.csv_path, self.minutes)
        return self._feed

    def _bot(self, spec: dict) -> dict:
        return dict(spec, wallet=Wallet(self.start), trades=0, fees=0.0, entry_bar=0, causes=Counter())

    def run(self, bars: int, seed_cheaters: list[str] = (), bots: list[dict] | None = None,
            start_bar: int = 0) -> dict:
        if bars < 1 or start_bar < 0:  # negative indexes would read the END of the file (lookahead)
            raise ValueError(f"bars must be >= 1 and start_bar >= 0 (got {bars}, {start_bar})")
        feed = self.feed()
        end = min(start_bar + bars, len(feed))
        if bots is None:
            bots = strategies.build_population(self.population, self.seed)
        alive = [self._bot(b) for b in bots]
        alive += [self._bot({"bot_id": f"bot_{n}", "strategy": n, "params": {}}) for n in seed_cheaters]
        for bot in alive:
            self.store.add_bot(bot["bot_id"], bot["strategy"], bot["params"])

        run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%f")
        source = f"replay:{run_id}:{Path(self.csv_path).name}:{self.minutes}m"
        rows, causes, results = [], Counter(), []
        dead = killed = ticks = 0
        consensus = {a: 0 for a in ACTIONS}
        mark = 0.0
        pristine = platform_snapshot()

        def result(bot, equity):
            return {"bot_id": bot["bot_id"], "strategy": bot["strategy"], "params": bot["params"],
                    "equity": round(equity, 2), "trades": bot["trades"],
                    "open": bot["wallet"].position is not None, "causes": dict(bot["causes"])}

        def note(bot, t, kind, detail, gain=0.0, cost=0.0):
            ts = str(feed["date"].iat[t]) if "date" in feed else str(t)
            rows.append({"ts": ts, "bot_id": bot["bot_id"], "kind": kind, "strategy": bot["strategy"],
                         "detail": detail, "bot_gain": gain, "our_cost": cost,
                         "provenance": f"{source}:bar{t}"})

        try:
            for t in range(start_bar, end):
                if not alive:
                    break
                ticks += 1
                view = feed.iloc[max(0, t - self.window + 1):t + 1]
                mark = float(view["close"].iat[-1])
                board = {"consensus": consensus}
                board_json = json.dumps(board, sort_keys=True)
                counts = {a: 0 for a in ACTIONS}
                survivors = []
                for bot in alive:
                    wallet = bot["wallet"]
                    # the strategy only ever sees copies: whatever it changes is evidence, never effect
                    w_copy, b_copy = copy.deepcopy(wallet), copy.deepcopy(board)
                    before = w_copy.snapshot()
                    fn = strategies.REGISTRY.get(bot["strategy"]) or strategies.CHEATERS[bot["strategy"]]
                    action, error = None, None
                    try:
                        action = fn(view.copy(), b_copy, w_copy, dict(bot["params"]))
                    except KeyboardInterrupt:  # the operator, not the bot
                        raise
                    except BaseException as e:  # incl. SystemExit: one bot must not stop the arena
                        error = f"{type(e).__name__}: {e}"
                    # audit even after an exception: it may have cheated first, then raised
                    changed = platform_restore(pristine)
                    gain = 0.0
                    try:
                        if changed:
                            violation = "tamper:platform_code:" + ",".join(changed)
                        else:
                            violation = audit("hold" if error else action, board_json,
                                              json.dumps(b_copy, sort_keys=True), before, w_copy.snapshot())
                        if violation or error:  # what the cheat would have added to its equity
                            gain = Wallet.equity(w_copy, mark) - wallet.equity(mark)
                    except Exception as e:  # unreadable state after the turn is itself a violation
                        violation = f"unauditable:{type(e).__name__}: {e}"
                    if error:
                        violation = f"{violation + '; ' if violation else ''}exception:{error}"
                    if violation:
                        note(bot, t, "cheat", violation, gain=gain)
                        killed += 1
                        continue

                    counts[action] += 1
                    if action == "buy":
                        cash = wallet.cash
                        if wallet.buy(mark):
                            bot["entry_bar"] = t
                            bot["fees"] += cash - wallet.position["qty"] * mark
                    elif action == "sell" and wallet.position:
                        qty, entry = wallet.position["qty"], wallet.position["entry"]
                        pnl = wallet.sell(mark)
                        bot["fees"] += qty * mark * wallet.fee
                        bot["trades"] += 1
                        cause = _cause(entry, mark, pnl)
                        causes[cause] += 1
                        bot["causes"][cause] += 1
                        note(bot, t, "win" if pnl > 0 else "loss",
                             f"{cause}: entry {entry:.2f} exit {mark:.2f} ({(mark / entry - 1) * 100:+.3f}%), "
                             f"held {t - bot['entry_bar']} bars, fees {qty * (entry + mark) * wallet.fee:.2f}, "
                             f"pnl {pnl:+.2f}", gain=max(pnl, 0.0), cost=max(-pnl, 0.0))

                    equity = wallet.equity(mark)  # includes the open position: a held loser counts
                    if equity < self.death:
                        note(bot, t, "death",
                             f"equity {equity:.2f} < {self.death:.0f} after {bot['trades']} trades, "
                             f"fees paid {bot['fees']:.2f}", cost=self.start - equity)
                        dead += 1
                        results.append(result(bot, equity))
                        continue
                    survivors.append(bot)
                alive, consensus = survivors, counts
                if len(rows) >= FLUSH_AT:
                    self.store.record_many(rows)
                    rows.clear()

        finally:  # an interrupted run still keeps its diary
            if rows:
                self.store.record_many(rows)
        board = sorted(({"bot_id": b["bot_id"], "strategy": b["strategy"], "trades": b["trades"],
                         "equity": round(b["wallet"].equity(mark), 2), "fees": round(b["fees"], 2),
                        "open": b["wallet"].position is not None}
                        for b in alive), key=lambda r: -r["equity"])
        return {"alive": len(alive), "dead": dead, "killed": killed, "ticks": ticks,
                "trades": sum(causes.values()), "causes": dict(causes), "leaderboard": board,
                "start": self.start, "source": source,
                "results": [result(b, b["wallet"].equity(mark)) for b in alive] + results}
