"""Idea Lab selection funnel (two-phase).

``evaluate``  runs stages 1-2 on train/validation and records the pooled validation statistics.
``finalize``  runs stage 3 (deflated Sharpe, needs the cross-idea Sharpe variance) and, for survivors
              only, stage 4 (the final holdout, evaluated once).
``evaluate_all`` is the convenience that does both.

Stages (``stage_reached`` = last stage PASSED, 0 = failed stage 1):
  1  some symbol has train net return > 0 and >= min_trades trades
  2  validation net return > 0 on >= min_symbol_frac of ALL symbols (a skipped symbol is a miss),
     pooled validation net return > 0, >= min_trades_validation pooled trades, and >= 2 of 3 validation
     sub-folds positive (pooled)
  3  deflated-Sharpe probability of the pooled validation Sharpe >= dsr_min; the benchmark needs the
     cross-idea Sharpe variance over ALL ideas screened -- if it cannot be established stage 3 FAILS
  4  pooled holdout net return > 0 and >= min_trades_holdout pooled trades

"Pooled" = equal-weight average of the symbols' net returns at each timestamp (symbols are NOT treated
as independent observations): n_obs is the number of aligned bars.
"""
from __future__ import annotations

import dataclasses
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd
import yaml

from .data import TF_SECONDS
from .engine import CostModel, backtest, summarize, trade_returns
from .ideas import Idea, lookback, positions
from .stats import deflated_sharpe, moments, split_with_embargo, subfolds

DEFAULT_YAML = Path(__file__).with_name("lab.yaml")
_KEYS = {"min_trades", "min_trades_validation", "min_trades_holdout", "min_template_clusters", "min_symbol_frac",
         "dsr_min", "null_margin", "fee", "slippage", "split"}
PositionFn = Callable[[Idea, str, pd.DataFrame], pd.Series]


@dataclass(frozen=True)
class FunnelConfig:
    min_trades: int
    min_trades_validation: int
    min_trades_holdout: int
    min_template_clusters: int
    min_symbol_frac: float
    dsr_min: float
    null_margin: float
    fee: float
    slippage: float
    split: dict


def _num(raw: dict, key: str, lo: float, hi: float, *, lo_open=False, hi_open=False, integer=False):
    v = raw.get(key)
    ok = isinstance(v, (int, float)) and not isinstance(v, bool) and (not integer or isinstance(v, int))
    if ok:
        ok = (v > lo if lo_open else v >= lo) and (v < hi if hi_open else v <= hi)
    if not ok:
        raise ValueError(f"lab config: invalid value for {key!r}: {v!r}")
    return v


def load_config(path: Path | None = None) -> FunnelConfig:
    raw = yaml.safe_load(Path(path or DEFAULT_YAML).read_text(encoding="utf-8")) or {}
    unknown = sorted(set(raw) - _KEYS)
    if unknown:
        raise ValueError(f"lab config: unknown key {unknown[0]!r}")
    sp = raw.get("split")
    if not isinstance(sp, dict) or set(sp) != {"train", "validation", "holdout"}:
        raise ValueError(f"lab config: invalid value for 'split': {sp!r}")
    for k in sp:
        _num(sp, k, 0, 1, lo_open=True, hi_open=True)
    if abs(sum(sp.values()) - 1.0) > 1e-9:
        raise ValueError(f"lab config: invalid value for 'split' (fractions must sum to 1): {sp!r}")
    inf = float("inf")
    return FunnelConfig(
        min_trades=_num(raw, "min_trades", 1, inf, integer=True),
        min_trades_validation=_num(raw, "min_trades_validation", 1, inf, integer=True),
        min_trades_holdout=_num(raw, "min_trades_holdout", 1, inf, integer=True),
        min_template_clusters=_num(raw, "min_template_clusters", 1, inf, integer=True),
        min_symbol_frac=_num(raw, "min_symbol_frac", 0, 1, lo_open=True),
        dsr_min=_num(raw, "dsr_min", 0, 1, lo_open=True, hi_open=True),
        null_margin=_num(raw, "null_margin", 0, 1, hi_open=True),
        fee=_num(raw, "fee", 0, 1, hi_open=True), slippage=_num(raw, "slippage", 0, 1, hi_open=True),
        split=dict(sp))


@dataclass
class IdeaResult:
    idea_id: str
    per_symbol: dict[str, dict]
    stage_reached: int
    reason: str | None
    dsr: float | None
    holdout: dict | None
    # pooled validation statistics (None when undefined), recorded by evaluate for stage 3
    sr_pooled: float | None = None
    n_obs: int = 0
    skew: float | None = None
    kurt: float | None = None
    net_return_pooled: float | None = None
    n_trades_validation: int = 0
    subfold_returns: list = field(default_factory=list)
    idea: Idea | None = None


def _cost(cfg: FunnelConfig) -> CostModel:
    return CostModel(cfg.fee, cfg.slippage)


def _split(df: pd.DataFrame, emb: int, cfg: FunnelConfig):
    return split_with_embargo(len(df), emb, cfg.split["train"], cfg.split["validation"])


def _segment(pos: pd.Series, close: pd.Series, cost: CostModel, a: int, b: int):
    p, c = pos.iloc[a:b], close.iloc[a:b]
    net = backtest(p, c, cost)
    return net, summarize(net, trade_returns(p, net), 1)


def _pool(nets: list[pd.Series]) -> pd.Series:
    """Equal-weight average across symbols at each timestamp (over the symbols that have that bar)."""
    return pd.concat(nets, axis=1).mean(axis=1)


def _compound(x: pd.Series) -> float | None:
    return float(np.prod(1.0 + x.to_numpy(dtype=float)) - 1.0) if len(x) else None


def evaluate(idea: Idea, frames: dict[str, pd.DataFrame], cfg: FunnelConfig, *,
             position_fn: PositionFn | None = None) -> IdeaResult:
    """Stages 1-2. ``position_fn(idea, symbol, df)`` is a hook for the null calibration."""
    pos_fn = position_fn or (lambda i, s, df: positions(i, df))
    cost, emb = _cost(cfg), lookback(idea)
    per: dict[str, dict] = {}
    val_nets: list[pd.Series] = []
    sub_nets: list[list[pd.Series]] = [[], [], []]
    for sym, df in frames.items():
        try:
            seg = _split(df, emb, cfg)
        except ValueError as e:
            per[sym] = {"skipped": str(e)}
            continue
        pos, close = pos_fn(idea, sym, df), df["Close"]
        _, tr = _segment(pos, close, cost, *seg["train"])
        vnet, va = _segment(pos, close, cost, *seg["validation"])
        per[sym] = {"train": tr, "validation": va}
        val_nets.append(vnet)
        for k, (a, b) in enumerate(subfolds((0, len(vnet)), 3)):
            sub_nets[k].append(vnet.iloc[a:b])

    res = IdeaResult(idea.id, per, 0, None, None, None, idea=idea)
    if val_nets:
        pooled = _pool(val_nets)
        res.n_trades_validation = sum(d["validation"]["n_trades"] for d in per.values() if "validation" in d)
        res.n_obs, res.net_return_pooled = len(pooled), _compound(pooled)
        sd = float(pooled.std(ddof=1)) if len(pooled) > 1 else 0.0
        res.sr_pooled = float(pooled.mean()) / sd if sd > 0 else None
        sk, ku = moments(pooled)
        res.skew, res.kurt = (None if np.isnan(sk) else sk), (None if np.isnan(ku) else ku)
        res.subfold_returns = [_compound(_pool(s)) for s in sub_nets]

    ok1 = [s for s, d in per.items() if "train" in d and (d["train"]["net_return"] or 0.0) > 0
           and d["train"]["n_trades"] >= cfg.min_trades]
    if not ok1:
        res.reason = f"stage1: no symbol with train net return > 0 and >= {cfg.min_trades} trades"
        return res
    res.stage_reached = 1
    n_pos = sum(1 for d in per.values() if "validation" in d and (d["validation"]["net_return"] or 0.0) > 0)
    frac = n_pos / len(frames)
    n_sub = sum(1 for r in res.subfold_returns if r is not None and r > 0)
    if frac < cfg.min_symbol_frac:
        res.reason = f"stage2: validation positive on {n_pos}/{len(frames)} symbols (< {cfg.min_symbol_frac:.0%})"
    elif not (res.net_return_pooled or 0.0) > 0:
        res.reason = "stage2: pooled validation net return not positive"
    elif res.n_trades_validation < cfg.min_trades_validation:
        res.reason = f"stage2: only {res.n_trades_validation} pooled validation trades (< {cfg.min_trades_validation})"
    elif n_sub < 2:
        res.reason = f"stage2: only {n_sub} of 3 validation sub-folds positive"
    else:
        res.stage_reached = 2
    return res


def finalize(result: IdeaResult, frames: dict[str, pd.DataFrame], cfg: FunnelConfig, *,
             n_trials: int, var_sr_trials: float | None, holdout: bool) -> IdeaResult:
    """Stage 3 for stage-2 survivors, then (``holdout=True``) stage 4. Returns a new result."""
    if result.stage_reached != 2:
        return result
    r = dataclasses.replace(result)
    if r.sr_pooled is None or r.skew is None or r.kurt is None:
        r.reason = "stage3: pooled validation Sharpe undefined"
        return r
    if n_trials >= 2 and var_sr_trials is None:  # never silently treat an unknown benchmark as 0
        r.reason = "stage3: benchmark undefined (cross-idea Sharpe variance not established)"
        return r
    try:
        r.dsr = deflated_sharpe(r.sr_pooled, n_trials, r.n_obs, r.skew, r.kurt, var_sr_trials or 0.0)
    except ValueError as e:
        r.reason = f"stage3: deflated Sharpe undefined ({e})"
        return r
    if r.dsr < cfg.dsr_min:
        r.reason = f"stage3: deflated Sharpe {r.dsr:.3f} < {cfg.dsr_min}"
        return r
    r.stage_reached = 3
    if not holdout:
        return r
    cost, emb = _cost(cfg), lookback(r.idea)
    per: dict[str, dict] = {}
    nets: list[pd.Series] = []
    for sym, df in frames.items():
        try:
            seg = _split(df, emb, cfg)
        except ValueError as e:
            per[sym] = {"skipped": str(e)}
            continue
        net, summ = _segment(positions(r.idea, df), df["Close"], cost, *seg["holdout"])
        per[sym] = summ
        nets.append(net)
    pooled = _compound(_pool(nets)) if nets else None
    n_tr = sum(d["n_trades"] for d in per.values() if "n_trades" in d)
    r.holdout = {"per_symbol": per, "net_return_pooled": pooled, "n_trades": n_tr}
    if not (pooled or 0.0) > 0:
        r.reason = "stage4: pooled holdout net return not positive"
    elif n_tr < cfg.min_trades_holdout:
        r.reason = f"stage4: only {n_tr} pooled holdout trades (< {cfg.min_trades_holdout})"
    else:
        r.stage_reached = 4
    return r


def trial_variance(results: list[IdeaResult]) -> float | None:
    """Cross-idea variance of the pooled per-bar Sharpe over ALL ideas screened; None if < 2 are defined."""
    srs = [r.sr_pooled for r in results if r.sr_pooled is not None]
    return float(np.var(srs, ddof=1)) if len(srs) >= 2 else None


def deep_variance(var_screen: float | None, screen_tf: str, deep_tf: str) -> float | None:
    """The screen's all-ideas Sharpe variance in the deep timeframe's per-bar units.

    Per-bar Sharpe variance scales with 1/bars-per-year, i.e. with the bar duration: a 15m bar vs a 1h screen
    gives x 900/3600.
    """
    return None if var_screen is None else var_screen * TF_SECONDS[deep_tf] / TF_SECONDS[screen_tf]


def screen_then_deep(ideas: list[Idea], tf_frames: list[tuple[str, dict[str, pd.DataFrame]]], cfg: FunnelConfig, *,
                     holdout: bool = False, position_fn: PositionFn | None = None,
                     n_trials: int | None = None) -> list[list[IdeaResult]]:
    """The funnel over timeframes ordered coarse -> fine: every idea on the first (screen), then only the
    stage-2 survivors on each finer one. ``n_trials`` and the Sharpe variance always come from the full screen.
    Holdout (if requested) is evaluated on the LAST timeframe only. One result list per timeframe.
    ``n_trials`` defaults to ``len(ideas)`` (the null calibration passes the real run's count)."""
    out, todo, var_screen = [], ideas, None
    for ti, (tf, frames) in enumerate(tf_frames):
        ev = [evaluate(i, frames, cfg, position_fn=position_fn) for i in todo]
        if ti == 0:
            var_screen = var = trial_variance(ev)
        else:
            var = deep_variance(var_screen, tf_frames[0][0], tf)
        last = ti == len(tf_frames) - 1
        out.append([finalize(r, frames, cfg, n_trials=n_trials or len(ideas), var_sr_trials=var, holdout=holdout and last) for r in ev])
        todo = [r.idea for r in ev if r.stage_reached >= 2]
    return out


def evaluate_all(ideas: list[Idea], frames: dict[str, pd.DataFrame], cfg: FunnelConfig, *,
                 holdout: bool = False) -> list[IdeaResult]:
    """Single-timeframe convenience: evaluate everything, then finalize with the cross-idea variance."""
    return screen_then_deep(ideas, [("", frames)], cfg, holdout=holdout)[0]
