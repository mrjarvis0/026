import numpy as np
import pandas as pd

import unseen


def test_unseen_coins_never_enter_training_and_old_coins_are_never_judged():
    t = pd.date_range("2024-12-30", "2025-01-02", freq="1h", tz="UTC")
    d = pd.DataFrame({"_time": list(t) * 2, "_new": [False] * len(t) + [True] * len(t)})
    y = np.zeros(len(d))
    y[3] = np.nan
    train, mine = unseen.rows(d, y, *unseen.lab.year(2025))
    assert train.any() and mine.any()
    assert not d._new[train].any() and d._new[mine].all()
    assert not train[3]  # an unknown label teaches nothing
    assert d._time[train].max() < pd.Timestamp("2025-01-01", tz="UTC") - pd.Timedelta("4h")


def test_a_direction_pass_needs_more_than_the_rule_in_every_year():
    ok = {"2025": (0.60, 0.50), "2026": (0.58, 0.52)}
    assert unseen.passes(ok, low=0.55, rule=0.51)
    assert not unseen.passes({**ok, "2026": (0.50, 0.52)}, low=0.55, rule=0.51)
    assert not unseen.passes(ok, low=0.505, rule=0.51)
    assert not unseen.passes(ok, low=0.49, rule=0.45)


def test_the_direction_rule_may_be_the_training_majority():
    from sklearn.dummy import DummyClassifier
    t = pd.date_range("2024-10-01", "2025-03-31", freq="1h", tz="UTC")
    rng = np.random.default_rng(0)
    parts = []
    for coin, new in [("BTC", False)] + [(c, True) for c in unseen.NEW]:
        way = np.where(rng.random(len(t)) < 0.8, 1, -1)  # mostly up, and momentum knows nothing
        ret = {c: rng.standard_normal(len(t)) for c in ("ret_1h", "ret_4h", "ret_24h")}
        parts.append(pd.DataFrame({"_time": t, "_coin": coin, "_new": new, "_way4": way, **ret}))
    d = pd.concat(parts, ignore_index=True)
    r = unseen.direction(d, DummyClassifier, ["ret_1h"], (2025,))
    assert r["rule"] > 0.75  # a momentum rule alone would score about 50 %
