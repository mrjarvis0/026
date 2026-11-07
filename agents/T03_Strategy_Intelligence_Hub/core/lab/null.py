"""Idea Lab null calibration: run the SAME funnel on ideas that cannot have an edge.

Two nulls: (a) random-entry positions matched to a real idea's trade count and durations, and
(b) the real ideas on block-shuffled price paths (return distribution kept, serial order destroyed).
The share of null ideas reaching each stage is the empirical false-discovery rate of the funnel.
"""
from __future__ import annotations

import hashlib

import numpy as np
import pandas as pd

from .ideas import Idea, positions
from .select import FunnelConfig, screen_then_deep


def random_entry_position(like: pd.Series, rng: np.random.Generator) -> pd.Series:
    """Bool position with the same number of trades and the same durations as ``like``, placed at random.

    Trades never overlap or touch (each stays a separate trade). All placements are equally likely.
    """
    v = like.to_numpy(dtype=bool)
    edges = np.diff(np.concatenate(([0], v.astype(np.int8), [0])))
    starts, ends = np.flatnonzero(edges == 1), np.flatnonzero(edges == -1)
    durs = rng.permutation(ends - starts)
    k, n = len(durs), len(v)
    out = np.zeros(n, dtype=bool)
    if k:
        free = n - int(durs.sum()) - (k - 1)  # slack left after the mandatory 1-bar gaps
        cuts = np.sort(rng.integers(0, free + 1, size=k))
        pos = 0
        for i, d in enumerate(durs):
            pos = int(cuts[i]) + int(durs[:i].sum()) + i  # i internal gaps of 1 bar before trade i
            out[pos:pos + d] = True
    return pd.Series(out, index=like.index)


def block_shuffle_frame(df: pd.DataFrame, block: int, rng: np.random.Generator) -> pd.DataFrame:
    """Shuffle whole bars in blocks of ``block``: the close path is rebuilt from the shuffled bar returns
    and each bar keeps its own Open/High/Low relative to its close and its Volume. Bar 0 is unchanged."""
    if block < 1:
        raise ValueError(f"block must be >= 1, got {block}")
    n = len(df)
    c = df["Close"].to_numpy(dtype=float)
    blocks = [np.arange(s, min(s + block, n)) for s in range(1, n, block)]
    order = np.concatenate([blocks[i] for i in rng.permutation(len(blocks))]) if blocks else np.array([], dtype=int)
    ret = c[order] / c[order - 1] - 1.0
    close = np.concatenate(([c[0]], c[0] * np.cumprod(1.0 + ret)))
    src = np.concatenate(([0], order))
    out = df.copy()
    out["Close"] = close
    for col in ("Open", "High", "Low"):
        out[col] = close * (df[col].to_numpy(dtype=float)[src] / c[src])
    out["Volume"] = df["Volume"].to_numpy(dtype=float)[src]
    return out


def _rng(seed: int, *parts: str) -> np.random.Generator:
    h = int(hashlib.sha1("|".join(parts).encode()).hexdigest()[:8], 16)
    return np.random.default_rng([seed, h])


def _sample(ideas: list[Idea], n: int, rng: np.random.Generator) -> list[Idea]:
    n = min(n, len(ideas))
    return [ideas[i] for i in sorted(rng.choice(len(ideas), size=n, replace=False))]


def shuffled_frames(frames: dict[str, pd.DataFrame], tf: str, seed: int, block: int) -> dict[str, pd.DataFrame]:
    """Block-shuffle every symbol with ONE permutation per series length, so symbols of equal length keep
    their cross-symbol co-movement (a per-symbol shuffle would understate the false-discovery rate)."""
    return {s: block_shuffle_frame(df, block, _rng(seed, "shuffle", tf, str(len(df)))) for s, df in frames.items()}


def calibrate(ideas: list[Idea], tf_frames: list[tuple[str, dict[str, pd.DataFrame]]], cfg: FunnelConfig, *,
              n_null: int, seed: int, block: int = 24) -> dict:
    """Stages 1-3 on ``n_null`` random-entry ideas and ``n_null`` real ideas on shuffled frames.

    ``tf_frames`` is ordered coarse -> fine and goes through the SAME screen-then-deep path as the real run
    (``n_trials`` = ``len(ideas)``, Sharpe variance from the full screen, scaled for deeper timeframes). A rate is
    the share of ALL sampled null ideas that PASSED a stage on the final timeframe. Random entries are drawn
    independently per symbol (cross-symbol correlation is NOT reproduced for that null).
    """
    sample = _sample(ideas, n_null, _rng(seed, "sample"))

    def random_pos(idea: Idea, sym: str, df: pd.DataFrame) -> pd.Series:
        step = str(df.index[1] - df.index[0]) if len(df) > 1 else ""
        return random_entry_position(positions(idea, df), _rng(seed, "entry", idea.id, sym, step))

    real = screen_then_deep(sample, tf_frames, cfg, n_trials=len(ideas), position_fn=random_pos)[-1]
    shuf = screen_then_deep(sample, [(tf, shuffled_frames(fr, tf, seed, block)) for tf, fr in tf_frames], cfg,
                            n_trials=len(ideas))[-1]
    n = len(sample)

    def counts(res):
        return {s: sum(r.stage_reached >= s for r in res) for s in (1, 2, 3)}

    ca, cb = counts(real), counts(shuf)
    pooled = {s: ca[s] + cb[s] for s in (1, 2, 3)}
    rate = lambda c, d: {s: (c[s] / d if d else None) for s in (1, 2, 3)}  # noqa: E731
    return {"n_null": n, "n_pooled": 2 * n, "pass_counts": pooled, "pass_rate_by_stage": rate(pooled, 2 * n),
            "seed": seed, "block": block,
            "by_kind": {"random_entry": rate(ca, n), "block_shuffle": rate(cb, n)}}
