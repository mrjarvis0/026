"""Where does a coin trade? Read from the saved market snapshots and watch states; nothing is fetched."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from ..detectors.status_change import status_of

_MEMORY = Path(__file__).resolve().parents[1] / "memory"


def _read(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _asset_of(key: str) -> str:
    return key.split("/")[0].upper()


def where(token: str, memory: Path | None = None) -> dict:
    """{markets: [...], notes: [...], searched: [...]} — "not found" is only true for what was searched."""
    memory, token = memory or _MEMORY, token.upper()
    markets, searched, notes = [], [], []
    for path in sorted((memory / "symbol_snapshots").glob("*.json")):
        exchange, kind = (path.name.removesuffix(".json").split(".") + ["spot"])[:2]
        as_of = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).strftime("%Y-%m-%d %H:%M")
        searched.append(f"{exchange} {kind} as of {as_of}")
        for symbol, market in _read(path).items():
            if "/" in symbol and _asset_of(symbol) == token and (market.get("type") or "spot") == kind:
                markets.append({"exchange": exchange, "kind": kind, "symbol": symbol,
                                "status": status_of(market) or "?"})
    for path in sorted((memory / "state").glob("watch.*.json")):
        _, kind, exchange = path.name.removesuffix(".json").split(".")
        state = _read(path).get("state") or {}
        for key, value in state.items():
            if not isinstance(key, str) or _asset_of(key) != token:
                continue
            if kind == "schedule" and value:
                notes.append(f"{exchange}: {key} scheduled for removal at {value}")
            elif kind == "risk_tag" and value:
                notes.append(f"{exchange}: {key} tagged {', '.join(value)}")
            elif kind == "wallet" and not (value["deposit"] and value["withdraw"]):
                notes.append(f"{exchange}: deposit {'on' if value['deposit'] else 'OFF'}, "
                             f"withdraw {'on' if value['withdraw'] else 'OFF'}")
    return {"markets": markets, "notes": sorted(set(notes)), "searched": searched}
