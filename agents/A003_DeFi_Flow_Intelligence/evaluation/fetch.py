"""Download + cache real histories for the backtest (public GETs only, throttled by the sensor).

    python -m agents.A003_DeFi_Flow_Intelligence.evaluation.fetch [--controls 60]
"""
from __future__ import annotations

import argparse
import time

from agents.A003_DeFi_Flow_Intelligence.evaluation import dataset as d

SINCE = 1609459200      # 2021-01-01: DeFi era; older events are mostly CEX incidents without per-token data


def targets(n_controls: int) -> list[str]:
    hacks, protos = d.index()
    cats = {p["slug"]: p.get("category") for p in protos if p.get("slug")}
    ev = [e for e in d.labelled_events(hacks, protos) if e["date"] >= SINCE and cats.get(e["slug"]) not in d.EXCLUDE_CATEGORIES]
    ev_slugs = list(dict.fromkeys(e["slug"] for e in ev))
    return ev_slugs + d.controls(protos, n_controls, set(ev_slugs))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--controls", type=int, default=60)
    a = ap.parse_args()
    todo = targets(a.controls)
    print(f"[fetch] {len(todo)} protocols", flush=True)
    ok = skipped = 0
    for i, slug in enumerate(todo, 1):
        t = time.time()
        r = d.series(slug)
        ok += r is not None
        skipped += r is None
        print(f"[fetch] {i}/{len(todo)} {slug}: {'rows=%d' % len(r) if r else 'no per-token flow'} ({time.time()-t:.0f}s)", flush=True)
    print(f"[fetch] done: usable={ok} not_derivable={skipped}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
