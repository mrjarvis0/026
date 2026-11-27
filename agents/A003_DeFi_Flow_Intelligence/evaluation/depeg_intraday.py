"""STABLE-05 on REAL intraday history: Binance USDC/USDT klines (layer: evaluation).

Single venue, USDT-quoted (USDT itself ~1.00), so this is a *lower-resolution proxy* for the multi-venue rule, not a test of it.
Measures (1) whether the 50 bps / 15 min rule would have fired on the Mar-2023 USDC depeg and how soon after the first dip,
(2) the alert base rate on hourly bars over 2022-2026 outside that episode.

    python -m agents.A003_DeFi_Flow_Intelligence.evaluation.depeg_intraday
"""
from __future__ import annotations

import json
from datetime import datetime, timezone

from agents.A003_DeFi_Flow_Intelligence.core import config_loader as cfg
from agents.A003_DeFi_Flow_Intelligence.evaluation import dataset as d
from agents.A003_DeFi_Flow_Intelligence.sensors import binance

SYM = "USDCUSDT"
MS = {"1m": 60_000, "1h": 3_600_000}


def fetch(interval: str, start_ms: int, end_ms: int) -> list[list]:
    name = f"kl_{SYM}_{interval}_{start_ms}_{end_ms}.json"
    c = d._load(name)
    if c is not None:
        return c
    out, t = [], start_ms
    while t < end_ms:
        _, rows, _ = binance.klines(SYM, interval, t)
        if not rows:
            break
        out += [[r[0], float(r[4])] for r in rows if r[0] < end_ms]      # (open_time_ms, close)
        t = rows[-1][0] + MS[interval]
    d._save(name, out)
    return out


def runs(bars: list[list], bps: float, step_ms: int) -> list[tuple[int, int]]:
    """Consecutive bars with |close-1| >= bps, as (start_ms, duration_ms)."""
    out, cur = [], None
    for t, p in bars:
        if abs(p - 1) * 1e4 >= bps and (cur is None or t - cur[1] == step_ms):
            cur = (cur[0] if cur else t, t)
        else:
            if cur:
                out.append((cur[0], cur[1] - cur[0] + step_ms))
            cur = (t, t) if abs(p - 1) * 1e4 >= bps else None
    if cur:
        out.append((cur[0], cur[1] - cur[0] + step_ms))
    return out


def main() -> int:
    c = cfg.detector("DET-DEFI-STABLE-05")
    bps, need_ms = c["peg_bps_alert"], c["min_duration_min"] * 60_000
    ms = lambda s: int(datetime.fromisoformat(s).replace(tzinfo=timezone.utc).timestamp() * 1000)
    ep0, ep1 = ms("2023-03-09"), ms("2023-03-15")
    m = fetch("1m", ep0, ep1)
    rs = [r for r in runs(m, bps, MS["1m"]) if r[1] >= need_ms]
    first_dip = next((t for t, p in m if abs(p - 1) * 1e4 >= bps), None)
    res = {"threshold": f"{bps} bps / {c['min_duration_min']} min", "mar2023_min_close": min(p for _, p in m),
           "mar2023_alerting_runs": [(datetime.fromtimestamp(a / 1000, timezone.utc).isoformat(), dur // 60000) for a, dur in rs],
           "mar2023_alert_latency_min": ((rs[0][0] + need_ms - first_dip) // 60000) if rs and first_dip else None}
    h = fetch("1h", ms("2022-01-01"), int(datetime.now(timezone.utc).timestamp() * 1000))
    quiet = [b for b in h if not ep0 <= b[0] < ep1]
    off = [b for b in quiet if abs(b[1] - 1) * 1e4 >= bps]
    res.update({"hourly_bars": len(quiet), "hourly_bars_off_peg": len(off), "hourly_rate": len(off) / len(quiet),
                "off_peg_days": sorted({datetime.fromtimestamp(t / 1000, timezone.utc).date().isoformat() for t, _ in off})[:20]})
    print(json.dumps(res, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
