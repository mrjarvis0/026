"""Idea Lab Task 5: the selection funnel. Synthetic series appear ONLY here, to test the statistics."""
from __future__ import annotations

import sys
from pathlib import Path

T03_ROOT = Path(__file__).resolve().parent.parent
if str(T03_ROOT) not in sys.path:
    sys.path.insert(0, str(T03_ROOT))

import dataclasses

import numpy as np
import pandas as pd
import pytest

from core.lab.ideas import make_idea
import core.lab.select as select
from core.lab.select import (DEFAULT_YAML, deep_variance, evaluate, evaluate_all, finalize, load_config,
                             screen_then_deep, trial_variance)
from core.lab.stats import deflated_sharpe

CFG = load_config()
IDEA = make_idea("sma_cross", fast=3, slow=10)


def frame_from_returns(ret: np.ndarray) -> pd.DataFrame:
    close = 100.0 * np.cumprod(1.0 + ret)
    op = np.concatenate(([100.0], close[:-1]))
    idx = pd.date_range("2024-01-01", periods=len(ret), freq="h", tz="UTC")
    return pd.DataFrame({"Open": op, "High": np.maximum(op, close) * 1.001, "Low": np.minimum(op, close) * 0.999,
                         "Close": close, "Volume": 1000.0}, index=idx)


def planted_frame(n: int = 6000, seed: int = 0, block: int = 30, drift: float = 0.005, noise: float = 0.003):
    """Synthetic: alternating up/down drift regimes (the known predictable component) plus noise."""
    rng = np.random.default_rng(seed)
    sign = np.where((np.arange(n) // block) % 2 == 0, 1.0, -1.0)
    return frame_from_returns(sign * drift + noise * rng.normal(size=n))


def noise_frame(n: int = 1200, seed: int = 0, sigma: float = 0.004):
    return frame_from_returns(sigma * np.random.default_rng(seed).normal(size=n))


def test_idea_with_zero_trades_fails_stage1_with_none_metrics():
    # synthetic strictly falling price: a 3/10 SMA cross never turns long
    df = frame_from_returns(np.full(1000, -0.001))
    r = evaluate(IDEA, {"X": df}, CFG)
    tr = r.per_symbol["X"]["train"]
    assert r.stage_reached == 0 and r.reason.startswith("stage1")
    assert tr["n_trades"] == 0 and tr["hit_rate"] is None and tr["sharpe_bar"] is None


def test_idea_trading_once_fails_min_trades():
    # synthetic steady uptrend: the cross goes long once and stays long
    df = frame_from_returns(np.full(1000, 0.001))
    r = evaluate(IDEA, {"X": df}, CFG)
    assert r.per_symbol["X"]["train"]["n_trades"] == 1
    assert r.stage_reached == 0 and r.reason.startswith("stage1")


def test_clear_planted_edge_passes_all_stages():
    frames = {"A": planted_frame(seed=1), "B": planted_frame(seed=2)}
    [r] = evaluate_all([IDEA], frames, CFG, holdout=True)
    assert r.stage_reached == 4, r.reason
    assert r.dsr >= CFG.dsr_min and r.holdout["net_return_pooled"] > 0


def test_pure_noise_idea_rarely_passes():
    # synthetic noise, zero costs (so any pass would be luck); n_trials=1 is the most lenient DSR
    cfg = dataclasses.replace(CFG, fee=0.0, slippage=0.0, min_trades=5)
    passed = 0
    for seed in range(200):
        frames = {"X": noise_frame(seed=seed)}
        r = finalize(evaluate(IDEA, frames, cfg), frames, cfg, n_trials=1, var_sr_trials=0.0, holdout=False)
        passed += r.stage_reached >= 3
    assert passed / 200 < 0.10


def test_short_symbol_is_skipped_not_passed():
    frames = {"A": planted_frame(seed=1), "SHORT": planted_frame(n=120, seed=3)}
    r = evaluate(IDEA, frames, CFG)
    assert r.per_symbol["SHORT"]["skipped"].startswith("series too short")
    assert r.stage_reached == 1 and "1/2 symbols" in r.reason  # 50 % < 60 %: the skip is a miss


def test_invalid_config_value_raises_naming_the_key(tmp_path):
    bad = tmp_path / "lab.yaml"
    bad.write_text(DEFAULT_YAML.read_text().replace("dsr_min: 0.95", "dsr_min: 1.5"))
    with pytest.raises(ValueError, match="dsr_min"):
        load_config(bad)


def test_deep_variance_scales_with_bar_duration():
    assert deep_variance(0.04, "1h", "15m") == pytest.approx(0.01)
    assert deep_variance(None, "1h", "15m") is None


def test_deep_pass_uses_all_ideas_variance_in_deep_units(monkeypatch):
    # synthetic planted frames; the deep pass must reuse the SCREEN's all-ideas variance x 0.5 (30m vs 1h),
    # never a variance recomputed from the (fewer) survivors
    ideas = [make_idea("sma_cross", fast=f, slow=s) for f, s in [(3, 10), (4, 12), (5, 15)]]
    frames = {"A": planted_frame(seed=1), "B": planted_frame(seed=2)}
    used, orig = [], select.finalize
    monkeypatch.setattr(select, "finalize", lambda r, *a, **k: (used.append(k["var_sr_trials"]), orig(r, *a, **k))[1])
    screen_then_deep(ideas, [("1h", frames), ("30m", frames)], CFG)
    assert len(used) > 3 and used[0] > 0
    assert all(v == pytest.approx(used[0] * 0.5) for v in used[3:])


def test_undefined_benchmark_and_bad_denominator_fail_stage3_without_crashing():
    frames = {"A": planted_frame(seed=1), "B": planted_frame(seed=2)}
    r = evaluate(IDEA, frames, CFG)
    assert r.stage_reached == 2 and trial_variance([r]) is None
    out = finalize(r, frames, CFG, n_trials=50, var_sr_trials=None, holdout=False)
    assert out.stage_reached == 2 and "benchmark undefined" in out.reason
    bad = dataclasses.replace(r, sr_pooled=5.0, skew=10.0, kurt=1.0)  # non-positive variance term
    out = finalize(bad, frames, CFG, n_trials=2, var_sr_trials=0.01, holdout=False)
    assert out.stage_reached == 2 and "undefined" in out.reason


def test_planted_edge_dsr_beats_noise_and_stage3_has_teeth():
    frames = {"A": planted_frame(seed=1), "B": planted_frame(seed=2)}
    r, n = evaluate(IDEA, frames, CFG), evaluate(IDEA, {"X": noise_frame(seed=1)}, CFG)

    def dsr(x):
        return deflated_sharpe(x.sr_pooled, 100, x.n_obs, x.skew, x.kurt, 1e-4)
    assert dsr(r) > dsr(n)
    ok = finalize(r, frames, CFG, n_trials=5000, var_sr_trials=0.0, holdout=False)
    hi = finalize(r, frames, CFG, n_trials=5000, var_sr_trials=1.0, holdout=False)  # lucky-max benchmark above the edge
    assert ok.stage_reached == 3 and hi.stage_reached == 2 and hi.reason.startswith("stage3")


def test_symbols_are_averaged_not_stacked():
    # synthetic: two identical symbols carry the information of one (n_obs = bars, not symbols x bars)
    f = planted_frame(seed=1)
    one, two = evaluate(IDEA, {"A": f}, CFG), evaluate(IDEA, {"A": f, "B": f.copy()}, CFG)
    assert two.n_obs == one.n_obs
    assert two.net_return_pooled == pytest.approx(one.net_return_pooled)


def test_min_trades_validation_and_holdout_are_enforced():
    frames = {"A": planted_frame(seed=1), "B": planted_frame(seed=2)}
    r = evaluate(IDEA, frames, dataclasses.replace(CFG, min_trades_validation=10**6))
    assert r.stage_reached == 1 and "pooled validation trades" in r.reason
    cfg = dataclasses.replace(CFG, min_trades_holdout=10**6)
    [h] = evaluate_all([IDEA], frames, cfg, holdout=True)
    assert h.stage_reached == 3 and "pooled holdout trades" in h.reason
