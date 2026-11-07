"""Idea Lab: the idea space (templates x parameter grids) and the causality contract.

An *idea* is a template name plus one parameter point. ``positions(idea, df)`` returns the
long-only position WANTED after seeing each bar's close, as a plain ``bool`` Series with
``df``'s index. The engine (``core.lab.engine``) applies it on the NEXT bar.

Causality contract (enforced by ``tests/test_lab_ideas.py::test_every_template_is_causal``):
the value at bar t may use only bars <= t. No centered windows, no negative shifts, no
full-sample statistics (global means / quantiles) - rolling / expanding / ewm only.
Warm-up bars (not enough history for every input) are ``False``.

Every template is vectorized pandas/numpy (the lab screens thousands of ideas over ~70k-bar
series). Stateful rules (enter on a signal, leave on another) use one vectorized state
machine, ``_hold``; an exit wins if entry and exit fire on the same bar.

v1 limits (deliberate): no time-stop / holding-period exits (they need a Python loop), no
position sizing, no shorting. Ideas for other horizons than "until the exit signal" are future work.

``t03:<agent>`` wrappers run T03's own eight StrategySpec agents ($001..$008; not the
$009 scalper, which is not a StrategySpec) with the parameters from each agent's
``config.yaml`` and keep only the long side (``position > 0``). A wrapper whose
``generate_signals`` fails the causality test must be removed from the space and listed in
``EXCLUDED`` (name -> reason); the test is never loosened. Currently $003-darvas and
$007-oneil are excluded: their ``volume.sum() > 0`` test looks at the whole series. T03's
strategy agents are not edited by the lab.

Wrapper ids fold in a short hash of the agent's ``config.yaml`` params (``cfg``), so a changed
config yields different ideas; ``positions`` refuses an idea minted under another config.
Numeric params are canonicalized in ``make_idea`` (numpy scalars -> Python, integral floats
-> int, other floats rounded to 12 places) so an id never depends on the numeric type.
"""
from __future__ import annotations

import hashlib
import itertools
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any, Callable

import numpy as np
import pandas as pd

from ..registry import load_agent_config, load_strategy, resolve_agent

#: wrappers removed from the idea space because their signals are not causal: name -> reason
_VOLSUM = ("uses a whole-series volume.sum() > 0 test (strategy.py:{line}): "
           "output for early bars depends on later data")
EXCLUDED: dict[str, str] = {
    "t03:$003-darvas": _VOLSUM.format(line=47),
    "t03:$007-oneil": _VOLSUM.format(line=51),
}

#: T03's strategy agents (folder names); $009-scalper is a scalper, not a StrategySpec
T03_AGENTS: tuple[str, ...] = (
    "$001-dennis", "$002-donchian", "$003-darvas", "$004-williams",
    "$005-seykota", "$006-raschke", "$007-oneil", "$008-tudorjones",
)


# --------------------------------------------------------------------------- types
@dataclass(frozen=True)
class Template:
    fn: Callable[..., pd.Series]            # fn(df, **params) -> bool Series
    grid: dict[str, list]                   # param name -> candidate values
    default: dict[str, Any]                 # one representative grid point
    lookback: Callable[[dict], int]         # bars (incl. the current) needed before the first possible True
    valid: Callable[[dict], bool] = field(default=lambda p: True)  # grid constraint
    fixed: Callable[[], dict] = field(default=lambda: {})          # params added to every idea


@dataclass(frozen=True)
class Idea:
    template: str
    params: tuple[tuple[str, Any], ...]     # sorted by name
    id: str


def _idea_id(template: str, params: tuple) -> str:
    return hashlib.sha1((template + "|" + repr(params)).encode()).hexdigest()[:12]


def _canon(v: Any) -> Any:
    if isinstance(v, np.generic):
        v = v.item()
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return v
    if isinstance(v, float):
        return int(v) if v.is_integer() else round(v, 12)
    return v


def make_idea(template: str, **params: Any) -> Idea:
    tpl = TEMPLATES.get(template)
    merged = {**(tpl.fixed() if tpl else {}), **params}
    p = tuple(sorted((k, _canon(v)) for k, v in merged.items()))
    return Idea(template=template, params=p, id=_idea_id(template, p))


# ------------------------------------------------------------------------ indicators
def _ema(s: pd.Series, n: int) -> pd.Series:
    return s.ewm(span=n, adjust=False, min_periods=n).mean()


def _wilder(s: pd.Series, n: int) -> pd.Series:
    return s.ewm(alpha=1.0 / n, adjust=False, min_periods=n).mean()


def _rsi(close: pd.Series, n: int) -> pd.Series:
    d = close.diff()
    up, dn = _wilder(d.clip(lower=0.0), n), _wilder((-d).clip(lower=0.0), n)
    tot = up + dn
    # flat window (no movement at all) -> neutral 50; warm-up NaN stays NaN
    return (100.0 * up / tot).where(tot != 0, 50.0)


def _true_range(df: pd.DataFrame) -> pd.Series:
    pc = df["Close"].shift(1)
    return pd.concat(
        [df["High"] - df["Low"], (df["High"] - pc).abs(), (df["Low"] - pc).abs()], axis=1
    ).max(axis=1)


def _adx(df: pd.DataFrame, n: int) -> tuple[pd.Series, pd.Series, pd.Series]:
    up, dn = df["High"].diff(), -df["Low"].diff()
    plus = pd.Series(np.where((up > dn) & (up > 0), up, 0.0), index=df.index)
    minus = pd.Series(np.where((dn > up) & (dn > 0), dn, 0.0), index=df.index)
    atr = _wilder(_true_range(df), n)
    pdi, mdi = 100.0 * _wilder(plus, n) / atr, 100.0 * _wilder(minus, n) / atr
    den = pdi + mdi
    dx = (100.0 * (pdi - mdi).abs() / den).where(den != 0, 0.0)
    return _wilder(dx, n), pdi, mdi


def _vwap(df: pd.DataFrame, n: int) -> pd.Series:
    tp = (df["High"] + df["Low"] + df["Close"]) / 3.0
    return (tp * df["Volume"]).rolling(n).sum() / df["Volume"].rolling(n).sum()


def _hold(entry: pd.Series, exit_: pd.Series) -> pd.Series:
    """Vectorized state machine: long from an entry until an exit (exit wins ties)."""
    state = np.where(exit_.to_numpy(), 0.0, np.where(entry.to_numpy(), 1.0, np.nan))
    return pd.Series(state, index=entry.index).ffill().fillna(0.0).astype(bool)


def _b(s: pd.Series) -> pd.Series:
    return s.astype(bool)


# ------------------------------------------------------------------------- templates
def sma_cross(df, fast, slow):
    c = df["Close"]
    return _b(c.rolling(fast).mean() > c.rolling(slow).mean())


def ema_cross(df, fast, slow):
    c = df["Close"]
    return _b(_ema(c, fast) > _ema(c, slow))


def donchian_breakout(df, entry, exit):
    """Close above the prior `entry`-bar high -> long; below the prior `exit`-bar low -> flat."""
    up = df["High"].rolling(entry).max().shift(1)
    lo = df["Low"].rolling(exit).min().shift(1)
    return _hold(df["Close"] > up, df["Close"] < lo)


def rsi_reversion(df, period, buy_below, exit_above):
    r = _rsi(df["Close"], period)
    return _hold(r < buy_below, r > exit_above)


def bollinger_reversion(df, period, k, exit_at):
    c = df["Close"]
    mid = c.rolling(period).mean()
    sd = c.rolling(period).std()
    back = mid if exit_at == "mid" else mid + k * sd
    return _hold(c < mid - k * sd, c > back)


def momentum(df, lookback, z):
    """Volatility-scaled n-bar log return above `z` (timeframe-agnostic threshold)."""
    r = np.log(df["Close"]).diff()
    mom = r.rolling(lookback).sum()
    return _b(mom / (r.rolling(lookback).std() * np.sqrt(lookback)) > z)


def adx_trend(df, period, adx_min, rising):
    adx, pdi, mdi = _adx(df, period)
    on = (adx > adx_min) & (pdi > mdi)
    return _b(on & (adx > adx.shift(3))) if rising else _b(on)


def trend_vol_filter(df, sma_n, atr_n, win, q):
    """Above its SMA while ATR% sits at or below its own rolling q-quantile (calm trend)."""
    c = df["Close"]
    atrp = _wilder(_true_range(df), atr_n) / c
    return _b((c > c.rolling(sma_n).mean()) & (atrp <= atrp.rolling(win).quantile(q)))


def t01_style(df, rsi_n, oversold, ema_n, vwap_n, enter):
    """Net score of RSI (+1 oversold / -1 above 70), EMA trend (+-1) and rolling VWAP (+-1).

    In the spirit of T01's multi-signal score; this is NOT T01's code. Long when the score
    reaches `enter`, flat when it falls to 0 or below.
    """
    c = df["Close"]
    r, e, v = _rsi(c, rsi_n), _ema(c, ema_n), _vwap(df, vwap_n)
    s_rsi = np.where(r < oversold, 1.0, np.where(r > 70.0, -1.0, 0.0))
    s_ema = np.where(c > e, 1.0, -1.0)
    s_vwap = np.where(c > v, 1.0, -1.0)
    score = pd.Series(s_rsi + s_ema + s_vwap, index=df.index).where(r.notna() & e.notna() & v.notna())
    return _hold(score >= enter, score <= 0)


def trend_pullback(df, ema_n, rsi_n, buy_below, exit_above):
    """Buy a short-term RSI dip while above the EMA trend; leave on RSI recovery or trend loss."""
    c = df["Close"]
    e, r = _ema(c, ema_n), _rsi(c, rsi_n)
    return _hold((c > e) & (r < buy_below), (r > exit_above) | (c < e))


def breakout_vol_confirm(df, entry, exit, vol_win, vol_mult):
    up = df["High"].rolling(entry).max().shift(1)
    lo = df["Low"].rolling(exit).min().shift(1)
    vol_ok = df["Volume"] > vol_mult * df["Volume"].rolling(vol_win).median()
    return _hold((df["Close"] > up) & vol_ok, df["Close"] < lo)


def squeeze_breakout(df, bb_n, win, q, channel):
    """Breakout within 5 bars of a Bollinger-width squeeze (width <= its rolling q-quantile)."""
    c = df["Close"]
    mid = c.rolling(bb_n).mean()
    width = c.rolling(bb_n).std() / mid
    squeezed = (width <= width.rolling(win).quantile(q)).astype(float)
    recent = squeezed.rolling(5, min_periods=1).max() > 0
    up = df["High"].rolling(channel).max().shift(1)
    return _hold((c > up) & recent, c < mid)


def rsi_trend_filter(df, rsi_n, level, sma_n, gap):
    """RSI crosses up through `level` while above the SMA; leave below level-gap or SMA."""
    c = df["Close"]
    r, s = _rsi(c, rsi_n), c.rolling(sma_n).mean()
    cross = (r > level) & (r.shift(1) <= level)
    return _hold(cross & (c > s), (r < level - gap) | (c < s))


# ------------------------------------------------------------------ t03 agent wrappers
def _cfg_hash(params: dict) -> str:
    return hashlib.sha1(repr(sorted(params.items())).encode()).hexdigest()[:8]


@lru_cache(maxsize=None)
def _agent(agent: str):
    d = resolve_agent(agent)
    params = load_agent_config(d)["params"]
    return load_strategy(d, **params), dict(params), _cfg_hash(params)


def _current_cfg(agent: str) -> str:
    return _cfg_hash(load_agent_config(resolve_agent(agent))["params"])


def _t03_fn(agent: str) -> Callable[..., pd.Series]:
    def fn(df: pd.DataFrame, cfg: str) -> pd.Series:
        strat, _, loaded = _agent(agent)
        if cfg != loaded:
            raise ValueError(f"template 't03:{agent}': idea minted under config {cfg}, loaded {loaded}")
        return _b(strat.generate_signals(df)["position"] > 0)
    return fn


_T03_LOOKBACK: dict[str, Callable[[dict], int]] = {
    "$001-dennis": lambda p: p["entry_donchian"] + 1,
    "$002-donchian": lambda p: p["channel"] + 1,
    "$004-williams": lambda p: 2,
    "$005-seykota": lambda p: max(p["fast"], p["slow"]),
    "$006-raschke": lambda p: p["lookback"] + 1,
    "$008-tudorjones": lambda p: p["ma_period"] + max(1, p["confirm_days"]) - 1,
}


def _t03_lookback(agent: str) -> Callable[[dict], int]:
    return lambda _p: _T03_LOOKBACK[agent](_agent(agent)[1])


# --------------------------------------------------------------------------- registry
def _fast_lt_slow(p: dict) -> bool:
    return p["fast"] < p["slow"]


_MA_FAST = [3, 5, 8, 10, 13, 20, 30, 40, 50, 60, 80, 100]
_MA_SLOW = [10, 20, 30, 40, 50, 60, 80, 100, 120, 150, 200]
_CHAN = [10, 15, 20, 30, 40, 55, 80, 100, 150, 200]


def _T(fn, grid, default, lb, valid=lambda p: True) -> Template:
    return Template(fn=fn, grid=grid, default=default, lookback=lb, valid=valid)


TEMPLATES: dict[str, Template] = {
    "sma_cross": _T(sma_cross, {"fast": _MA_FAST, "slow": _MA_SLOW}, {"fast": 20, "slow": 100},
                    lambda p: p["slow"], _fast_lt_slow),
    "ema_cross": _T(ema_cross, {"fast": _MA_FAST, "slow": _MA_SLOW}, {"fast": 20, "slow": 100},
                    lambda p: p["slow"], _fast_lt_slow),
    "donchian_breakout": _T(
        donchian_breakout, {"entry": _CHAN, "exit": [5, 10, 15, 20, 30, 40, 55, 80]},
        {"entry": 20, "exit": 10}, lambda p: p["entry"] + 1, lambda p: p["exit"] < p["entry"]),
    "rsi_reversion": _T(
        rsi_reversion,
        {"period": [2, 3, 5, 7, 10, 14, 21], "buy_below": [10, 15, 20, 25, 30, 35],
         "exit_above": [50, 55, 60, 65, 70, 75]},
        {"period": 14, "buy_below": 30, "exit_above": 55}, lambda p: p["period"] + 1),
    "bollinger_reversion": _T(
        bollinger_reversion,
        {"period": [10, 14, 20, 30, 40, 50, 75, 100], "k": [1.0, 1.5, 2.0, 2.5, 3.0, 3.5],
         "exit_at": ["mid", "upper"]},
        {"period": 20, "k": 2.0, "exit_at": "mid"}, lambda p: p["period"]),
    "momentum": _T(
        momentum,
        {"lookback": [5, 10, 15, 20, 30, 40, 60, 90, 120, 180, 250],
         "z": [0.0, 0.25, 0.5, 1.0, 1.5, 2.0]},
        {"lookback": 20, "z": 0.5}, lambda p: p["lookback"] + 1),
    "adx_trend": _T(
        adx_trend,
        {"period": [7, 10, 14, 20, 28], "adx_min": [15, 20, 25, 30, 35, 40], "rising": [False, True]},
        {"period": 14, "adx_min": 25, "rising": False}, lambda p: 2 * p["period"] - 1 + (3 if p["rising"] else 0)),
    "trend_vol_filter": _T(
        trend_vol_filter,
        {"sma_n": [20, 30, 50, 75, 100, 150, 200], "atr_n": [10, 14, 20, 28],
         "win": [50, 100, 200, 400], "q": [0.3, 0.5, 0.7, 0.9]},
        {"sma_n": 50, "atr_n": 14, "win": 100, "q": 0.7},
        lambda p: max(p["sma_n"], p["atr_n"] + p["win"] - 1)),
    "t01_style": _T(
        t01_style,
        {"rsi_n": [7, 14, 21], "oversold": [30, 35, 40], "ema_n": [20, 50, 100, 200],
         "vwap_n": [20, 50, 100], "enter": [2, 3]},
        {"rsi_n": 14, "oversold": 40, "ema_n": 50, "vwap_n": 50, "enter": 2},
        lambda p: max(p["rsi_n"] + 1, p["ema_n"], p["vwap_n"])),
    "trend_pullback": _T(
        trend_pullback,
        {"ema_n": [30, 50, 100, 150, 200], "rsi_n": [2, 3, 5, 7, 10, 14],
         "buy_below": [10, 20, 30, 40, 50], "exit_above": [55, 65, 75]},
        {"ema_n": 50, "rsi_n": 5, "buy_below": 30, "exit_above": 65},
        lambda p: max(p["ema_n"], p["rsi_n"] + 1)),
    "breakout_vol_confirm": _T(
        breakout_vol_confirm,
        {"entry": [20, 30, 40, 55, 80, 100], "exit": [5, 10, 20, 30], "vol_win": [20, 50, 100],
         "vol_mult": [1.0, 1.25, 1.5, 2.0]},
        {"entry": 20, "exit": 10, "vol_win": 50, "vol_mult": 1.0},
        lambda p: max(p["entry"] + 1, p["vol_win"]), lambda p: p["exit"] < p["entry"]),
    "squeeze_breakout": _T(
        squeeze_breakout,
        {"bb_n": [10, 20, 30, 50], "win": [100, 250, 500], "q": [0.05, 0.1, 0.2, 0.3],
         "channel": [10, 20, 40, 60]},
        {"bb_n": 20, "win": 100, "q": 0.3, "channel": 20},
        lambda p: max(p["bb_n"] + p["win"] - 1, p["channel"] + 1)),
    "rsi_trend_filter": _T(
        rsi_trend_filter,
        {"rsi_n": [5, 7, 14, 21], "level": [45, 50, 55, 60, 65], "sma_n": [50, 100, 150, 200],
         "gap": [5, 10, 15]},
        {"rsi_n": 14, "level": 55, "sma_n": 100, "gap": 10},
        lambda p: max(p["rsi_n"] + 2, p["sma_n"])),
}

for _a in T03_AGENTS:
    if f"t03:{_a}" not in EXCLUDED:
        TEMPLATES[f"t03:{_a}"] = Template(
            fn=_t03_fn(_a), grid={}, default={}, lookback=_t03_lookback(_a),
            fixed=(lambda a=_a: {"cfg": _current_cfg(a)}),
        )


# ---------------------------------------------------------------------------- API
def grid_points(tpl: Template) -> list[dict]:
    """All valid parameter points of a template, in a stable grid order."""
    keys = list(tpl.grid)
    pts = (dict(zip(keys, vals)) for vals in itertools.product(*(tpl.grid[k] for k in keys)))
    return [p for p in pts if tpl.valid(p)]


def generate(config: dict) -> list[Idea]:
    """The idea space, sorted by id. ``templates`` filters; ``max_ideas`` keeps a stable sample.

    The cap keeps the ideas with the smallest ``sha1(id)`` so it is a deterministic sample
    across templates (and nested: a larger cap is a superset), not the first N of one template.
    """
    names = config.get("templates")
    if names is None:
        names = list(TEMPLATES)
    else:
        unknown = [n for n in names if n not in TEMPLATES]
        if unknown:
            raise ValueError(f"unknown template(s): {unknown}")
    by_id: dict[str, Idea] = {}
    for n in names:
        for p in grid_points(TEMPLATES[n]):
            i = make_idea(n, **p)
            by_id[i.id] = i
    cap = config.get("max_ideas")
    if cap is not None and cap < len(by_id):
        keep = sorted(by_id, key=lambda i: hashlib.sha1(i.encode()).hexdigest())[: max(int(cap), 0)]
        by_id = {i: by_id[i] for i in keep}
    return [by_id[i] for i in sorted(by_id)]


def lookback(idea: Idea) -> int:
    """Bars (including the current one) needed before the idea's first possible True.

    The first True can appear at index ``lookback - 1``; positions before that are warm-up
    False. Used as the embargo size. It is a WARM-UP bound (no True before bar lookback-1), not
    a memory bound: EMA / ``_hold`` state and the wrapper state machines carry memory beyond it.
    """
    return int(TEMPLATES[idea.template].lookback(dict(idea.params)))


def positions(idea: Idea, df: pd.DataFrame) -> pd.Series:
    """Validated long-only position wanted after each bar's close (bool, df's index, no NaN)."""
    tpl = TEMPLATES.get(idea.template)
    if tpl is None:
        raise ValueError(f"unknown template {idea.template!r}")
    out = tpl.fn(df, **dict(idea.params))
    if not isinstance(out, pd.Series):
        raise ValueError(f"template {idea.template!r} returned {type(out).__name__}, not a Series")
    if out.dtype != bool:
        raise ValueError(f"template {idea.template!r} returned dtype {out.dtype}, not bool")
    if not out.index.equals(df.index):
        raise ValueError(f"template {idea.template!r} returned a Series with a different index")
    return out
