"""Turn ``config/watch.yaml`` into named sources. Names are stable: they are state files and health keys."""
from __future__ import annotations

from . import config_loader as cfg

KINDS = ("announcement_delisting", "announcement_listing", "schedule", "listing_schedule", "risk_tag", "wallet",
         "maintenance", "golden")


def sources() -> list[tuple[str, str, str]]:
    """[(name, kind, exchange)]"""
    configured = {**cfg.watch_cfg(), "golden": list(cfg.golden_cfg())}
    return [(f"watch.{kind}.{exchange}", kind, exchange) for kind in KINDS for exchange in configured.get(kind) or []]
