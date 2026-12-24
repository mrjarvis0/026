"""The CCZ trade on the coins you name, rules unchanged (PREREGISTRATION.md). Writes coins.md. Offline.

    python -I research/ccz/coins.py <folder with COIN-USDT_15m/1h.csv.gz> COIN...
"""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import pullback as p  # noqa: E402

folder, coins = Path(sys.argv[1]), sys.argv[2:]
rng = np.random.default_rng(p.study.SEED)
lines = ["# CCZ on named coins (perpetual futures)", "",
         "R = the amount risked on one trade. A: swing trend required, waits 50 candles. B: no trend rule, waits 200.", "",
         "| coin | version | timeframe | patterns | price came back % (fake zones) | trades | old peak reached % (fake) | R after cost (95 %) | R after cost, fake zones |",
         "|---|---|---|---|---|---|---|---|---|"]
for coin in coins:
    for name, how in p.VARIANTS.items():
        for tf in p.study.TFS:
            r = p.summary(p.rows(folder, coin, tf, rng, **how), rng)
            if r:
                lines.append(f"| {coin} | {name} | {tf} | {r['patterns']} | {r['came']} ({r['came_fake']}) | {r['n']} | {r['won']} ({r['won_fake']}) | "
                             f"**{r['net']:+}** ({r['real_lo']:+} to {r['real_hi']:+}) | {r['net_fake']:+} |")
(HERE / "coins.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
print("\n".join(lines[4:]))
