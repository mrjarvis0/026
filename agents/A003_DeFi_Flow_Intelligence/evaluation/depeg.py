"""STABLE-05 base rate on REAL daily stablecoin prices (layer: evaluation).

Daily single-source data cannot test the detector's multi-venue/duration logic, so this measures only what it can:
how often each major USD stablecoin sits >= the alert threshold off 1.00 on a daily print (the false-alert pressure
of the threshold) and which historic depegs the threshold would have seen. Nothing is fitted.

    python -m agents.A003_DeFi_Flow_Intelligence.evaluation.depeg
"""
from __future__ import annotations

import json
from datetime import datetime, timezone

from agents.A003_DeFi_Flow_Intelligence.core import config_loader as cfg
from agents.A003_DeFi_Flow_Intelligence.sensors import defillama

MAJORS = {"usd-coin": "USDC", "tether": "USDT", "dai": "DAI"}


def series(payload: list, coin: str) -> list[tuple[int, float]]:
    out = []
    for row in payload if isinstance(payload, list) else []:
        p = (row.get("prices") or {}).get(coin) if isinstance(row, dict) else None
        if isinstance(p, (int, float)) and p > 0 and isinstance(row.get("date"), (int, float)):
            out.append((int(row["date"]), float(p)))
    return sorted(out)


def measure(s: list[tuple[int, float]], bps: float) -> dict:
    off = [(t, p) for t, p in s if abs(p - 1) * 1e4 >= bps]
    worst = max(s, key=lambda x: abs(x[1] - 1)) if s else None
    return {"days": len(s), "days_off_peg": len(off), "rate": len(off) / len(s) if s else None,
            "worst_price": worst[1] if worst else None,
            "worst_date": datetime.fromtimestamp(worst[0], timezone.utc).date().isoformat() if worst else None,
            "episodes": sorted({datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m") for t, _ in off})}


def main() -> int:
    bps = cfg.detector("DET-DEFI-STABLE-05")["peg_bps_alert"]
    _, payload, _ = defillama.stablecoin_prices()
    print(json.dumps({"threshold_bps": bps, **{n: measure(series(payload, c), bps) for c, n in MAJORS.items()}}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
