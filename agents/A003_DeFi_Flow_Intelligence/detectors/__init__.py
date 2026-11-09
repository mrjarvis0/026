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
    return out
