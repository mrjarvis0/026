"""TVL decomposition (layer: core). dTVL = P + F + C, exactly, from token quantities.

P = sum q0*(p1-p0)   price effect      F = sum (q1-q0)*p0   flow effect
C = sum (q1-q0)*(p1-p0)   cross term (reported, never hidden)
Tokens present on only one side are treated as q=0 on the other side (price from the side present).
"""
from __future__ import annotations

from agents.A003_DeFi_Flow_Intelligence.core.models import ProtocolSnapshot


def _price(q: float, usd: float) -> float:
    return usd / q if q else 0.0


def decompose(prev: ProtocolSnapshot, cur: ProtocolSnapshot, exclude: frozenset[str] = frozenset()) -> dict:
    p_eff = f_eff = c_eff = 0.0
    for sym in set(prev.tokens) | set(cur.tokens):
        if sym in exclude:
            continue
        q0, u0 = prev.tokens.get(sym, (0.0, 0.0))
        q1, u1 = cur.tokens.get(sym, (0.0, 0.0))
        p0 = _price(q0, u0) or _price(q1, u1)
        p1 = _price(q1, u1) or p0
        p_eff += q0 * (p1 - p0)
        f_eff += (q1 - q0) * p0
        c_eff += (q1 - q0) * (p1 - p0)
    tvl0 = sum(u for s, (_, u) in prev.tokens.items() if s not in exclude)
    tvl1 = sum(u for s, (_, u) in cur.tokens.items() if s not in exclude)
    return {"price_effect": p_eff, "flow_effect": f_eff, "cross_term": c_eff,
            "dTVL": tvl1 - tvl0, "tvl_prev": tvl0,
            "identity_error": (tvl1 - tvl0) - (p_eff + f_eff + c_eff),
            "flow_ratio": f_eff / tvl0 if tvl0 else None}
