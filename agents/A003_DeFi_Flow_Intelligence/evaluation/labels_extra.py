"""Independent incident labels from DeFiHackLabs (Apache-2.0) -> a validation set DeFiLlama /hacks did not make (layer: evaluation).

Why: calibrating and testing on one provider's labels hides shared blind spots. These events come from a different
curator (public PoCs), so FLOW-01's frozen thresholds are checked on them WITHOUT any re-tuning.
Mapping is deliberately conservative: an incident counts only if its name equals a DeFiLlama protocol name/slug
after normalisation (no fuzzy matching: a wrong mapping would fabricate a label).

    python -m agents.A003_DeFi_Flow_Intelligence.evaluation.labels_extra
"""
from __future__ import annotations

import re
from datetime import datetime, timezone

from agents.A003_DeFi_Flow_Intelligence.core import config_loader as cfg
from agents.A003_DeFi_Flow_Intelligence.evaluation import backtest as b
from agents.A003_DeFi_Flow_Intelligence.evaluation import dataset as d
from agents.A003_DeFi_Flow_Intelligence.sensors import defillama

HEAD = re.compile(r"^### (\d{8}) ([^\s]+)", re.M)
LOST = re.compile(r"^### Lost:(.*)$", re.M | re.I)
NUM = re.compile(r"(\d[\d.,]*)\s*([KMB]?)(?![A-Za-z])", re.I)
MULT = {"": 1, "K": 1e3, "M": 1e6, "B": 1e9}
NON_USD = re.compile(r"(?<![a-z])(w?eth|w?bnb|w?btc|matic|avax|sol|ftm|trx|cro|arb|near|eur)(?![a-z])", re.I)  # digit-adjacent ok: "3BNB"


def usd(line: str) -> float | None:
    """USD amount from a free-text 'Lost:' line, or None. Native-coin amounts (ETH, BNB...) are NOT converted: unknown price."""
    if NON_USD.search(line):
        return None
    m = NUM.search(line)
    if not m:
        return None
    num = m.group(1)
    num = num.replace(",", ".") if re.fullmatch(r"\d+,\d{1,2}", num) else num.replace(",", "")
    try:
        return float(num) * MULT[m.group(2).upper()]
    except ValueError:
        return None


def norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


SUFFIX = re.compile(r"(protocol|finance|dao|network|exchange|swap|labs|v\d)$")


def core(s: str) -> str:
    """norm() minus one generic suffix ('OnyxProtocol' ~ 'Onyx'): exact after that, never fuzzy."""
    return SUFFIX.sub("", norm(s)) or norm(s)


def parse(md: str) -> list[dict]:
    """[{date(ts), name, loss_usd|None}] from one README. Blocks without a parsable '$' loss get loss None."""
    heads = list(HEAD.finditer(md))
    out = []
    for i, h in enumerate(heads):
        block = md[h.end(): heads[i + 1].start() if i + 1 < len(heads) else len(md)]
        m = LOST.search(block)
        loss = usd(m.group(1)) if m else None
        ts = int(datetime.strptime(h.group(1), "%Y%m%d").replace(tzinfo=timezone.utc).timestamp())
        out.append({"date": ts, "name": h.group(2), "loss_usd": loss})
    return out


def load(refresh: bool = False) -> list[dict]:
    got = None if refresh else d._load("defihacklabs.json")
    if got is None:
        got = []
        for year in (None, 2025, 2024, 2023, 2022, 2021):
            _, md, _ = defillama.defihacklabs_readme(year)
            got += parse(md)
        d._save("defihacklabs.json", got)
    return got


def map_events(incidents: list[dict], protos: list[dict], min_usd: float = d.MIN_HACK_USD) -> list[dict]:
    idx: dict[str, str] = {}
    for p in protos:
        if p.get("slug") and p.get("category") not in d.EXCLUDE_CATEGORIES:
            for k in (p.get("name") or "", p["slug"]):
                idx.setdefault(norm(k), p["slug"])
                if len(core(k)) >= 5:                       # short generic names ('New', 'Team') are too ambiguous to map
                    idx.setdefault(core(k), p["slug"])
    out, seen = [], set()
    for i in incidents:
        slug = idx.get(norm(i["name"])) or (idx.get(core(i["name"])) if len(core(i["name"])) >= 5 else None)
        if slug and i["loss_usd"] and i["loss_usd"] >= min_usd and (slug, i["date"]) not in seen:
            seen.add((slug, i["date"]))
            out.append({"slug": slug, "date": i["date"], "amount": i["loss_usd"], "name": i["name"]})
    return sorted(out, key=lambda e: e["date"])


def validate(fetch: bool = True) -> dict:
    """Frozen FLOW-01 thresholds on events DeFiLlama /hacks does not list (same slug within +-3 days = known)."""
    c = cfg.detector("DET-DEFI-FLOW-01")
    hacks, protos = d.index()
    mapped = map_events(load(), protos)
    known = {(e["slug"], e["date"]) for e in d.labelled_events(hacks, protos)}
    known_slugs = {}
    for s, t in known:
        known_slugs.setdefault(s, []).append(t)
    fresh = [e for e in mapped if not any(abs(e["date"] - t) <= 3 * b.DAY for t in known_slugs.get(e["slug"], []))]
    hit = n = 0
    detail = []
    for e in fresh:
        rows = d.series(e["slug"]) if fetch else d._load(f"series_{e['slug']}.json")
        if not rows:
            continue
        sc = [x for x in b.scored_days(rows, 90, 56, c.get("mad_floor_abs", 0.001)) if e["date"] - b.DAY <= x[0] <= e["date"] + 3 * b.DAY]
        if not sc:
            continue
        n += 1
        ok = any(z is not None and abs(z) >= c["z_cutoff"] and r <= -c["min_abs_flow_ratio"] for _, z, r, _ in sc)
        hit += ok
        detail.append((e["name"], d.day_utc(e["date"]), round(e["amount"] / 1e6, 1), ok))
    lo, hi = b.wilson(hit, n)
    return {"incidents_parsed": len(load()), "mapped_to_protocols": len(mapped), "also_in_defillama_hacks": len(mapped) - len(fresh),
            "independent_new": len(fresh), "evaluable": n, "detected": hit, "recall_ci95": [round(lo, 3), round(hi, 3)], "detail": detail}


if __name__ == "__main__":
    import json
    print(json.dumps(validate(), indent=1, default=str))
