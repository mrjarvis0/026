"""Idea Lab Task 3: idea templates, ids, and the causality guard."""
from __future__ import annotations

import sys
from pathlib import Path

T03_ROOT = Path(__file__).resolve().parent.parent
if str(T03_ROOT) not in sys.path:
    sys.path.insert(0, str(T03_ROOT))

import numpy as np
import pandas as pd
import pytest

from core.lab import ideas as ideas_mod
from core.lab.ideas import (
    EXCLUDED, TEMPLATES, Idea, Template, generate, lookback, make_idea, positions,
)


def _frame(n: int, seed: int = 7) -> pd.DataFrame:
    """Deterministic random-walk OHLCV with volatility regimes (UTC hourly index)."""
    rng = np.random.default_rng(seed)
    vol = np.where((np.arange(n) // 120) % 2 == 0, 0.004, 0.012)
    drift = np.where((np.arange(n) // 300) % 2 == 0, 0.0006, -0.0004)
    close = 100.0 * np.exp(np.cumsum(drift + vol * rng.standard_normal(n)))
    open_ = np.r_[close[0], close[:-1]] * np.exp(0.001 * rng.standard_normal(n))
    high = np.maximum(open_, close) * (1 + np.abs(0.003 * rng.standard_normal(n)))
    low = np.minimum(open_, close) * (1 - np.abs(0.003 * rng.standard_normal(n)))
    volume = 50.0 + 40.0 * np.abs(rng.standard_normal(n)) + 1.0
    idx = pd.date_range("2024-01-01", periods=n, freq="h", tz="UTC")
    return pd.DataFrame(
        {"Open": open_, "High": high, "Low": low, "Close": close, "Volume": volume}, index=idx
    )


DF600 = _frame(600)
DF1500 = _frame(1500, seed=11)


def _grid_points(tpl: Template) -> list[dict]:
    """default + first + middle + last point of the (validity-filtered) grid."""
    pts = ideas_mod.grid_points(tpl)
    return [dict(tpl.default), dict(pts[0]), dict(pts[len(pts) // 2]), dict(pts[-1])]


def _cut_points(full: pd.Series) -> list[int]:
    """Cut at 150/300/450 plus right after bars where a look-ahead would show: position
    changes (entries/exits) and long bars. A single cut at an arbitrary bar rarely lands on a
    bar whose value depends on the future, so a fixed trio alone can pass a leaky template."""
    v = full.to_numpy()
    flips = np.flatnonzero(v[1:] != v[:-1]) + 1          # bars where the position changed
    longs = np.flatnonzero(v)

    def pick(ix: np.ndarray, k: int) -> list[int]:
        ix = ix[(ix >= 120) & (ix <= 580)]
        return [] if len(ix) == 0 else [int(i) + 1 for i in ix[np.linspace(0, len(ix) - 1, min(k, len(ix))).astype(int)]]

    return sorted({150, 300, 450, *pick(flips, 10), *pick(longs, 6)})


CAUSAL_CASES = [
    pytest.param(name, params, id=f"{name}-{i}")
    for name, tpl in sorted(TEMPLATES.items())
    for i, params in enumerate(_grid_points(tpl))
]


def test_ids_are_deterministic_and_unique():
    a = generate({})
    b = generate({})
    assert [i.id for i in a] == [i.id for i in b]
    assert len({i.id for i in a}) == len(a)
    i = make_idea("sma_cross", fast=10, slow=50)
    assert i.params == (("fast", 10), ("slow", 50))
    assert i == make_idea("sma_cross", slow=50, fast=10)
    assert len(i.id) == 12 and i.id == make_idea("sma_cross", fast=10, slow=50).id
    assert i.id != make_idea("sma_cross", fast=10, slow=51).id
    assert i.id != make_idea("ema_cross", fast=10, slow=50).id


def test_generate_yields_thousands_with_default_config():
    ideas = generate({})
    assert 2000 <= len(ideas) <= 6500
    assert [i.id for i in ideas] == sorted(i.id for i in ideas)
    assert {i.template for i in ideas} == set(TEMPLATES)


def test_template_set_matches_brief():
    expected = {
        "sma_cross", "ema_cross", "donchian_breakout", "rsi_reversion", "bollinger_reversion",
        "momentum", "adx_trend", "trend_vol_filter", "t01_style", "trend_pullback",
        "breakout_vol_confirm", "squeeze_breakout", "rsi_trend_filter",
    }
    wrappers = {n for n in TEMPLATES if n.startswith("t03:")}
    assert expected <= set(TEMPLATES)
    all_wrappers = {f"t03:{a}" for a in ideas_mod.T03_AGENTS}
    assert len(all_wrappers) == 8
    assert wrappers == all_wrappers - {f"t03:{a}" for a in EXCLUDED}
    assert set(TEMPLATES) == expected | wrappers


def test_grids_are_principled():
    for name, tpl in TEMPLATES.items():
        assert dict(tpl.default).keys() == tpl.grid.keys(), name
        for k, v in tpl.default.items():
            assert v in tpl.grid[k], (name, k)
        assert ideas_mod.grid_points(tpl), name
    for name in ("sma_cross", "ema_cross"):
        for p in ideas_mod.grid_points(TEMPLATES[name]):
            assert p["fast"] < p["slow"]
    for p in ideas_mod.grid_points(TEMPLATES["donchian_breakout"]):
        assert p["exit"] < p["entry"]


def test_positions_bool_no_nan_and_warmup_false():
    sample = generate({})[::40]
    assert len(sample) > 40
    for idea in sample:
        pos = positions(idea, DF600)
        assert pos.dtype == bool, idea
        assert pos.index.equals(DF600.index), idea
        assert not pos.isna().any(), idea
        lb = lookback(idea)
        assert isinstance(lb, int) and lb >= 1
        assert not pos.iloc[: lb - 1].any(), (idea, lb)  # first True is at index >= lb - 1


@pytest.mark.parametrize("name", sorted(TEMPLATES))
def test_default_params_actually_trade(name):
    """Guards the causality test against vacuity: the default idea goes long AND flat."""
    idea = make_idea(name, **TEMPLATES[name].default)
    pos = positions(idea, DF1500)
    assert pos.any(), name
    assert (~pos).any(), name


@pytest.mark.parametrize("name,params", CAUSAL_CASES)
def test_every_template_is_causal(name, params):
    idea = make_idea(name, **params)
    full = positions(idea, DF600)
    for t in _cut_points(full):
        part = positions(idea, DF600.iloc[:t])
        assert full.iloc[:t].equals(part), (name, params, t)


def test_t03_wrappers_are_long_only():
    from core.registry import load_agent_config, load_strategy, resolve_agent

    # $001-dennis ships with allow_short: true -> the raw strategy really shorts here
    agent_dir = resolve_agent("$001-dennis")
    cfg = load_agent_config(agent_dir)
    raw = load_strategy(agent_dir, **cfg["params"]).generate_signals(DF1500)["position"]
    assert (raw < 0).any()
    pos = positions(make_idea("t03:$001-dennis"), DF1500)
    assert pos.dtype == bool
    assert not pos[raw < 0].any()
    assert pos.equals(raw > 0)
    # every wrapper that exists equals "> 0" of its own strategy with its own config params
    for agent in ideas_mod.T03_AGENTS:
        if agent in EXCLUDED:
            continue
        d = resolve_agent(agent)
        c = load_agent_config(d)
        r = load_strategy(d, **c["params"]).generate_signals(DF1500)["position"]
        assert positions(make_idea(f"t03:{agent}"), DF1500).equals(r > 0), agent


def test_t03_scalper_is_not_wrapped():
    assert "t03:$009-scalper" not in TEMPLATES
    assert all(a != "$009-scalper" for a in ideas_mod.T03_AGENTS)


def test_max_ideas_cap_is_deterministic():
    full = generate({})
    capped = generate({"max_ideas": 300})
    again = generate({"max_ideas": 300})
    assert [i.id for i in capped] == [i.id for i in again]
    assert len(capped) == 300
    assert [i.id for i in capped] == sorted(i.id for i in capped)
    assert {i.id for i in capped} <= {i.id for i in full}
    # a stable sample across templates, not the first N of one template
    assert len({i.template for i in capped}) >= 8
    # a larger cap is a superset (smallest-hash ordering)
    bigger = {i.id for i in generate({"max_ideas": 600})}
    assert {i.id for i in capped} <= bigger
    assert len(generate({"max_ideas": 10**9})) == len(full)


def test_templates_allow_list_and_unknown_name():
    only = generate({"templates": ["sma_cross", "ema_cross"]})
    assert {i.template for i in only} == {"sma_cross", "ema_cross"}
    with pytest.raises(ValueError, match="no_such_template"):
        generate({"templates": ["no_such_template"]})


def test_positions_rejects_misbehaving_templates(monkeypatch):
    idx = DF600.index

    def mk(fn):
        return Template(fn=fn, grid={"a": [1]}, default={"a": 1}, lookback=lambda p: 1)

    cases = {
        "bad_float": lambda df, a: pd.Series(1.0, index=df.index),
        "bad_index": lambda df, a: pd.Series(True, index=df.index[::-1][:10]),
        "bad_type": lambda df, a: np.ones(len(df), dtype=bool),
        "bad_object": lambda df, a: pd.Series([True, None] * (len(df) // 2), index=df.index, dtype=object),
    }
    for name, fn in cases.items():
        monkeypatch.setitem(TEMPLATES, name, mk(fn))
        with pytest.raises(ValueError, match=name):
            positions(make_idea(name, a=1), DF600)
    assert idx is DF600.index


def test_positions_unknown_template_raises():
    with pytest.raises(ValueError, match="nope"):
        positions(Idea(template="nope", params=(), id="x"), DF600)


def test_per_template_counts_are_reported(capsys):
    ideas = generate({})
    counts: dict[str, int] = {}
    for i in ideas:
        counts[i.template] = counts.get(i.template, 0) + 1
    print("TOTAL", len(ideas), counts)
    assert sum(counts.values()) == len(ideas)
    assert all(c >= 1 for c in counts.values())
