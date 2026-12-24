"""What the rule book says about one coin now, and what each rule is allowed to do with that.

Three sources, read here and nowhere else:
- docs/rules/*.md: the wording. A rule's id, name and text come from its heading ("## S01 · name").
- rules_price.py, rules_math.py: the code. A rule without code says why in config/rules/rules.json ("not_coded").
- research/rules/results.json: the exam. A rule may only suggest a trade where it passed. No file can be edited to give
  that right by hand: `may_trade` reads the exam's numbers themselves, not a flag.

Reads public candles that the caller already has. No key, no network, no order, no advice.
"""
from __future__ import annotations

import json
import re
import warnings
from functools import lru_cache
from pathlib import Path

import numpy as np

from . import rules_math, rules_price  # noqa: F401  (importing them fills RULES)
from .series import RULES, Series

ROOT = Path(__file__).resolve().parents[3]
FRESH = 3        # an event is news for this many candles
MIN_CANDLES = 60
HEAD = re.compile(r"^## ([A-Z]\d\d) · (.+)$", re.M)


@lru_cache(maxsize=2)
def catalog(root: Path = ROOT) -> dict:
    """{id: {"name", "text", "file", "group"}} from the rule files, in the order of the book."""
    out = {}
    for path in sorted((root / "docs" / "rules").glob("[0-9][0-9]-*.md")):
        text = path.read_text(encoding="utf-8")
        group = re.sub(r"^\d+ · ", "", text.splitlines()[0].lstrip("# ")).split(" (")[0]
        parts = HEAD.split(text)
        for rid, name, body in zip(parts[1::3], parts[2::3], parts[3::3]):
            if rid in out:
                raise ValueError(f"rule {rid} is written twice ({out[rid]['file']} and {path.name})")
            out[rid] = {"name": name.strip(), "text": body.split("\n---")[0].strip(), "file": path.name, "group": group}
    return out


@lru_cache(maxsize=2)
def not_coded(root: Path = ROOT) -> dict:
    """{id: [role, why]} for the rules no function speaks for."""
    return json.loads((root / "config" / "rules" / "rules.json").read_text(encoding="utf-8"))["not_coded"]


@lru_cache(maxsize=2)
def exam(root: Path = ROOT) -> dict:
    """{timeframe: {id: numbers}}; empty when the exam has not been run."""
    try:
        return json.loads((root / "research" / "rules" / "results.json").read_text(encoding="utf-8"))["results"]
    except (OSError, ValueError, KeyError):
        return {}


def passed(numbers: dict | None) -> bool:
    """The pass rule of research/rules/PREREGISTRATION.md, worked out again from the numbers."""
    if not numbers:
        return False
    first, second = numbers.get("first") or {}, numbers.get("second") or {}
    try:
        return bool(first["p_all"] < .05 and first["net"] > 0 and first["edge_lo"] > 0 and second["net_lo"] > 0 and second["edge_lo"] > 0)
    except (KeyError, TypeError):
        return False


def may_trade(rid: str, tf: str, root: Path = ROOT) -> bool:
    """True only for a coded rule that passed the exam on this timeframe. Even then: paper only, and only as a suggestion."""
    return rid in RULES and passed(exam(root).get(tf, {}).get(rid))


def verdict(rid: str, tf: str, root: Path = ROOT) -> str:
    """passed | loses | no edge | too few | not tested"""
    x = exam(root).get(tf, {}).get(rid)
    if not x:
        return "not tested"
    if passed(x):
        return "passed"
    if x["n"] < 200:
        return "too few"
    return "loses" if x["net_hi"] < 0 else "no edge"


def speak(s: Series) -> dict:
    """{id: array} of every rule that has the data it needs. A rule that fails is left out, never guessed."""
    out = {}
    with warnings.catch_warnings(), np.errstate(all="ignore"):
        warnings.simplefilter("ignore")
        for rid, r in RULES.items():
            if all(s.has(k) for k in r.needs):
                try:
                    out[rid] = r.fn(s)
                except (ValueError, IndexError, ZeroDivisionError):  # e.g. a coin listed a week ago: too short for this rule
                    continue
    return out


def reading(candles, tf: str, btc=None, funding=None, root: Path = ROOT) -> dict:
    """The rules on finished candles, now: {"rules": [{id, name, group, kind, side, ago, verdict}], "count": {...}}."""
    if len(candles) < MIN_CANDLES:
        raise ValueError(f"only {len(candles)} finished candles; the rules need {MIN_CANDLES}")
    s = Series(candles, btc=btc, funding=funding)
    names, rows = catalog(root), []
    for rid, a in speak(s).items():
        kind = RULES[rid].kind
        if kind == "event":
            hit = np.flatnonzero(a[-FRESH:])
            now, ago = (int(a[-FRESH:][hit[-1]]), FRESH - 1 - int(hit[-1])) if len(hit) else (0, None)
        else:
            now, ago = int(a[-1]), 0 if a[-1] else None
        info = names.get(rid, {"name": rid, "group": ""})
        rows.append({"id": rid, "name": info["name"], "group": info["group"], "kind": kind, "side": now, "ago": ago,
                     "verdict": verdict(rid, tf, root) if kind != "note" else "note"})
    sided = [r for r in rows if r["kind"] != "note" and r["side"]]
    return {"rules": rows, "count": {"up": sum(r["side"] == 1 for r in sided), "down": sum(r["side"] == -1 for r in sided),
                                     "asked": len(rows), "book": len(names), "coded": len(RULES),
                                     "passed": sum(r["verdict"] == "passed" for r in sided)}}
