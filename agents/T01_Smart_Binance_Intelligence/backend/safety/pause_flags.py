"""Read the platform's entry pause flags (``data/risk/pause_flags.json``).

A flag means "do not open a NEW entry on this Binance market". It can only restrict: exits, stops, sizing
and every real-trading gate are untouched. A missing or unreadable file means no flags, which is exactly
how T01 behaved before. Stdlib only; T01 imports nothing from the platform.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from backend import config


def reason(symbol: str) -> str | None:
    """Why entries on ``symbol`` (e.g. "BTC/USDT") are paused, or None."""
    if not config.PAUSE_FLAGS_ENABLED:
        return None
    try:
        data = json.loads(Path(config.PAUSE_FLAGS_PATH).read_text(encoding="utf-8"))
        flag = data["flags"][f"market:binance:{symbol}"]
        why = str(flag.get("reason") or "paused")
        expires_at = flag.get("expires_at")
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None
    if expires_at:
        try:
            if datetime.fromisoformat(expires_at) <= datetime.now(timezone.utc):
                return None
        except (ValueError, TypeError):
            pass    # a flag we cannot date stays on: it only blocks entries
    return why
