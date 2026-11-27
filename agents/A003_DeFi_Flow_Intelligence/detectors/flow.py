"""DET-DEFI-FLOW-01: flow effect net of price (layer: intelligence). Scores F / TVL(t-1), never dTVL."""
from __future__ import annotations

from agents.A003_DeFi_Flow_Intelligence.core import config_loader as cfg
from agents.A003_DeFi_Flow_Intelligence.core.decompose import decompose
from agents.A003_DeFi_Flow_Intelligence.core.models import Finding, ProtocolSnapshot
from agents.A003_DeFi_Flow_Intelligence.core.robust import robust_z
from agents.A003_DeFi_Flow_Intelligence.detectors.common import (
    BASE_ALTERNATIVES, cannot_determine, daily_steps, deviation_text, provs, tail_ok)

DET = "DET-DEFI-FLOW-01"


def run(snaps: list[ProtocolSnapshot], native: frozenset[str] = frozenset(), min_history: int | None = None) -> list[Finding]:
    """One Finding per variant ('raw' always; 'ex_native' when `native` given). Daily-spaced snapshots expected."""
    c = cfg.detector(DET)
    need = min_history if min_history is not None else c["min_history"]["daily_weeks"] * 7
    subject = snaps[0].protocol if snaps else "unknown"
    pairs = daily_steps(snaps)
    total = max(len(snaps) - 1, 1)
    if len(pairs) < max(need, c["min_snapshots_for_delta"]) + 1:
        return [cannot_determine(DET, subject, f"{len(pairs)} usable daily steps of {total}, need > {need}",
                                 {"usable_steps": len(pairs), "total_steps": total})]
    if not tail_ok(snaps, pairs):
        return [cannot_determine(DET, subject, "latest observation is not part of a usable daily step")]
    out = []
    variants = {"raw": frozenset()}
    if native:
        variants["ex_native"] = native
    for name, excl in variants.items():
        steps = [decompose(a, b, excl) for a, b in pairs]
        ratios = [s["flow_ratio"] for s in steps if s["flow_ratio"] is not None]
        if len(ratios) < len(steps) or len(ratios) < 2:
            out.append(cannot_determine(DET, f"{subject}/{name}", "flow ratio undefined (zero prior TVL)"))
            continue
        last, hist = ratios[-1], ratios[:-1][-c["baseline_window"]:]      # trailing window, same as the backtest
        z = robust_z(hist, last, c["mad_floor_abs"])
        cur = steps[-1]
        cov = 100.0 * len(pairs) / total
        revision = abs(cur["dTVL"]) > 0 and abs(cur["identity_error"]) > 1e-6 * max(1.0, abs(cur["dTVL"]))
        deviating = z is not None and abs(z) >= c["z_cutoff"] and abs(last) >= c["min_abs_flow_ratio"]
        if deviating and last >= 0:                # inflow has its own, stricter, separately measured thresholds (none -> never flagged)
            deviating = (c.get("inflow_z_cutoff") is not None and abs(z) >= c["inflow_z_cutoff"]
                         and last >= c.get("inflow_min_abs_flow_ratio", c["min_abs_flow_ratio"]))
        alts = list(BASE_ALTERNATIVES) + (["data revision flagged (identity mismatch)"] if revision else [])
        status = "deviation" if deviating else "none_observed"
        text = (deviation_text(f"net flow/TVL[{name}]", f"{last:+.2%}", len(hist), z or 0.0, cov, alts, provs(pairs[-1]))
                if deviating else f"No flow deviation observed for {subject}/{name} over {len(hist)}d (coverage {cov:.0f}%).")
        out.append(Finding(DET, f"{subject}/{name}", status, text, alternatives=alts, provenance=provs(pairs[-1]),
                           metrics={"flow_ratio": last, "robust_z": z, "price_effect": cur["price_effect"],
                                    "flow_effect": cur["flow_effect"], "cross_term": cur["cross_term"],
                                    "dTVL": cur["dTVL"], "data_revision": revision, "as_of": pairs[-1][1].ts},
                           coverage={"usable_steps": len(pairs), "total_steps": total, "coverage_pct": cov}))
    return out
