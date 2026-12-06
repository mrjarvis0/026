"""The warning board: coins that show independent signs of trouble, each sign with its own source.

Signs come in kinds ("families") that do not depend on each other (signs an exchange shows only because it is
itself delisting the coin do not count, see ``build``):
  risk tag            Binance Monitoring, Gate/KuCoin ST
  wallet              deposit or withdrawal switched off
  delisting elsewhere a delisting announced or scheduled that is still ahead (any exchange)
Two exchanges flagging the same kind count once. Nothing here is a score or a forecast: it is a list of facts
that sit together. Whether they precede a Binance delisting is measured over time by ``check`` from the daily
snapshot ``save_daily`` keeps, and until that has run for weeks the board makes no such claim.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from ..detectors.status_change import status_of

_MEMORY = Path(__file__).resolve().parents[1] / "memory"
HISTORY_FILE = _MEMORY / "board_history.jsonl"
MIN_FAMILIES = 2
MAX_COMMON_CLOSURE = 0.10     # a closed wallet is a sign only where fewer than this share of trading coins have one
_HALTED = {"halt", "break", "suspend", "delisted", "untradable", "offline"}
ANNOUNCED_WINDOW = timedelta(days=30)


def _read(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _state(memory: Path, kind: str):
    for path in sorted((memory / "state").glob(f"watch.{kind}.*.json")):
        exchange = path.name.removesuffix(".json").rsplit(".", 1)[1]
        state = (_read(path) or {}).get("state")
        if isinstance(state, dict):
            yield exchange, state


def _base(key: str) -> str:
    return str(key).split("/")[0].upper()


def _time(value):
    try:
        parsed = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def _trading(market: dict) -> bool:
    """A pair that can be traded now: Binance keeps thousands of removed pairs listed as BREAK."""
    state = status_of(market)
    return market.get("active") is not False and not (state and state.lower() in _HALTED)


def _listed(memory: Path) -> dict[str, set[str]]:
    """base -> exchanges where a spot pair is trading now, from the saved market lists."""
    where: dict[str, set[str]] = {}
    for path in sorted((memory / "symbol_snapshots").glob("*.json")):
        if path.name.count(".") > 1:        # swap snapshots
            continue
        data = _read(path)
        if isinstance(data, dict):
            for symbol, market in data.items():
                if (isinstance(market, dict) and (market.get("type") or "spot") == "spot" and "/" in symbol
                        and _trading(market)):
                    where.setdefault(_base(symbol), set()).add(path.stem)
    return where


def wallet_closure_rates(memory: Path, listed: dict[str, set[str]]) -> dict[str, float]:
    """exchange -> share of the coins trading there whose deposit AND withdrawal are both closed."""
    rates = {}
    for exchange, state in _state(memory, "wallet"):
        coins = [v for k, v in state.items() if exchange in listed.get(_base(k), set()) and isinstance(v, dict)]
        if coins:
            rates[exchange] = sum(not c.get("deposit") and not c.get("withdraw") for c in coins) / len(coins)
    return rates


def _signs(memory: Path, now: datetime, listed: dict[str, set[str]]) -> dict[str, dict[str, list[dict]]]:
    signs: dict[str, dict[str, list[dict]]] = {}
    rates = wallet_closure_rates(memory, listed)

    def add(base: str, family: str, exchange: str, detail: str, at: str | None = None) -> None:
        rows = signs.setdefault(base, {}).setdefault(family, [])
        if not any(r["exchange"] == exchange and r["detail"] == detail for r in rows):
            rows.append({"exchange": exchange, "detail": detail, "at": at})

    for exchange, state in _state(memory, "risk_tag"):
        for key, tags in state.items():
            if exchange in listed.get(_base(key), set()):         # a sign about a market that is not trading is stale
                for tag in tags or []:
                    add(_base(key), "risk tag", exchange, str(tag))
    for exchange, state in _state(memory, "wallet"):
        if rates.get(exchange, 1.0) > MAX_COMMON_CLOSURE:
            continue                                              # common there: no information
        for key, status in state.items():
            if (isinstance(status, dict) and exchange in listed.get(_base(key), set())
                    and not status.get("deposit") and not status.get("withdraw")):
                add(_base(key), "wallet", exchange, "deposit and withdraw both closed")
    for exchange, state in _state(memory, "schedule"):
        for key, at in state.items():
            when = _time(at)
            if when and when > now:
                add(_base(key), "delisting elsewhere", exchange, "scheduled", at)
    for path in sorted((memory / "event_log").glob("*.json")):
        for report in _read(path) or []:
            if not isinstance(report, dict) or report.get("event_type") != "DELISTING_ANNOUNCED":
                continue
            when = _time(report.get("effective_at"))
            if when and when + (timedelta() if report.get("effective_time_known") is not False else timedelta(days=1)) > now:
                add(_base(report.get("base") or report.get("symbol", "")), "delisting elsewhere",
                    report.get("exchange", "?"), "announced", report.get("effective_at"))
    return signs


def build(*, memory: Path | None = None, now: datetime | None = None, min_families: int = MIN_FAMILIES,
          listed_on: str | None = None) -> list[dict]:
    """Coins that still trade somewhere and show ``min_families`` independent kinds of sign.

    A closed wallet counts only where both directions are closed and fewer than ``MAX_COMMON_CLOSURE`` of the
    exchange's trading coins are in that state (on Gate about a quarter are, so there it says nothing).

    An exchange that has already announced or scheduled the delisting is *leaving*; its own risk tag and
    closed wallets are consequences of that one decision, not further evidence, so they are dropped. What the
    leaving exchange tells the others is the delisting itself. The warning is for the exchanges that have not
    announced anything (``at_risk_on``)."""
    memory, now = Path(memory or _MEMORY), now or datetime.now(timezone.utc)
    listed = _listed(memory)
    rows = []
    for base, families in _signs(memory, now, listed).items():
        leaving = sorted({s["exchange"] for s in families.get("delisting elsewhere", [])})
        kept = {}
        for family, signs in families.items():
            own = [s for s in signs if family == "delisting elsewhere" or s["exchange"] not in leaving]
            if own:
                kept[family] = own
        where = sorted(listed.get(base, set()))
        at_risk = [e for e in where if e not in leaving]
        if len(kept) < min_families or not at_risk or (listed_on and listed_on not in at_risk):
            continue
        rows.append({"base": base, "n_families": len(kept), "families": kept, "listed_on": where,
                     "leaving": leaving, "at_risk_on": at_risk})
    return sorted(rows, key=lambda r: (-r["n_families"], r["base"]))


def save_daily(*, memory: Path | None = None, now: datetime | None = None, path: Path | None = None) -> bool:
    """Append today's board once per UTC day (what later lets ``check`` test the board against what followed).
    Returns True when a line was written."""
    memory, now = Path(memory or _MEMORY), now or datetime.now(timezone.utc)
    target = Path(path or HISTORY_FILE)
    today = now.date().isoformat()
    try:
        if target.exists() and any(json.loads(line).get("date") == today
                                   for line in target.read_text(encoding="utf-8").splitlines()[-3:] if line.strip()):
            return False
    except (OSError, ValueError):
        pass
    rows = [r for r in build(memory=memory, now=now) if "binance" in r["at_risk_on"]]
    line = {"date": today, "coins": {r["base"]: sorted(r["families"]) for r in rows},
            "listed_binance": sorted(b for b, ex in _listed(memory).items() if "binance" in ex)}
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("a", encoding="utf-8") as out:
        out.write(json.dumps(line) + "\n")
    return True


def check(*, history: Path | None = None, events: list[dict], now: datetime | None = None, horizon_days: int = 30,
          min_days: int = 28, seed: int = 1) -> dict:
    """Of the coins that were on the board on a day, what share had a Binance delisting announced within the
    next ``horizon_days``, compared with the same share for every coin listed on Binance that day. Only days
    whose whole horizon has passed count."""
    now = now or datetime.now(timezone.utc)
    lines = []
    try:
        lines = [json.loads(x) for x in Path(history or HISTORY_FILE).read_text(encoding="utf-8").splitlines() if x.strip()]
    except (OSError, ValueError):
        pass
    announced: dict[str, list[datetime]] = {}
    for e in events:
        if e.get("event_type") == "DELISTING_ANNOUNCED" and e.get("exchange") == "binance":
            when = _time(e.get("announced_at"))
            if when:
                announced.setdefault(str(e.get("base") or e.get("symbol")).upper(), []).append(when)
    usable = [x for x in lines if (d := _time(x["date"] + "T00:00:00+00:00")) and d + timedelta(days=horizon_days) <= now]
    if len(usable) < min_days:
        return {"status": "insufficient", "days_with_history": len(lines), "days_usable": len(usable),
                "why": f"needs {min_days} days whose {horizon_days}-day follow-up has passed; has {len(usable)}"}

    def hit(base: str, day: str) -> bool:
        start = _time(day + "T00:00:00+00:00")
        return any(start <= w <= start + timedelta(days=horizon_days) for w in announced.get(base, []))

    board = [(b, x["date"]) for x in usable for b in x["coins"] if b in set(x.get("listed_binance", []))]
    everyone = [(b, x["date"]) for x in usable for b in x.get("listed_binance", [])]
    hits, base_hits = sum(hit(*c) for c in board), sum(hit(*c) for c in everyone)
    return {"status": "measured", "coin_days": len(board), "hit_coin_days": hits,
            "hit_rate": round(hits / len(board), 4) if board else None,
            "base_rate": round(base_hits / len(everyone), 4) if everyone else None,
            "note": "coin-days overlap (a coin stays on the board for many days) so the effective sample is smaller"}
