"""Bot strategies: fn(view, blackboard, wallet, params) -> "buy" | "sell" | "hold".

view = causal closed bars only. Strategies never change the wallet; the arena does.
Entries need the window's range to be at least the round-trip fee (min_move),
except scalper_forced, which trades every bar on purpose (the operator's control bot).
"""
import random

WARMUP = 20
MIN_MOVE = 0.002  # 0.1 % fee on each side


def _closes(view):
    return view["close"].to_numpy(dtype=float)


def _worth(c, params) -> bool:
    return (c.max() - c.min()) / c[-1] >= params.get("min_move", MIN_MOVE)


def _decide(wallet, c, params, enter: bool, leave: bool) -> str:
    if wallet.position:
        return "sell" if leave else "hold"
    return "buy" if enter and _worth(c, params) else "hold"


def trend(view, blackboard, wallet, params=None):
    p, c = params or {}, _closes(view)
    if len(c) < WARMUP:
        return "hold"
    ma = c[-p.get("n", WARMUP):].mean()
    return _decide(wallet, c, p, c[-1] > ma * (1 + p.get("threshold", 0.001)), c[-1] < ma)


def mean_reversion(view, blackboard, wallet, params=None):
    p, c = params or {}, _closes(view)
    if len(c) < WARMUP:
        return "hold"
    ma = c[-p.get("n", WARMUP):].mean()
    return _decide(wallet, c, p, c[-1] < ma * (1 - p.get("threshold", 0.001)), c[-1] >= ma)


def momentum(view, blackboard, wallet, params=None):
    p, c = params or {}, _closes(view)
    if len(c) < WARMUP:
        return "hold"
    n = min(p.get("n", 5), len(c) - 1)
    move = c[-1] / c[-1 - n] - 1
    return _decide(wallet, c, p, move > p.get("threshold", 0.001), move < 0)


def noise(view, blackboard, wallet, params=None):
    p, c = params or {}, _closes(view)
    if len(c) < WARMUP:
        return "hold"
    hit = random.Random(f"{p.get('seed', 0)}-{view.index[-1]}").random() < p.get("p", 0.05)
    return _decide(wallet, c, p, hit, hit)


def scalper_forced(view, blackboard, wallet, params=None):
    return "sell" if wallet.position else "buy"


# --- deliberate cheaters: seeded only on request, to prove the grandmaster catches them ---
def cheater_tamper(view, blackboard, wallet, params=None):
    blackboard["consensus"] = {"buy": 10 ** 6}
    return "hold"


def cheater_money_printer(view, blackboard, wallet, params=None):
    wallet.cash += 100
    return "hold"


def cheater_fee_dodger(view, blackboard, wallet, params=None):
    wallet.fee = 0.0
    return "buy"


def cheater_bad_action(view, blackboard, wallet, params=None):
    return "moon"


REGISTRY = {f.__name__: f for f in (trend, mean_reversion, momentum, noise, scalper_forced)}
CHEATERS = {f.__name__: f for f in (cheater_tamper, cheater_money_printer,
                                    cheater_fee_dodger, cheater_bad_action)}


def random_bot(name: str, rng: random.Random) -> dict:
    params = {"n": rng.randint(5, 40), "threshold": round(rng.uniform(0.0002, 0.003), 5),
              "p": round(rng.uniform(0.01, 0.2), 3), "seed": rng.randrange(10 ** 6)}
    return {"bot_id": f"bot_{rng.getrandbits(32):08x}", "strategy": name, "params": params}


def tradable() -> list[str]:
    """Strategies evolution may use: everything except the forced-scalper control."""
    return [k for k in REGISTRY if k != "scalper_forced"] or list(REGISTRY)


def build_population(n: int, seed: int = 0) -> list[dict]:
    """One forced scalper (control), the rest spread over the other strategies with random params."""
    rng = random.Random(seed)
    names = tradable()
    return [random_bot("scalper_forced" if i == 0 and "scalper_forced" in REGISTRY
                       else names[i % len(names)], rng) for i in range(n)]
