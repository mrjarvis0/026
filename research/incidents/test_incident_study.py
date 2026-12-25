"""The study may use nothing before the alert as "after", and must not call noise a finding."""
import importlib.util
from pathlib import Path

import numpy as np

spec = importlib.util.spec_from_file_location("incident_study", Path(__file__).with_name("study.py"))  # another study.py exists
study = importlib.util.module_from_spec(spec)
spec.loader.exec_module(study)
H = study.HOUR
T0 = 1_760_000_000_000 // H * H


def row(name="Curve", at=T0 + 10, usd=5e6):
    return {"name": name, "day": "2025-10-09", "usd": usd, "alert_ms": at, "bridge": False}


def test_only_known_coins_known_times_big_losses_and_one_a_week():
    rows = [row(), row(at=T0 + 3 * 24 * H), row(at=T0 + 9 * 24 * H), row(usd=9e5), row(at=None), row(name="Nobody"), row(usd=None)]
    got = study.pick(rows, {"curve": "CRV"})
    assert [e["alert_ms"] for e in got] == [T0 + 10, T0 + 9 * 24 * H]
    assert got[0]["first"] == T0 + H and got[0]["start"] == T0 - 23 * H


def test_after_starts_at_the_first_full_hour_and_bitcoin_is_taken_off():
    e = study.pick([row()], {"curve": "CRV"})[0]
    hours = [T0 - 23 * H + i * H for i in range(230)]
    coin = [[t, 100.0 if t < T0 else 80.0 if t <= e["first"] else 60.0] for t in hours]
    btc = [[t, 100.0 if t <= e["first"] else 110.0] for t in hours]
    m = study.moves(e, coin, btc)
    assert np.isclose(m["before"], -20) and np.isclose(m["after_1h"], -25 - 10) and np.isclose(m["after_168h"], -35)
    assert study.moves(e, coin[:100], btc) is None  # delisted in between: no number instead of a wrong one


def test_noise_is_not_proven_a_planted_fall_is_and_few_events_are_too_few():
    rng = np.random.default_rng(1)

    def events(n, shift):
        return [{"alert_ms": T0 + i * 9 * 24 * H, "before": 0.0, **{f"after_{h}h": float(rng.normal(shift, 8)) for h in study.AFTER}} for i in range(n)]
    assert study.judge(events(60, 0))["after_24h"]["verdict"] == "not proven"
    assert study.judge(events(60, -6))["after_24h"]["verdict"] == "proven"
    assert study.judge(events(12, -30))["after_24h"]["verdict"] == "too few"
