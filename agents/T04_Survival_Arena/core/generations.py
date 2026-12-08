"""Run generations on consecutive unseen windows, then examine the evolved population
against a fresh random one on one more window that neither has seen."""
import random

from .arena import Arena
from .evolve import MIN_TRADES, breed
from .store import Store
from .strategies import build_population
from .wallet import Wallet


def _summary(results: list[dict], start: float, death: float) -> dict:
    rows = [r for r in results if r["strategy"] != "scalper_forced"]  # the control is there to die
    n = len(rows) or 1
    return {"bots": len(rows),
            "avg_equity": round(sum(r["equity"] for r in rows) / n, 2),
            "avg_trades": round(sum(r["trades"] for r in rows) / n, 1),
            "in_profit": sum(r["equity"] > start for r in rows),
            "idle": sum(r["trades"] < MIN_TRADES for r in rows),
            "dead": sum(r["equity"] < death for r in rows),
            "herd": {h: sum(r["params"].get("herd", 0) == h for r in rows) for h in (-1, 0, 1)}}


def evolve(csv_path: str, store: Store, population: int = 50, generations: int = 6, bars: int = 1440,
           exam_bars: int | None = None, seed: int = 0, start_bar: int = 0, log=lambda g: None) -> dict:
    arena = Arena(csv_path, store, population=population, seed=seed)
    exam_bars = exam_bars or 3 * bars
    closes = arena.feed()["close"]
    need = start_bar + generations * bars + exam_bars
    if need > len(closes):
        raise ValueError(f"needs {need} bars, the price file has {len(closes)}")

    def hold(a: int, b: int) -> float:
        wallet = Wallet(arena.start)
        wallet.buy(float(closes.iat[a]))
        return round(wallet.equity(float(closes.iat[b - 1])), 2)

    rng = random.Random(seed)
    bots = build_population(population, seed)
    history = []
    for g in range(generations):
        a = start_bar + g * bars
        res = arena.run(bars, bots=bots, start_bar=a)
        history.append(dict(_summary(res["results"], arena.start, arena.death),
                            generation=g + 1, bars=(a, a + bars), buy_and_hold=hold(a, a + bars)))
        log(history[-1])
        bots = breed(res["results"], population, rng, arena.start)
        store.record_many([
            {"ts": f"generation {g + 2}", "bot_id": b["bot_id"],
             "kind": "survived" if b["origin"] == "survived" else "birth", "strategy": b["strategy"],
             "detail": b["origin"], "bot_gain": 0.0, "our_cost": 0.0,
             "provenance": f"{res['source']}:breed"}
            for b in bots if b["origin"] != "control"])

    a = start_bar + generations * bars
    exam = {"bars": (a, a + exam_bars), "buy_and_hold": hold(a, a + exam_bars)}
    for name, side in (("evolved", bots), ("fresh", build_population(population, seed + 1))):
        res = arena.run(exam_bars, bots=side, start_bar=a)
        exam[name] = _summary(res["results"], arena.start, arena.death)
    return {"generations": history, "exam": exam, "start": arena.start}
