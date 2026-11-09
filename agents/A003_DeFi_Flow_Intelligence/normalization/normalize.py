"""Normalization (layer: normalization). Raw payloads -> A003 models."""
from __future__ import annotations

from agents.A003_DeFi_Flow_Intelligence.core.models import (
    PegObservation, PoolSnapshot, ProtocolSnapshot, Provenance)
from agents.A003_DeFi_Flow_Intelligence.validation.checks import valid_protocol_rows, valid_yield_chart

STABLE = {"USDT", "USDC", "DAI", "USDE", "USDS", "FDUSD", "PYUSD"}


def protocol_snapshots(slug: str, payload: object, prov: Provenance) -> tuple[list[ProtocolSnapshot], int]:
    rows, dropped = valid_protocol_rows(payload)
    snaps = []
    for ts, qty, usd, flags in rows:
        toks = {s: (float(qty[s]), float(usd.get(s, 0.0))) for s in qty if s in usd}
        snaps.append(ProtocolSnapshot(slug, ts, toks, prov, flags))
    return snaps, dropped


def dex_pairs(payload: object, ts: int, prov: Provenance, canonical: dict | None = None,
              min_liq: float = 1_000_000) -> tuple[list[PoolSnapshot], list[PegObservation]]:
    """Pools always; pegs ONLY for canonical stablecoin contracts above a liquidity floor (symbols are spoofable)."""
    canonical = canonical or {}
    pools, pegs = [], []
    for p in (payload.get("pairs") or []) if isinstance(payload, dict) else []:
        liq = (p.get("liquidity") or {}).get("usd")
        pid = p.get("pairAddress")
        if pid and isinstance(liq, (int, float)) and liq >= 0:
            pools.append(PoolSnapshot(pid, ts, float(liq), prov))
        bt = p.get("baseToken") or {}
        base, addr, chain = str(bt.get("symbol", "")).upper(), str(bt.get("address", "")), p.get("chainId")
        want = (canonical.get(base) or {}).get(chain)
        if not want or addr.lower() != want.lower() or not isinstance(liq, (int, float)) or liq < min_liq:
            continue
        try:
            price = float(p.get("priceUsd"))
        except (TypeError, ValueError):
            continue
        if price > 0:
            pegs.append(PegObservation(base, ts, f"dex:{chain}:{p.get('dexId')}", price, prov))
    return pools, pegs


def defillama_pegs(payload: object, ts: int, prov: Provenance) -> list[PegObservation]:
    out = []
    for a in (payload.get("peggedAssets") or []) if isinstance(payload, dict) else []:
        sym, price = str(a.get("symbol", "")).upper(), a.get("price")
        if sym in STABLE and isinstance(price, (int, float)) and price > 0:
            out.append(PegObservation(sym, ts, "defillama", float(price), prov))
    return out


def yield_pool_history(pool: str, payload: object, prov: Provenance) -> tuple[list[PoolSnapshot], int]:
    """Daily pool TVL history from DeFiLlama yields /chart/{pool}. pool_id is namespaced `yl:`."""
    rows, dropped = valid_yield_chart(payload)
    return [PoolSnapshot(f"yl:{pool}", ts, tvl, prov) for ts, tvl in rows], dropped
