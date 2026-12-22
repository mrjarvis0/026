"""Two red candles in one trend: how often price came back to the nearer one ("red 1") and on to the deeper one
("red 2"). Rules: PREREGISTRATION.md, addendum 2. A count, not a trade.

    python -I research/ccz/stairs.py <folder of the 14 old coins> <folder of HOME and 龙虾> <folder of random coins R0..R29>

Writes stairs.md next to this file. Offline.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pullback as p  # noqa: E402

WAITS = (50, 200)


def pause(col, k, way):
    """(first, last) candle of the counter-colour pause before the pattern known at `k`."""
    last = k - 1
    while col[last] == way:
        last -= 1
    first = last
    while col[first - 1] == -way:
        first -= 1
    return first, last


def stairs(o, h, l, c):
    """(earlier, later) patterns of one unbroken run whose zones do not overlap."""
    col, found, out = np.sign(c - o).astype(int), p.patterns(o, h, l, c), []
    for way in (1, -1):
        mine = [x for x in found if x["dir"] == way]
        for far, near in zip(mine, mine[1:]):
            between = col[pause(col, far["k"], way)[1] + 1:pause(col, near["k"], way)[0]]
            apart = far["top"] < near["bottom"] if way == 1 else far["bottom"] > near["top"]
            if apart and (between == way).all():
                out.append((far, near))
    return out


def reach(neg_hi, lo, k, near, far, a):
    """(went away, candles until back at the near zone, candles until down at the far zone); None = never."""
    away, back = p.comeback(neg_hi, lo, k, *near, a)
    if back is None:
        return away, None, None
    deep = p.first_at(lo, k + back, far[0])
    return away, back, None if deep is None else deep - k


def count(folder, coin, tf, rng):
    """One row per two-zone trend (real) and per matched candle without a pattern (fake)."""
    h, l, c, a, _, days, zoned = p.zones(folder, coin, tf, rng, trend_rule=False)
    o = p.study.load(folder, coin, tf)["Open"].to_numpy(float)
    matches = {}
    for real, k, q, way, *_ in zoned:
        if not real:
            matches.setdefault((way, k), []).append(q)
    frames = {1: (-h, l), -1: (l, -h)}
    out = []
    for far, near in stairs(o, h, l, c):
        way, k = near["dir"], near["k"]
        if (way, k) not in matches:
            continue
        shape = [(way * (c[k] - (z["top"] if way == 1 else z["bottom"])) / a[k], (z["top"] - z["bottom"]) / a[k]) for z in (near, far)]
        tries = [(1, k, [(near["top"], near["bottom"]), (far["top"], far["bottom"])])]
        tries += [(0, q, [p.study.fake_zone(way, dist, size, c[q], a[q]) for dist, size in shape]) for q in matches[(way, k)]]
        for real, q, levels in tries:
            (near_z, far_z) = [(t, b) if way == 1 else (-b, -t) for t, b in levels]
            away, back, deep = reach(*frames[way], q, near_z, far_z, a[q])
            out.append((real, coin, way, away, np.nan if back is None else back, np.nan if deep is None else deep, len(c) - 1 - q, days[k]))
    return pd.DataFrame(out, columns=["real", "coin", "way", "away", "back", "deep", "room", "day"])


def cells(t):
    """For one of real/fake: got away, and % back at red 1 / red 2 within each wait and ever."""
    gone = t[t.away.astype(bool)]
    out = {"n": len(t), "away": len(gone)}
    for n in WAITS:
        seen = gone[gone.room >= n]
        out[f"near{n}"], out[f"far{n}"] = 100 * float((seen.back <= n).mean()), 100 * float((seen.deep <= n).mean())
    out["near"], out["far"] = 100 * float(gone.back.notna().mean()), 100 * float(gone.deep.notna().mean())
    return out


def line(tf, name, t):
    r, f = cells(t[t.real == 1]), cells(t[t.real == 0])
    pair = lambda key: f"{r[key]:.0f} % ({f[key]:.0f})"  # noqa: E731
    then = lambda x, n: 100 * x[f"far{n}"] / x[f"near{n}"]  # noqa: E731
    return (f"| {tf} | {name} | {r['n']:,} | {r['away']:,} | {pair('near50')} | {pair('far50')} | {pair('near200')} | {pair('far200')} | "
            f"{then(r, 200):.0f} % ({then(f, 200):.0f}) | {pair('far')} |")


if __name__ == "__main__":
    old, fresh, noise = (Path(x) for x in sys.argv[1:4])
    rng = np.random.default_rng(p.study.SEED)
    real_coins = [(old, c) for c in p.study.COINS] + [(fresh, c) for c in p.gap.NEW]
    groups = {"all 16 coins": {}, "HOMEUSDT alone": {}, "random prices (1h)": {}}
    for tf in p.study.TFS:
        t = pd.concat([count(folder, coin, tf, rng) for folder, coin in real_coins], ignore_index=True)
        groups["all 16 coins"][tf], groups["HOMEUSDT alone"][tf] = t, t[t.coin == "HOME"]
        if tf == "1h":
            groups["random prices (1h)"][tf] = pd.concat([count(noise, f"R{i}", tf, rng) for i in range(30)], ignore_index=True)
        print(tf, "done", flush=True)
    lines = ["# CCZ: two red candles in one trend, how often price came back to each", "",
             "Red 1 = the nearer (later) pause, red 2 = the deeper (earlier) one. In brackets: the same distances on candles with no",
             "pattern. % of the trends where price first got 2 ATR away. Rules: PREREGISTRATION.md, addendum 2.", ""]
    head = ["| chart | trend | two-red trends | got away | red 1 in 50 | red 2 in 50 | red 1 in 200 | red 2 in 200 | after red 1, on to red 2 (200) | red 2 ever |",
            "|---|---|---|---|---|---|---|---|---|---|"]
    for name, per in groups.items():
        lines += [f"## {name}", "", *head]
        if len(per) > 1:
            per = {**per, "total": pd.concat(per.values())}
        for tf, t in per.items():
            lines += [line(tf, way_name, t[t.way.isin(ways)]) for way_name, ways in (("up", (1,)), ("down", (-1,)), ("both", (1, -1)))]
        lines.append("")
    Path(__file__).with_name("stairs.md").write_text("\n".join(lines), encoding="utf-8")
    print("written")
