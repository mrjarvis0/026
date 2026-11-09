"""DET-DEFI-STABLE-05: peg deviation across >=2 independent venues (layer: intelligence)."""
from __future__ import annotations

from agents.A003_DeFi_Flow_Intelligence.core import config_loader as cfg
from agents.A003_DeFi_Flow_Intelligence.core.models import Finding, PegObservation
from agents.A003_DeFi_Flow_Intelligence.detectors.common import cannot_determine, provs

DET = "DET-DEFI-STABLE-05"
ALTS = ["thin or stale venue price", "single-venue quote error", "pool composition imbalance not observed here"]


def bps(price: float) -> float:
    return (price - 1.0) * 10_000


def run(asset: str, obs: list[PegObservation]) -> Finding:
    c = cfg.detector(DET)
    by_ts: dict[int, dict[str, float]] = {}
    for o in obs:
        by_ts.setdefault(o.ts, {})[o.venue] = o.price
    ts_ok = sorted(t for t, v in by_ts.items() if len(v) >= 2)   # need >=2 venues at the same instant
    if not ts_ok:
        return cannot_determine(DET, asset, "fewer than 2 independent venues observed at any instant")
    flagged = [t for t in ts_ok if all(abs(bps(p)) >= c["peg_bps_alert"] for p in by_ts[t].values())
               and len({p > 1 for p in by_ts[t].values()}) == 1]   # every venue off-peg, same side
    if not flagged:
        return Finding(DET, asset, "none_observed",
                       f"No joint peg deviation >= {c['peg_bps_alert']} bps across venues for {asset} ({len(ts_ok)} paired observations).",
                       coverage={"paired_observations": len(ts_ok)})
    last = flagged[-1]
    run_start = last
    for t in reversed(ts_ok):                                # consecutive flagged observations ending at `last`
        if t in flagged and t <= run_start:
            run_start = t
        elif t < run_start:
            break
    dur_min = (last - run_start) / 60
    worst = max(by_ts[last].values(), key=lambda p: abs(bps(p)))
    sel = [o for o in obs if o.ts == last]
    status = "deviation" if dur_min >= c["min_duration_min"] else "none_observed"
    text = (f"Observed {asset} at {bps(worst):+.0f} bps from 1.00 on {len(by_ts[last])} venues for {dur_min:.0f} min "
            f"(threshold {c['peg_bps_alert']} bps / {c['min_duration_min']} min). Not separable from: {'; '.join(ALTS)}. "
            f"Confidence: withheld (detector not validated).") if status == "deviation" else \
           f"{asset} off-peg by {bps(worst):+.0f} bps for {dur_min:.0f} min, below the duration threshold."
    return Finding(DET, asset, status, text, alternatives=ALTS, provenance=provs(sel),
                   metrics={"worst_bps": bps(worst), "duration_min": dur_min, "venues": sorted(by_ts[last])},
                   coverage={"paired_observations": len(ts_ok)})
