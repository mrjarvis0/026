"""Paper tracker for the daily trend rules that passed research/trend (2026-12-08). No orders, no keys.

    python scripts/trend_paper.py

Once per closed day each rule is long or in cash on its own 1000 paper wallet; every switch is written to
a diary with its reason. HOLD runs beside them: a rule that cannot beat it has taught us something too.
Positions are meant to last weeks, so they are kept while the app is closed.
"""
from __future__ import annotations

import copy
import json
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

START, COST = 1000.0, 0.0015      # 0.10 % fee + 0.05 % slippage per side, as in the study
URL = "https://data-api.binance.vision/api/v3/klines?symbol={symbol}USDT&interval=1d&limit=60"
SYMBOLS = ("BTC", "ETH", "SOL")   # each coin is judged on its own prices, with its own wallets
DATA = Path(__file__).resolve().parent.parent / "data" / "trend_paper"
RULES = {   # name -> (want to be long?, short reason either way)
    "SMA50": (lambda c: c[-1] > sum(c[-50:]) / 50, "close {side} its 50-day average"),
    "MOM28": (lambda c: c[-1] > c[-29], "close {side} the close 28 days ago"),
    "HOLD": (lambda c: True, "always holds"),
}


def equity(wallet: dict, price: float) -> float:
    return wallet["cash"] + wallet["qty"] * price * (1 - COST)


def step(state: dict, closes: list[float], price: float, day: str, asset: str = "BTC") -> tuple[dict, list[dict]]:
    """One decision per day for one coin, from CLOSED daily bars, filled at the price seen now. Pure."""
    if len(closes) < 50:
        return state, []
    state, events = copy.deepcopy(state), []
    for name, (rule, reason) in RULES.items():
        key = f"{asset}:{name}"
        if name in state:            # written before the coins were split: those wallets were Bitcoin's
            state[key] = state.pop(name)
        wallet = state.setdefault(key, {"cash": START, "qty": 0.0, "paid": 0.0, "day": ""})
        if wallet["day"] >= day:
            if "want" not in wallet and wallet["day"] == day:    # decided by older code: record the verdict only
                wallet["want"], wallet["price"] = rule(closes), price
            continue
        wallet["day"] = day
        want, held = rule(closes), wallet["qty"] > 0
        wallet["want"], wallet["price"] = want, price      # the day's verdict, for the bus relay
        if want == held:
            continue
        event = {"day": day, "asset": asset, "rule": name, "price": price,
                 "why": reason.format(side="above" if want else "below")}
        if want:
            wallet["paid"] = wallet["cash"]
            wallet["qty"] = wallet["cash"] / (price * (1 + COST))
            wallet["cash"] = 0.0
            event["action"] = "buy"
        else:
            wallet["cash"] += wallet["qty"] * price * (1 - COST)
            wallet["qty"] = 0.0
            event.update(action="sell", result=round(wallet["cash"] - wallet["paid"], 2))
        events.append(event)
    return state, events


def fetch_klines(symbol: str) -> list:
    with urllib.request.urlopen(URL.format(symbol=symbol), timeout=30) as response:
        return json.load(response)


def run(folder: Path = DATA, fetch=fetch_klines, symbols=SYMBOLS) -> dict:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "state.json"
    state = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    marks, events = {}, []
    for symbol in symbols:
        try:
            rows = fetch(symbol)
            closed, price = rows[:-1], float(rows[-1][4])   # the last bar is still forming
            day = datetime.fromtimestamp(closed[-1][0] / 1000, timezone.utc).date().isoformat()
            state, new = step(state, [float(r[4]) for r in closed], price, day, symbol)
        except Exception as exc:     # one coin's feed must not stop the others
            print(f"[trend-paper] {symbol}: no decision ({type(exc).__name__}: {exc})")
            continue
        marks[symbol], events = price, events + new
    if events:
        with open(folder / "diary.jsonl", "a", encoding="utf-8") as diary:
            diary.writelines(json.dumps(e) + "\n" for e in events)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(state), encoding="utf-8")
    tmp.replace(path)
    return {key: {"equity": round(equity(w, marks[key.split(":")[0]]), 2), "in_market": w["qty"] > 0}
            for key, w in state.items() if key.split(":")[0] in marks}


if __name__ == "__main__":
    summary = run(Path(sys.argv[1]) if len(sys.argv) > 1 else DATA)
    for name, row in sorted(summary.items()):
        print(f"[trend-paper] {name:<12} equity {row['equity']:>8.2f}  {'in market' if row['in_market'] else 'in cash'}")
