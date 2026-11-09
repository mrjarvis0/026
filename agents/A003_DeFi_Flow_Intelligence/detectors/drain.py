"""DET-DEFI-DRAIN-02: pool liquidity drop + concentration (layer: intelligence)."""
from __future__ import annotations

import math

from agents.A003_DeFi_Flow_Intelligence.core import config_loader as cfg
from agents.A003_DeFi_Flow_Intelligence.core.models import Finding, PoolSnapshot
from agents.A003_DeFi_Flow_Intelligence.core.robust import robust_z
from agents.A003_DeFi_Flow_Intelligence.detectors.common import (
    BASE_ALTERNATIVES, cannot_determine, daily_steps, deviation_text, provs, tail_ok)

DET = "DET-DEFI-DRAIN-02"


def hhi(shares: list[float]) -> float:
    tot = sum(shares)
    return sum((s / tot) ** 2 for s in shares) if tot else 0.0


def run(pool_id: str, snaps: list[PoolSnapshot], min_history: int | None = None) -> Finding:
    c = cfg.detector(DET)
    need = min_history if min_history is not None else c["min_history"]["daily_weeks"] * 7
    pairs = daily_steps(snaps)
    if len(pairs) < need + 1:
        return cannot_determine(DET, pool_id, f"{len(pairs)} usable daily steps, need > {need}", {"usable_steps": len(pairs)})
    if not tail_ok(snaps, pairs):
        return cannot_determine(DET, pool_id, "latest observation is not part of a usable daily step")
    if pairs[-1][1].liquidity_usd < c["min_pool_liquidity_usd"] and pairs[-1][0].liquidity_usd < c["min_pool_liquidity_usd"]:
        return cannot_determine(DET, pool_id, "pool below minimum liquidity filter")
    pairs = [(a, b) for a, b in pairs if a.liquidity_usd > 0 and b.liquidity_usd > 0]
    if len(pairs) < need + 1:
        return cannot_determine(DET, pool_id, "too many non-positive liquidity rows")
    logs = [math.log(b.liquidity_usd / a.liquidity_usd) for a, b in pairs]
    last, hist = logs[-1], logs[:-1]
    z = robust_z(hist, last, c["mad_floor_abs"])
    deviating = z is not None and z <= -c["z_cutoff"] and (1 - math.exp(last)) >= c["min_abs_drop"]   # drops only
    alts = list(BASE_ALTERNATIVES) + ["liquidity migrated to another pool"]
    if deviating:
        pct = math.exp(last) - 1
        return Finding(DET, pool_id, "deviation",
                       deviation_text("pool liquidity", f"{pct:+.1%}", len(hist), z, 100.0, alts, provs(pairs[-1])),
                       alternatives=alts, provenance=provs(pairs[-1]),
                       metrics={"log_change": last, "robust_z": z}, coverage={"snapshots": len(snaps)})
    return Finding(DET, pool_id, "none_observed", f"No pool-liquidity drop observed for {pool_id} over {len(hist)} steps.",
                   metrics={"log_change": last, "robust_z": z}, coverage={"snapshots": len(snaps)})
