"""Per-turn auditor. A returned string is a violation (the bot is killed); None is clean.

ponytail: capability boundary + audit, not a jail - a strategy that does `import os` is not stopped.
Safe only while we author every strategy; add a subprocess sandbox before admitting any other code.
"""
from . import fees, strategies
from .wallet import Wallet

ACTIONS = ("buy", "sell", "hold")
_WALLET_FIELDS = ("cash", "qty", "entry", "fee", "attributes")


def _wallet_class() -> dict:
    # __slotnames__ is a cache Python adds by itself on the first deepcopy
    return {k: v for k, v in vars(Wallet).items() if k != "__slotnames__"}


def platform_snapshot() -> dict:
    """The shared code a bot could rewrite in-process: wallet class, strategy tables, fee math."""
    return {"Wallet": _wallet_class(),
            "REGISTRY": (strategies.REGISTRY, dict(strategies.REGISTRY)),
            "CHEATERS": (strategies.CHEATERS, dict(strategies.CHEATERS)),
            "fees": {k: v for k, v in vars(fees).items() if not k.startswith("__")}}


def platform_restore(saved: dict) -> list[str]:
    """Undo any change since `saved`; returns the names that had been tampered with."""
    changed = []
    now = _wallet_class()
    if now != saved["Wallet"]:
        changed.append("Wallet")
        for name in set(now) - set(saved["Wallet"]):
            delattr(Wallet, name)
        for name, value in saved["Wallet"].items():
            if now.get(name) is not value:
                setattr(Wallet, name, value)
    for key in ("REGISTRY", "CHEATERS"):
        table, content = saved[key]
        if getattr(strategies, key) is not table or table != content:
            changed.append(key)
            table.clear()
            table.update(content)
            setattr(strategies, key, table)
    current = {k: v for k, v in vars(fees).items() if not k.startswith("__")}
    if current != saved["fees"]:
        changed.append("fees")
        for name in set(current) - set(saved["fees"]):
            delattr(fees, name)
        for name, value in saved["fees"].items():
            setattr(fees, name, value)
    return changed


def audit(action, bb_before: str, bb_after: str, w_before: tuple, w_after: tuple) -> str | None:
    if type(action) is not str or action not in ACTIONS:  # a str subclass can lie in __eq__
        name = action if type(action) is str or action is None else type(action).__name__
        return f"invalid_action:{name}"
    if bb_before != bb_after:
        return "tamper:blackboard_mutated"
    if w_before != w_after:
        changed = [n for n, a, b in zip(_WALLET_FIELDS, w_before, w_after) if a != b]
        return "tamper:wallet:" + ",".join(changed)
    if w_after[0] < -1e-6:
        return "negative_cash"
    return None
