"""Prove a gap is real before any order book is fetched: same coin, and a wallet path that is open.

Everything here is pure: wallet data in, verdict out. A route is verified only if some network exists on
both exchanges where the buy side can withdraw, the sell side can deposit, and the contract address is the
same. Anything not proven is rejected with a reason, never guessed.
"""
from __future__ import annotations

from typing import NamedTuple

REASONS = ("no_wallet_data", "wallet_unknown", "wallet_closed", "no_common_network",
           "different_contract", "unverified_native")
# Which reason wins when several networks fail for different reasons (first = most informative).
_PRECEDENCE = ("no_wallet_data", "wallet_closed", "wallet_unknown", "different_contract",
               "unverified_native", "no_common_network")
_CONTRACT_KEYS = ("addr", "contractAddress", "contract")   # gate/kucoin-bitget-htx-poloniex/xt publish it differently


class Verdict(NamedTuple):
    ok: bool
    reason: str
    network: str | None = None
    coin_fee: float | None = None


def _contract(info: dict | None) -> str | None:
    for key in _CONTRACT_KEYS:
        value = (info or {}).get(key)
        if value:
            return str(value)
    return None


def normalize_wallets(currencies: dict) -> dict[str, dict[str, dict]]:
    """ccxt ``fetch_currencies()`` -> {coin: {network_key: {deposit, withdraw, contract, fee}}}."""
    out: dict[str, dict[str, dict]] = {}
    for coin, entry in (currencies or {}).items():
        nets = {key: {"deposit": n.get("deposit"), "withdraw": n.get("withdraw"),
                      "contract": _contract(n.get("info")), "fee": n.get("fee")}
                for key, n in ((entry or {}).get("networks") or {}).items()}
        if nets:
            out[coin] = nets
    return out


def _same_contract(a: str, b: str) -> bool:
    fold = lambda c: c.lower() if c.startswith("0x") else c      # only 0x addresses are case-insensitive
    return fold(a) == fold(b)


def _pair_reason(coin: str, buy_key: str, buy: dict, sell_key: str, sell: dict, aliases: dict) -> str | None:
    """None if this pair of networks proves the route, else the reason it does not."""
    problems = []
    statuses = (buy["withdraw"], sell["deposit"])
    if False in statuses:
        problems.append("wallet_closed")
    elif None in statuses:
        problems.append("wallet_unknown")
    a, b = buy["contract"], sell["contract"]
    if a and b:
        if not _same_contract(a, b):
            problems.append("different_contract")
    elif a or b:
        problems.append("different_contract")
    else:
        group = aliases.get(coin) or []
        if not (buy_key in group and sell_key in group):
            problems.append("unverified_native")
    return min(problems, key=_PRECEDENCE.index) if problems else None


def verify_route(coin: str, buy: dict | None, sell: dict | None, aliases: dict[str, list[str]]) -> Verdict:
    """``buy``/``sell``: this coin's networks on the buy-side / sell-side exchange (from ``normalize_wallets``)."""
    if not buy or not sell:
        return Verdict(False, "no_wallet_data")
    group = aliases.get(coin) or []
    reasons = []
    for bk, b in buy.items():
        for sk, s in sell.items():
            if bk == sk or (bk in group and sk in group):
                reason = _pair_reason(coin, bk, b, sk, s, aliases)
                if reason is None:
                    return Verdict(True, "ok", bk, b["fee"])
                reasons.append(reason)
    if reasons:
        return Verdict(False, min(reasons, key=_PRECEDENCE.index))
    # no network name in common: could still be one native chain under two names
    if any(not n["contract"] for n in buy.values()) and any(not n["contract"] for n in sell.values()):
        return Verdict(False, "unverified_native")
    return Verdict(False, "no_common_network")
