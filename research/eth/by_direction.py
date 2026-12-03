"""Do the hours before pumps differ from the hours before dumps (3 %+ events)?"""
import json
import numpy as np
import pandas as pd
import context, events, patterns

ev = pd.read_csv(patterns.OUT / "events.csv", parse_dates=["start_utc"])
big = ev[ev.move_pct.abs() >= patterns.BIG]
f = patterns.hourly_features(events.load("ETHUSDT", "5m"), events.load("BTCUSDT", "5m"),
                             context.metrics(), context.funding(), context.releases())
rows = f.reindex(big.start_utc.dt.floor("1h"))
up = (big.direction == "PUMP").to_numpy()
days = big.start_utc.dt.floor("D").to_numpy()
rng = np.random.default_rng(0)
uniq = np.unique(days)
out = {}
for col in ("ret_1h_pct", "ret_24h_pct", "taker_buy_share_4h", "oi_24h_pct", "oi_7d_pct", "long_short",
            "top_long_short", "taker_ratio_fut", "funding_pct"):
    v = rows[col].to_numpy(float)
    diff = np.nanmedian(v[up]) - np.nanmedian(v[~up])
    boots = []
    index = {d: np.flatnonzero(days == d) for d in uniq}  # resample whole days
    for _ in range(2000):
        pick = np.concatenate([index[d] for d in rng.choice(uniq, len(uniq))])
        boots.append(np.nanmedian(v[pick][up[pick]]) - np.nanmedian(v[pick][~up[pick]]))
    lo, hi = np.quantile(boots, [0.025, 0.975])
    out[col] = {"before_pump": round(float(np.nanmedian(v[up])), 4), "before_dump": round(float(np.nanmedian(v[~up])), 4),
                "differs": "haan" if lo > 0 or hi < 0 else "saabit nahi"}
    print(f"{col:20} pump {out[col]['before_pump']:>9}  dump {out[col]['before_dump']:>9}  fark {out[col]['differs']}")
(patterns.OUT / "by_direction.json").write_text(json.dumps(out), encoding="utf-8")
