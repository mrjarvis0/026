"""A003 detectors (layer: intelligence)."""
from __future__ import annotations

from agents.A003_DeFi_Flow_Intelligence.detectors import drain, flow, stable
from agents.A003_DeFi_Flow_Intelligence.store.db import Store


def run_all(store: Store) -> list:
    """Run every v1 detector over everything in the store. One detector failing never stops the others."""
    out = []
    for proto in store.protocols():
        out += flow.run(store.snapshots(proto))
    for pid in store.pool_ids():
        out.append(drain.run(pid, store.pools(pid)))
    for asset in store.peg_assets():
        out.append(stable.run(asset, store.pegs(asset)))
    for f in out:
        mark_corroboration(f)
    return out


def mark_corroboration(f) -> None:
    """Record how many INDEPENDENT source families back a finding (all DeFiLlama endpoints are one family). A deviation
    resting on one family says so in its own text: one provider's glitch would look identical."""
    fams = {p.family for p in f.provenance if p.family}
    f.coverage["independent_families"] = len(fams)
    if f.status == "deviation" and len(fams) < 2:
        f.text += " Corroboration: single data family, not independently confirmed."
