"""Run the configured watch sources: bind each name to its fetcher, detector and safety rules."""
from __future__ import annotations

import time
from datetime import datetime, timezone
from functools import partial

from ..core import annotation, canary, outcomes, watch_plan, watcher
from ..core import config_loader as cfg
from ..detectors import signals
from .sources import exchange_state
from .text_feeds import announcements as feeds

_STATE = {"schedule": exchange_state.schedules, "risk_tag": exchange_state.risk_tags,
          "wallet": exchange_state.wallets, "listing_schedule": exchange_state.listing_schedules,
          "maintenance": exchange_state.maintenance}


def _announcement_state(exchange: str, kind: str) -> dict:
    return {item["id"]: item for item in feeds.fetch(exchange, kind)}


def check_golden(exchange: str, golden: dict) -> dict:
    """Read a known article and compare what the parser finds with what was checked by hand. The title of a
    golden article names no coin, so everything must come from the page itself."""
    result = {"exchange": exchange, "ok": False, "error": None, "baseline": False, "reports": [],
              "observed_at": datetime.now(timezone.utc).isoformat(), "spot_markets": 1}
    try:
        named = feeds.parse(golden["title"])
        if named["tokens"] or named["pairs"]:
            raise ValueError("a golden title must not name coins (the page is what is being tested)")
        full = feeds.with_body({"exchange": exchange, "kind": "delisting", "title": golden["title"], "body": "",
                                "url": golden["url"], "code": None})
        parsed = feeds.parse(full["title"], full.get("body", ""))
        wrong = [f"{key} {parsed[key]}" for key in ("tokens", "pairs", "effective_at")
                 if key in golden and (sorted(parsed[key]) if key != "effective_at" else parsed[key])
                 != (sorted(golden[key]) if key != "effective_at" else golden[key])]
        if wrong:
            result["error"] = f"golden article for {exchange} no longer parses as checked: " + "; ".join(wrong)
        else:
            result["ok"] = True
    except Exception as exc:  # noqa: BLE001 - a page that cannot be read is a failure to report
        result["error"] = f"golden article for {exchange} unreadable: {type(exc).__name__}: {exc}"
    return result


def run_one(name: str, kind: str, exchange: str) -> dict:
    if kind == "golden":
        return check_golden(exchange, cfg.golden_cfg()[exchange])
    if kind.startswith("announcement_"):
        unread: list[str] = []   # spot notices we could not take a coin or pair from: counted, never silent
        found: list[bool] = []   # the same, per notice, for the layout watchdog

        def enrich(item: dict) -> dict:
            if item.get("exchange") == "binance":
                time.sleep(feeds.PACE_S)        # a first read opens ~20 articles; unpaced that is a 429
            try:
                full = feeds.with_body(item)
            except Exception:
                unread.append(item["title"])
                raise
            parsed = feeds.parse(full["title"], full.get("body", ""))
            found.append(bool(parsed["tokens"] or parsed["pairs"]))
            if not found[-1]:
                unread.append(full["title"])
            return full

        # the page rotates: no shrink guard, and ids that scrolled off are remembered
        measured = outcomes.load()      # A015's own numbers, read once per run
        result = watcher.run_source(name, exchange, partial(_announcement_state, exchange, kind.split("_", 1)[1]),
                                    partial(signals.announcements, enrich=enrich,
                                            evidence=lambda ev, ex: annotation.context_for(ev, ex, measured)),
                                    guard=False, keep_old=True)
        alarm = canary.record(name, found) if result["ok"] else None
        if alarm:
            result = {**result, "ok": False, "error": alarm}
        return {**result, "unread": len(unread)}
    sparse = kind == "maintenance"      # usually empty, and shrinks when a window ends
    return watcher.run_source(name, exchange, partial(_STATE[kind], exchange), signals.DETECTORS[kind],
                              guard=not sparse, allow_empty=sparse)


ANNOUNCEMENT_KINDS = ("announcement_delisting", "announcement_listing")


def run_all(only_kind: str | None = None, kinds: tuple | None = None, skip: tuple | None = None) -> dict[str, dict]:
    """``kinds``: only these groups; ``skip``: all but these (the fast check owns the announcements)."""
    results = {}
    for name, kind, exchange in watch_plan.sources():
        if only_kind in (None, kind) and (kinds is None or kind in kinds) and kind not in (skip or ()):
            started = time.monotonic()
            results[name] = {**run_one(name, kind, exchange), "took_s": round(time.monotonic() - started, 1)}
    return results
