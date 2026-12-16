"""Regression tests, each named for the defect it guards."""
import pytest

from agents.A003_DeFi_Flow_Intelligence import cli
from agents.A003_DeFi_Flow_Intelligence.core import demo_data
from agents.A003_DeFi_Flow_Intelligence.core.models import ProtocolSnapshot
from agents.A003_DeFi_Flow_Intelligence.core.robust import robust_z
from agents.A003_DeFi_Flow_Intelligence.detectors import drain, flow
from agents.A003_DeFi_Flow_Intelligence.validation.checks import PayloadError, valid_protocol_rows


def test_usd_only_tvl_series_is_rejected_because_flow_cannot_be_derived():
    with pytest.raises(PayloadError):
        valid_protocol_rows({"tvl": [{"date": 1, "totalLiquidityUSD": 5}]})


def test_negative_balance_is_flagged_not_lost_and_nan_is_dropped_and_counted():
    payload = {"tokens": [{"date": 1, "tokens": {"A": -1}}, {"date": 2, "tokens": {"A": float("nan")}},
                          {"date": 3, "tokens": {"A": 1}}],
               "tokensInUsd": [{"date": 1, "tokens": {"A": 1}}, {"date": 2, "tokens": {"A": 1}},
                               {"date": 3, "tokens": {"A": 1}}]}
    rows, dropped = valid_protocol_rows(payload)
    assert len(rows) == 2 and dropped == 1
    assert rows[0][3] == frozenset({"negative_balance"}) and rows[1][3] == frozenset()


def test_zero_mad_does_not_divide_by_zero():
    assert robust_z([1.0] * 30, 1.0) == 0.0
    assert robust_z([1.0] * 30, 2.0) > 100


def test_token_appearing_between_snapshots_keeps_identity():
    from agents.A003_DeFi_Flow_Intelligence.core.decompose import decompose
    a = ProtocolSnapshot("p", 0, {"ETH": (10.0, 20000.0)})
    b = ProtocolSnapshot("p", 1, {"ETH": (10.0, 19000.0), "NEW": (5.0, 500.0)})
    assert abs(decompose(a, b)["identity_error"]) < 1e-9


def test_zero_prior_tvl_yields_cannot_be_determined_not_crash():
    snaps = [ProtocolSnapshot("z", i * 86400, {"A": (0.0, 0.0)}) for i in range(60)]
    assert flow.run(snaps)[0].status == "cannot_be_determined"


def test_pool_below_liquidity_filter_is_not_scored():
    snaps = [demo_data.PoolSnapshot("tiny", demo_data.T0 + i * 86400, 1000.0) for i in range(60)]
    assert drain.run("tiny", snaps).status == "cannot_be_determined"


def test_failed_source_in_poll_is_reported_and_exit_nonzero(monkeypatch, tmp_path):
    from agents.A003_DeFi_Flow_Intelligence.sensors import defillama, dexscreener
    from agents.A003_DeFi_Flow_Intelligence.store import db

    def boom(*a, **k):
        raise OSError("network down")
    monkeypatch.setattr(defillama, "protocol", boom)
    monkeypatch.setattr(defillama, "stablecoins", boom)
    monkeypatch.setattr(dexscreener, "search", boom)
    monkeypatch.setattr(db, "DEFAULT_DB", tmp_path / "t.db")
    monkeypatch.setattr(cli, "Store", lambda: db.Store(tmp_path / "t.db"))
    assert cli.poll(["aave-v3"]) == 1


def test_flagged_latest_day_does_not_fall_back_to_an_older_day():
    snaps = demo_data.protocol_series("f", days=70, last_flow_mult=0.5)
    last = snaps[-1]
    snaps[-1] = ProtocolSnapshot(last.protocol, last.ts, last.tokens, None, frozenset({"negative_balance"}))
    assert flow.run(snaps)[0].status == "cannot_be_determined"


def test_partial_day_tail_row_is_not_scored_but_previous_complete_day_is():
    snaps = demo_data.protocol_series("t", days=70)
    tail = snaps[-1]
    snaps.append(ProtocolSnapshot(tail.protocol, tail.ts + 40000, tail.tokens))   # ~11h later, like real DeFiLlama
    assert flow.run(snaps)[0].status == "none_observed"


def test_inflow_flag_requires_the_measured_inflow_gate_not_the_outflow_one():
    """Superseded 2026-11-11: inflow used to be never flagged (uncalibrated). It now has its own measured gate (z>=25, >=20%);
    test_behavior covers the gate being the stricter one. A huge synthetic inflow clears it and says so honestly."""
    f = flow.run(demo_data.protocol_series("in", last_flow_mult=1.8))[0]
    assert f.status == "deviation" and f.metrics["flow_ratio"] > 0.5 and f.confidence == "withheld" and not f.alert_allowed


def test_backtest_scoring_equals_detector_scoring():
    """Guard against the evaluation drifting from the detector it claims to measure."""
    from agents.A003_DeFi_Flow_Intelligence.core.decompose import decompose
    from agents.A003_DeFi_Flow_Intelligence.detectors.common import daily_steps
    from agents.A003_DeFi_Flow_Intelligence.evaluation.backtest import scored_days
    snaps = demo_data.protocol_series("eq", days=90, last_flow_mult=0.5)
    rows = [[b.ts, decompose(a, b)["flow_ratio"], 0, 0] for a, b in daily_steps(snaps)]
    ts, z_bt, ratio, _ = list(scored_days(rows, 90, 56, 0.001))[-1]
    f = flow.run(snaps)[0]
    assert abs(f.metrics["robust_z"] - z_bt) < 1e-9 and abs(f.metrics["flow_ratio"] - ratio) < 1e-12


def test_calibrated_thresholds_come_from_config_not_code():
    from agents.A003_DeFi_Flow_Intelligence.core import config_loader as cfg
    c = cfg.detector("DET-DEFI-FLOW-01")
    assert c["z_cutoff"] == 8.0 and c["min_abs_flow_ratio"] == 0.2 and c["alert_direction"] == "outflow"
    assert c["maturity"] == "implemented"          # measuring is not promoting


def test_watch_enforces_interval_floor_backs_off_on_failure_and_survives_crash():
    """Defect guarded: a scheduler that hammers the API (tiny interval), dies on one crash, or retries at full speed after failures."""
    from agents.A003_DeFi_Flow_Intelligence import cli
    waits, rcs = [], iter([1, RuntimeError("boom"), 0])

    def fake_poll(protos, pools):
        r = next(rcs)
        if isinstance(r, Exception):
            raise r
        return r

    rc = cli.watch(["x"], every=5, max_cycles=3, sleep=waits.append, poll_fn=fake_poll)
    assert waits == [cli.MIN_EVERY_S * 2, cli.MIN_EVERY_S * 4]      # failures double the wait; floor applied; no sleep after last cycle
    assert rc == 0                                                  # last cycle succeeded
    assert cli.watch(["x"], max_cycles=1, sleep=waits.append, poll_fn=lambda *a: 1) == 1


def test_shadow_ledger_dedups_per_day_keeps_only_deviations_and_labels_once():
    """Defect guarded: duplicate shadow rows per poll, non-deviations leaking in, or an invalid outcome accepted."""
    import pytest
    from agents.A003_DeFi_Flow_Intelligence.core.models import Finding
    from agents.A003_DeFi_Flow_Intelligence.store.db import Store
    s = Store(":memory:")
    dev, quiet = Finding("D", "x", "deviation", "t"), Finding("D", "y", "none_observed", "t")
    assert s.record_shadow([dev, quiet], 1_700_000_000) == 1
    assert s.record_shadow([dev], 1_700_000_100) == 0                       # same UTC day
    assert s.record_shadow([dev], 1_700_000_000 + 86400) == 1               # next day
    day = s.shadow()[0]["day"]
    assert s.label_shadow("D", "x", day, "confirmed", "n", 1) and s.shadow()[0]["outcome"] == "confirmed"
    with pytest.raises(ValueError):
        s.label_shadow("D", "x", day, "maybe", "", 1)


def test_store_survives_a_concurrent_writer_and_bad_label_outcome_is_reported(tmp_path, monkeypatch):
    """Defects guarded: 'database is locked' when `cli shadow` overlaps a poll (no WAL/timeout); traceback on a typo'd outcome."""
    from agents.A003_DeFi_Flow_Intelligence import cli
    from agents.A003_DeFi_Flow_Intelligence.store.db import Store
    a, b = Store(tmp_path / "x.db"), Store(tmp_path / "x.db")
    assert a.db.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
    a.add_snapshots(demo_data.protocol_series("o", days=3))       # writer commits; the second connection reads/writes after
    b.mark_observed("D001", "o", 1)
    monkeypatch.setattr(cli, "Store", lambda: Store(tmp_path / "x.db"))     # never touch the live ledger
    assert cli.shadow(["DET", "s", "2026-01-01", "typo"]) == 2


def test_repeated_polls_do_not_pile_up_partial_day_rows():
    # defect: each poll left its partial "today" row behind, so after two polls FLOW/DRAIN said cannot_be_determined
    from agents.A003_DeFi_Flow_Intelligence.core.models import PoolSnapshot
    from agents.A003_DeFi_Flow_Intelligence.detectors.common import daily_steps, tail_ok
    from agents.A003_DeFi_Flow_Intelligence.store.db import Store
    s = Store(":memory:")
    history = [PoolSnapshot("p", d * 86400, 1.0, None) for d in range(5)]
    for partial in (40_000, 50_000, 60_000):
        s.add_pools(history + [PoolSnapshot("p", 4 * 86400 + partial, 1.0, None)])
    rows = s.pools("p")
    assert len(rows) == 6 and tail_ok(rows, daily_steps(rows))


def test_doctor_passes_with_planned_detectors_listed():
    """Defect guarded: marking MIGRATE/UTIL `planned` made `doctor` FAIL."""
    from agents.A003_DeFi_Flow_Intelligence import cli
    assert cli.doctor() == 0


def test_tracked_pools_survive_dropping_out_of_the_top_list():
    """Defect guarded: a pool leaving the top-N was never polled again and stayed stale forever."""
    from agents.A003_DeFi_Flow_Intelligence.store.db import Store
    s = Store(":memory:")
    s.mark_observed("D002", "yl:abc", 1)
    s.mark_observed("D002", "pools", 1)
    s.mark_observed("D001", "lido", 1)
    assert s.tracked_pools() == ["abc"]


def test_tracked_pools_age_out_tiny_pools_and_cap_the_set():
    """Defect guarded: the tracked-pool set only grew, slowing every poll for pools the detector ignores."""
    from agents.A003_DeFi_Flow_Intelligence.core import demo_data
    from agents.A003_DeFi_Flow_Intelligence.store.db import Store
    s = Store(":memory:")
    for pid, liq in (("big", 5e6), ("mid", 2e5), ("tiny", 1e3)):
        s.mark_observed("D002", f"yl:{pid}", 1)
        snaps = demo_data.pool_series(f"yl:{pid}", days=3)
        for x in snaps:
            object.__setattr__(x, "liquidity_usd", liq)
        s.add_pools(snaps)
    assert s.tracked_pools(1e5) == ["big", "mid"]
    assert s.tracked_pools(1e5, cap=1) == ["big"]
