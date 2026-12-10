"""Fusion: everything the agents published about one asset -> one assessment. Pure: no I/O, no clock.

Rules (AGENTS.md section 4, design 2026-12-10): confidence is never averaged; conflicts are recorded with both
sides; every statement keeps its own event id; a stale source is a named gap; and the result can only
RESTRICT (``new_entries: hold``) - unknown is not permission.
"""
from __future__ import annotations

from datetime import datetime, timedelta

# which health record proves each agent is alive, and how old its last success may be
HEALTH = {"A005": "A005:feed", "A002": "A002:news", "A015": "A015:binance", "A003": "A003:store",
          "A001": "A001:chain", "T03": "T03:trend"}
HEALTH_MAX_AGE = {"A005": timedelta(minutes=10)}
DEFAULT_MAX_AGE = timedelta(hours=1)         # relays run every 5 minutes
WINDOW = {"a005": timedelta(hours=24), "a002": timedelta(hours=24), "a015": timedelta(days=7),
          "a003": timedelta(hours=48), "a001": timedelta(hours=6)}
REGIME_RULE, SECOND_RULE = "SMA50", "MOM28"  # SMA50 decides; research/trend passed both
REGIME_MAX_AGE = timedelta(days=3)
PER_AGENT = 5


def _when(text: str) -> datetime:
    return datetime.fromisoformat(text)


def _about(event: dict, asset: str) -> bool:
    prefix, data = event["type"].split(".")[0], event.get("data") or {}
    if prefix == "a002":
        return data.get("asset") == asset
    if prefix in ("a005", "a015"):
        parts = str(event.get("subject", "")).split(":")
        return len(parts) > 2 and parts[2] == f"{asset}/USDT"
    if prefix == "a001":
        return asset == "ETH" and data.get("chain") == "ethereum"
    return prefix == "a003"                  # DeFi stress is market-wide


def _summary(event: dict) -> str:
    prefix, data = event["type"].split(".")[0], event.get("data") or {}
    if prefix == "a002":
        return f"{data.get('category')} ({data.get('source_count')} source(s)): {str(data.get('claim'))[:100]}"
    if prefix == "a001":
        return (f"{data.get('entity')}: net {data.get('net_native', 0):+.0f} ETH on the exchange "
                f"({data.get('inflow_count')} in / {data.get('outflow_count')} out)")
    if prefix == "a003":
        return str(data.get("finding"))[:120]
    return f"{event['type'].split('.')[-1]} {event.get('subject')}"


def _statement(event: dict, at: datetime, now: datetime, summary: str) -> dict:
    return {"event_id": event["event_id"], "type": event["type"], "summary": summary,
            "age_h": round((now - at).total_seconds() / 3600, 1),
            "maturity": (event.get("detector") or {}).get("maturity")}


def fuse(asset: str, events: list[dict], flags: dict, health: dict, now: datetime) -> dict:
    said: dict[str, list[tuple[datetime, dict]]] = {}
    rules: dict[str, dict] = {}              # rule -> its newest verdict event
    gaps: list[str] = []
    for event in events:
        try:
            prefix = event["type"].split(".")[0]
            if prefix == "t03" and asset == "BTC":      # the trend rules are computed on BTC
                data = event["data"]
                day, rule = data["day"], data["rule"]
                _when(day)
                if rule not in rules or day > rules[rule]["data"]["day"]:
                    rules[rule] = event
            elif prefix in WINDOW and _about(event, asset):
                data = event.get("data") or {}
                at = _when(data["hour_start"] if prefix == "a001" else event["observed_at"])
                if now - at <= WINDOW[prefix]:
                    said.setdefault(event["source"], []).append((at, _statement(event, at, now, _summary(event))))
        except (KeyError, ValueError, TypeError, AttributeError):
            gaps.append(f"unreadable event {event.get('event_id')} ({event.get('type')})")

    fresh = {r: e for r, e in rules.items() if e["data"]["day"] >= (now - REGIME_MAX_AGE).date().isoformat()}
    for rule, event in fresh.items():
        data = event["data"]
        text = f"{rule}: {'long' if data['long'] else 'cash'} (day {data['day']})"
        at = _when(event["observed_at"])
        said.setdefault("T03", []).append((at, _statement(event, at, now, text)))

    main = fresh.get(REGIME_RULE)
    regime = "unknown" if main is None else ("up" if main["data"]["long"] else "down")
    conflicts = []
    other = fresh.get(SECOND_RULE)
    if main is not None and other is not None and main["data"]["long"] != other["data"]["long"]:
        conflicts.append({"between": [f"T03:{REGIME_RULE}", f"T03:{SECOND_RULE}"],
                          "event_ids": [main["event_id"], other["event_id"]],
                          "detail": f"{REGIME_RULE} says {'long' if main['data']['long'] else 'cash'}, "
                                    f"{SECOND_RULE} says {'long' if other['data']['long'] else 'cash'}"})

    flag = flags.get(f"market:binance:{asset}/USDT")
    vetoes = [] if flag is None else [{"by": "pause_flag", "reason": flag.get("reason"), "event_id": flag.get("event_id")}]

    reasons = [f"veto: {v['reason']}" for v in vetoes]
    if regime == "unknown":
        reasons.append(f"trend unknown: no fresh {REGIME_RULE} verdict")
    elif regime == "down":
        reasons.append(f"trend rule {REGIME_RULE} says cash")
    decision = "hold" if reasons else "allow"
    reasons = reasons or ["trend up and no veto"]

    for agent, source in HEALTH.items():
        row = health.get(source)
        limit = HEALTH_MAX_AGE.get(agent, DEFAULT_MAX_AGE)
        if not row or not row.get("ok") or not row.get("last_ok_at") or now - _when(row["last_ok_at"]) > limit:
            gaps.append(f"{agent}: no fresh data ({source})")
    if asset == "BTC":
        gaps.append("A001: no Bitcoin chain data (it reads Ethereum)")

    says = {agent: [s for _, s in sorted(items, key=lambda x: x[0], reverse=True)[:PER_AGENT]]
            for agent, items in sorted(said.items())}
    return {"asset": asset, "as_of": now.isoformat(), "regime": regime, "new_entries": decision, "reasons": reasons,
            "vetoes": vetoes, "conflicts": conflicts, "says": says, "gaps": gaps,
            "confidence": None}                  # nothing here has a measured error rate
