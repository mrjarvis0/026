"""Rule B15: does the dollar index say where Bitcoin goes next day while the two are linked? Rules in PLAN.md. -> dollar.json"""
from __future__ import annotations

import json
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from study import DATA, HERE, share

URL = "https://query1.finance.yahoo.com/v8/finance/chart/DX-Y.NYB?period1=1577836800&period2=1796083200&interval=1d"
WINDOW, LINK = 20, -0.5


def test(dollar: np.ndarray, coin: np.ndarray) -> dict:
    """Daily changes on the same days, oldest first."""
    link = np.array([np.corrcoef(dollar[i - WINDOW + 1:i + 1], coin[i - WINDOW + 1:i + 1])[0, 1] if i >= WINDOW - 1 else np.nan for i in range(len(dollar))])
    pick = lambda mask: [bool((dollar[i] > 0) != (coin[i + 1] > 0)) for i in range(len(dollar) - 1) if mask[i] and dollar[i] and coin[i + 1]]  # noqa: E731
    return {"days": len(dollar), "linked_share": round(float(np.nanmean(link < LINK)), 3), "linked": share(pick(link < LINK)), "all": share(pick(~np.isnan(link))),
            "same_day": round(float(np.corrcoef(dollar, coin)[0, 1]), 3)}


def main() -> None:
    req = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0"})
    d = json.load(urllib.request.urlopen(req, timeout=30))["chart"]["result"][0]
    dxy = {datetime.fromtimestamp(t, timezone.utc).date().isoformat(): c for t, c in zip(d["timestamp"], d["indicators"]["quote"][0]["close"]) if c}
    a = np.load(DATA / "BTCUSDT.npy")
    # Bitcoin's price at 20:00 UTC, near the end of New York's day, so the dollar's day is over when the next one is judged
    at = a[(a[:, 0] % 86400) == 20 * 3600 - 300]
    btc = {datetime.fromtimestamp(t, timezone.utc).date().isoformat(): c for t, c in at[:, [0, 4]]}
    days = sorted(set(dxy) & set(btc))
    x, y = (np.diff(np.log([s[d] for d in days])) for s in (dxy, btc))
    out = {"from": days[0], "to": days[-1], **test(x, y)}
    (HERE / "dollar.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
