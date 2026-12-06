"""Per-turn auditor. A returned string is a violation (the bot is killed); None is clean.

ponytail: capability boundary + audit, not a jail - a strategy that does `import os` is not stopped.
Safe only while we author every strategy; add a subprocess sandbox before admitting any other code.
"""
ACTIONS = ("buy", "sell", "hold")


def audit(action, bb_before: str, bb_after: str, w_before: tuple, w_after: tuple) -> str | None:
    if action not in ACTIONS:
        return f"invalid_action:{action}"
    if bb_before != bb_after:
        return "tamper:blackboard_mutated"
    if w_before != w_after:
        return "tamper:wallet"
    if w_after[0] < -1e-6:
        return "negative_cash"
    return None
