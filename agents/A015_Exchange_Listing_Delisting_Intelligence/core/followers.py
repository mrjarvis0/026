"""Does one exchange's delisting notice tend to come before another's? Measured from past announcements.

Only assets that BOTH exchanges delisted are compared (who went first, and by how many days). That avoids a
question the data cannot answer: whether the other exchange even listed the coin. Whole-asset notices only; a
single pair being removed is not the asset leaving.
"""
from __future__ import annotations

from datetime import datetime
from itertools import permutations
from statistics import median

from ..tools.text_feeds import announcements as feeds

MIN_SHARED = 10
FOLLOW_WINDOW_DAYS = 30        # "followed" means within this many days; months apart is a separate decision


def _time(value) -> datetime | None:
    try:
        return datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return None


def first_announced(items: list[dict]) -> dict[str, dict[str, datetime]]:
    """exchange -> asset -> time of its earliest whole-asset delisting notice."""
    first: dict[str, dict[str, datetime]] = {}
    for item in items:
        when = _time(item.get("announced_at"))
        if when is None:
            continue
        for token in feeds.parse(item["title"], item.get("body", ""))["tokens"]:
            seen = first.setdefault(item["exchange"], {})
            if token not in seen or when < seen[token]:
                seen[token] = when
    return {ex: assets for ex, assets in first.items() if assets}


def pair_table(first: dict[str, dict[str, datetime]]) -> list[dict]:
    rows = []
    for a, b in permutations(sorted(first), 2):
        shared = set(first[a]) & set(first[b])
        lags = {asset: (first[b][asset] - first[a][asset]).total_seconds() / 86400 for asset in shared}
        a_first = [x for x in lags.values() if x > 0.5]
        b_first = [-x for x in lags.values() if x < -0.5]
        rows.append({
            "a": a, "b": b, "assets_a": len(first[a]), "assets_b": len(first[b]), "both": len(shared),
            "a_first": len(a_first), "b_first": len(b_first), "same_day": len(shared) - len(a_first) - len(b_first),
            "a_first_within_window": sum(x <= FOLLOW_WINDOW_DAYS for x in a_first),
            "b_first_within_window": sum(x <= FOLLOW_WINDOW_DAYS for x in b_first),
            "median_lag_when_a_first": round(median(a_first)) if a_first else None,
            "median_lag_when_b_first": round(median(b_first)) if b_first else None,
            "sufficient": len(shared) >= MIN_SHARED})
    return rows
