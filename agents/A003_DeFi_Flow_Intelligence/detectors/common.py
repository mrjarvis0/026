"""Shared finding helpers (layer: intelligence). Deviation-only wording; confidence always withheld."""
from __future__ import annotations

from agents.A003_DeFi_Flow_Intelligence.core.models import Finding, Provenance

BASE_ALTERNATIVES = [
    "adapter or data revision", "looping or incentive-driven TVL", "stale or thin-market price",
    "single-block flash-loan movement",
]


def cannot_determine(det: str, subject: str, reason: str, coverage: dict | None = None) -> Finding:
    return Finding(det, subject, "cannot_be_determined", f"Cannot be determined: {reason}.",
                   coverage=coverage or {})


def deviation_text(metric: str, delta: str, baseline_days: int, z: float, coverage_pct: float,
                   alternatives: list[str], prov: list[Provenance]) -> str:
    src = ", ".join(sorted({f"{p.source_id}@{p.fetched_at}" for p in prov})) or "no provenance"
    return (f"Observed {metric} {delta} vs {baseline_days}d baseline (robust z={z:.1f}, coverage {coverage_pct:.0f}%). "
            f"Not separable from: {'; '.join(alternatives)}. Source: {src}. "
            f"Confidence: withheld (detector not validated).")


DAY = 86400


def daily_steps(snaps, lo: float = 0.8, hi: float = 1.2, flagged_ok: bool = False):
    """Consecutive (prev, cur) pairs about one day apart. Partial-day tails, gaps and flagged rows are
    skipped, never bridged: a skipped step lowers coverage instead of inventing a value."""
    out = []
    for a, b in zip(snaps, snaps[1:]):
        gap = (b.ts - a.ts) / DAY
        if not (lo <= gap <= hi):
            continue
        if not flagged_ok and (getattr(a, "flags", None) or getattr(b, "flags", None)):
            continue
        out.append((a, b))
    return out


def tail_ok(snaps, pairs) -> bool:
    """The scored step must be the latest observation, or the latest complete day followed only by one
    partial-day tail row. A flagged/gapped latest day must NOT silently fall back to an older day."""
    if not pairs:
        return False
    rest = snaps[snaps.index(pairs[-1][1]) + 1:]
    if not rest:
        return True
    return len(rest) == 1 and (rest[0].ts - pairs[-1][1].ts) / DAY < 0.8 and not getattr(rest[0], "flags", None)


def provs(items) -> list[Provenance]:
    return [i.prov for i in items if getattr(i, "prov", None)]
