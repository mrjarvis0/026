"""Deterministic synthetic data for `demo` and tests (layer: core). Not real market data."""
from __future__ import annotations

import math

from agents.A003_DeFi_Flow_Intelligence.core.models import PegObservation, PoolSnapshot, ProtocolSnapshot

DAY = 86400
T0 = 1_700_000_000


def protocol_series(slug: str, days: int = 60, last_price_mult: float = 1.0, last_flow_mult: float = 1.0):
    """ETH/USDC protocol with small deterministic wiggle; final day can carry a pure price move or a real outflow."""
    snaps = []
    for i in range(days):
        eth_q = 1000 * (1 + 0.004 * math.sin(i))
        eth_p = 2000 * (1 + 0.003 * math.cos(i))
        usdc_q = 2_000_000 * (1 + 0.003 * math.sin(i * 1.3))
        if i == days - 1:
            eth_p *= last_price_mult
            eth_q *= last_flow_mult
            usdc_q *= last_flow_mult
        snaps.append(ProtocolSnapshot(slug, T0 + i * DAY, {"ETH": (eth_q, eth_q * eth_p), "USDC": (usdc_q, usdc_q)}))
    return snaps


def pool_series(pool_id: str, days: int = 60, last_mult: float = 1.0):
    out = []
    for i in range(days):
        liq = 5_000_000 * (1 + 0.01 * math.sin(i))
        if i == days - 1:
            liq *= last_mult
        out.append(PoolSnapshot(pool_id, T0 + i * DAY, liq))
    return out


def peg_series(asset: str, minutes: int = 30, price: float = 0.97):
    obs = []
    for m in range(minutes):
        for venue in ("defillama", "dex:uniswap"):
            obs.append(PegObservation(asset, T0 + m * 60, venue, price))
    return obs
