"""Next generation, by the rule the operator chose (2026-12-08).

A bot that made money survives unchanged. Every other slot is refilled half with mutated
children of the least-losing bots, half with brand new random bots, so a losing habit
cannot take over. "Never traded" is not "lost the least": PARENTS need MIN_TRADES closed trades
(a bot that made money survives however few trades it made).
"""
import random

from .strategies import random_bot, tradable

MIN_TRADES = 3


def lesson(params: dict, causes: dict) -> tuple[dict, str | None]:
    """Correct the mistake behind most of the parent's trades. No clear mistake, no change."""
    total = sum(causes.values())
    if total and causes.get("price rose but less than fees", 0) >= 0.4 * total:
        return (dict(params, min_move=round(min(0.05, params.get("min_move", 0.002) * 1.5), 5)),
                "lost to fees, now waits for bigger moves")
    if total and causes.get("price fell", 0) >= 0.7 * total:
        return (dict(params, threshold=round(params.get("threshold", 0.001) * 1.3, 5)),
                "bought into falls, now wants a stronger signal")
    return params, None


def _mutate(parent: dict, rng: random.Random) -> dict:
    p = dict(parent["params"])
    p["n"] = max(5, min(40, p.get("n", 20) + rng.randint(-5, 5)))
    p["threshold"] = round(p.get("threshold", 0.001) * rng.uniform(0.7, 1.4), 5)
    p["p"] = round(min(0.5, p.get("p", 0.05) * rng.uniform(0.7, 1.4)), 3)
    p["seed"] = rng.randrange(10 ** 6)
    if rng.random() < 0.15:
        p["herd"] = rng.choice((-1, 0, 1))
    return {"bot_id": f"bot_{rng.getrandbits(32):08x}", "strategy": parent["strategy"], "params": p}


def breed(results: list[dict], population: int, rng: random.Random, start: float = 1000.0,
          min_trades: int = MIN_TRADES, lessons: bool = True) -> list[dict]:
    """results: one row per finished bot (bot_id, strategy, params, equity, trades).
    Returns `population` bot specs, each with an `origin` saying where it came from."""
    control = dict(random_bot("scalper_forced", rng), origin="control")
    ranked = sorted((r for r in results if r["strategy"] != "scalper_forced"), key=lambda r: -r["equity"])
    active = [r for r in ranked if r["trades"] >= min_trades]
    kept = [{"bot_id": r["bot_id"], "strategy": r["strategy"], "params": dict(r["params"]),
             "origin": "survived"} for r in ranked if r["equity"] > start][:population - 1]
    slots = population - 1 - len(kept)
    parents = active[:max(1, population // 5)]  # losers or winners: the best that traded
    born = []
    for i in range(slots // 2 if parents else 0):
        parent = parents[i % len(parents)]
        params, learned = (lesson(parent["params"], parent.get("causes", {})) if lessons
                           else (parent["params"], None))
        born.append(dict(_mutate(dict(parent, params=params), rng),
                         origin=f"child of {parent['bot_id']} (equity {parent['equity']:.2f}, "
                                f"{parent['trades']} trades)" + (f" lesson: {learned}" if learned else "")))
    names = tradable()
    born += [dict(random_bot(names[i % len(names)], rng), origin="fresh") for i in range(slots - len(born))]
    return [control] + kept + born
