"""Robust statistics (layer: core). Median/MAD z-score, scale 1.4826, absolute MAD floor."""
from __future__ import annotations

from statistics import median

MAD_SCALE = 1.4826


def robust_z(history: list[float], value: float, mad_floor: float = 0.001) -> float | None:
    """z of `value` against `history` (median/MAD). None if history is empty."""
    if not history:
        return None
    med = median(history)
    mad = max(median(abs(x - med) for x in history) * MAD_SCALE, mad_floor)
    return (value - med) / mad
