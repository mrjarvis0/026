"""The labels in the study must be the bots' own, and must not see the future."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import importlib.util  # noqa: E402

spec = importlib.util.spec_from_file_location("regime_study", Path(__file__).with_name("study.py"))  # another study.py exists
study = importlib.util.module_from_spec(spec)
spec.loader.exec_module(study)

RNG = np.random.default_rng(5)


def walk(n=96 * 200):
    at = pd.date_range(study.START - study.WARM, periods=n, freq="15min")
    c = pd.Series(100 * np.exp(np.cumsum(RNG.normal(0, .002, n))), at)
    o = c.shift(1).fillna(100)
    return pd.DataFrame({"open": o, "high": np.maximum(o, c) * 1.001, "low": np.minimum(o, c) * .999, "close": c})


def test_mtf_label_is_what_t03_itself_answers(monkeypatch):
    t01, mtf = study.bots()
    d = walk()
    got = study.labels(d, t01, mtf)
    for at in got.index[::97][:12]:
        def get_data(kind, symbol, tf, *a, **k):
            b = study.bars(d, {"15m": "15min", "1h": "1h"}[tf])
            b = b[b.index <= at].rename(columns=str.capitalize)
            return pd.concat([b, b.iloc[[-1]]])  # T03 drops the last, still forming candle
        monkeypatch.setattr(mtf, "get_data", get_data)
        assert got.t03_mtf[at] == float(not mtf.MTFAnalyzer("X/USDT").run().is_chop), at


def test_changing_the_future_changes_no_label():
    t01, mtf = study.bots()
    d = walk()
    cut = study.START + pd.Timedelta(days=60)
    e = d.copy()
    e.loc[e.index >= cut] *= 3
    cols = ["t01_adx", "t03_mtf", "t03_daily", "side"]
    a, b = (study.labels(x, t01, mtf)[cols] for x in (d, e))
    assert a[a.index <= cut].equals(b[b.index <= cut])


def test_a_straight_line_is_1():
    t01, mtf = study.bots()
    d = walk()
    line = np.linspace(100, 300, len(d))
    d = d.assign(open=line, high=line, low=line, close=line)
    assert np.allclose(study.labels(d, t01, mtf).straight, 1)
