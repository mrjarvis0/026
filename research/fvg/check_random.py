"""Method check for trade.py: on prices with no pattern (random walk with volatility clusters) real minus fake
should be about 0. Whatever it shows here is the test's own tilt, not the market.

    python -I research/fvg/check_random.py <empty scratch folder>
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import trade  # noqa: E402

SERIES, N, SUB, SEED = 30, 30_000, 300, 7

if __name__ == "__main__":
    folder = Path(sys.argv[1])
    folder.mkdir(parents=True, exist_ok=True)
    rng, coins = np.random.default_rng(SEED), [f"R{s}" for s in range(SERIES)]
    ts = pd.date_range("2024-01-01", periods=N, freq="h", tz="UTC").strftime("%Y-%m-%dT%H:%M:%SZ")
    for coin in coins:
        shock, vol, x = rng.normal(size=N), np.empty(N), 0.0
        for i in range(N):
            x = 0.98 * x + 0.15 * shock[i]
            vol[i] = x
        steps = rng.normal(size=(N, SUB)) * (0.002 * np.exp(vol) / np.sqrt(SUB))[:, None]
        path = 100 * np.exp(np.cumsum(steps.ravel())).reshape(N, SUB)
        close = path[:, -1]
        open_ = np.concatenate([[100.0], close[:-1]])
        pd.DataFrame({"ts": ts, "Open": open_, "High": np.maximum(path.max(1), open_), "Low": np.minimum(path.min(1), open_),
                      "Close": close, "Volume": rng.lognormal(size=N)}).to_csv(folder / f"{coin}-USDT_1h.csv.gz", index=False)
    t = pd.concat([trade.trades(folder, coin, "1h", rng) for coin in coins], ignore_index=True)
    for rr, r in trade.summarise(t, coins, rng)["all"].items():
        print(f"{rr}: {r['n']} trades, hit {r['win_real']} % (fake {r['win_fake']}), R before cost {r['gross_real']:+} "
              f"(fake {r['gross_fake']:+}), gap {r['gross_real'] - r['gross_fake']:+.3f}, after cost real minus fake {r['diff']:+} [{r['lo']:+}, {r['hi']:+}]")
