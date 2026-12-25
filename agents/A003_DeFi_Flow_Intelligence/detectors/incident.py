"""DET-DEFI-INCIDENT-06: a hack newly reported by a public list (layer: intelligence). It repeats a report, it does not detect one."""
from __future__ import annotations

from agents.A003_DeFi_Flow_Intelligence.core import config_loader as cfg
from agents.A003_DeFi_Flow_Intelligence.core.models import Finding, Provenance
from agents.A003_DeFi_Flow_Intelligence.store.db import Store

DET = "DET-DEFI-INCIDENT-06"
DAY = 86400
ALTS = ["a wrong or later corrected report", "a loss figure that includes frozen or returned funds", "another project of the same name"]
SOURCES = {"slowmist": ("D146", "https://hacked.slowmist.io/"), "defillama": ("D007", "https://api.llama.fi/hacks")}


def _money(x: float) -> str:
    return f"${x / 1e6:.1f}M" if x >= 1e6 else f"${x / 1e3:.0f}k"


def run(store: Store, now: int) -> list[Finding]:
    c, out = cfg.detector(DET), []
    for i in store.incidents(now - 60 * DAY):
        first = i["sources"][0]
        usd = i["usd_by_source"].get(first) or next(iter(i["usd_by_source"].values()), None)
        if not i["news"] or now - i["first_seen"] > c["report_days"] * DAY or not (i["coin"] or (usd or 0) >= c["min_usd"]):
            continue
        late = (i["first_seen"] - i["alert_ms"] / 1000) / 3600 if i["alert_ms"] else None
        other = "; ".join(f"{s} says {_money(v)}" for s, v in i["usd_by_source"].items() if v != usd)
        text = (f"Reported hack of {i['name']} on {i['day']}: loss {_money(usd) if usd else 'not stated'}"
                f"{f' ({other})' if other else ''}{', ' + i['method'] if i['method'] else ''}. "
                f"Coin on Binance: {i['coin'] or 'none found by name'}. "
                f"Seen here {f'{late:.1f} h after the alert' if late is not None and late >= 0 else 'at an unknown distance from the event'}. "
                f"A report by a third party ({', '.join(i['sources'])}), not checked on chain. Confidence: withheld.")
        out.append(Finding(DET, f"{i['key']}:{i['day']}", "reported", text, alternatives=ALTS,
                           metrics={"name": i["name"], "usd": usd, "usd_by_source": i["usd_by_source"], "coin": i["coin"],
                                    "bridge": i["bridge"], "alert_ms": i["alert_ms"], "first_seen": i["first_seen"],
                                    "hours_after_alert": None if late is None else round(late, 2)},
                           coverage={"lists": i["sources"]},
                           provenance=[Provenance(*SOURCES[s], at, h, s) for s, at, h in i["prov"]]))
    return out
