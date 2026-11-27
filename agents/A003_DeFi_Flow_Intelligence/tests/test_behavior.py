"""Behavior tests: golden synthetic inputs -> the shape of correct output."""
import json

from agents.A003_DeFi_Flow_Intelligence.core import demo_data
from agents.A003_DeFi_Flow_Intelligence.core.decompose import decompose
from agents.A003_DeFi_Flow_Intelligence.core.models import PegObservation
from agents.A003_DeFi_Flow_Intelligence.detectors import drain, flow, run_all, stable
from agents.A003_DeFi_Flow_Intelligence.sensors.http import get_json
from agents.A003_DeFi_Flow_Intelligence.normalization import normalize
from agents.A003_DeFi_Flow_Intelligence.store.db import Store


def test_decomposition_identity_dTVL_equals_P_plus_F_plus_C():
    a, b = demo_data.protocol_series("x", days=3, last_price_mult=0.9, last_flow_mult=0.7)[-2:]
    d = decompose(a, b)
    assert abs(d["identity_error"]) < 1e-6
    assert abs(d["dTVL"] - (d["price_effect"] + d["flow_effect"] + d["cross_term"])) < 1e-6


def test_pure_price_move_is_not_flagged_as_flow():
    f = flow.run(demo_data.protocol_series("p", last_price_mult=0.90))[0]
    assert f.status == "none_observed"


def test_real_outflow_is_flagged_with_deviation_wording():
    f = flow.run(demo_data.protocol_series("o", last_flow_mult=0.60))[0]
    assert f.status == "deviation" and f.metrics["flow_effect"] < 0
    assert "Not separable from" in f.text and "withheld" in f.text


def test_ex_native_variant_is_reported_side_by_side():
    out = flow.run(demo_data.protocol_series("o"), native=frozenset({"ETH"}))
    assert {f.subject.split("/")[1] for f in out} == {"raw", "ex_native"}


def test_every_finding_is_muted_and_confidence_withheld():
    s = Store(":memory:")
    s.add_snapshots(demo_data.protocol_series("o", last_flow_mult=0.6))
    s.add_pools(demo_data.pool_series("pl", last_mult=0.3))
    s.add_pegs(demo_data.peg_series("USDC"))
    findings = run_all(s)
    assert findings and all(f.alert_allowed is False and f.confidence == "withheld" and f.maturity == "implemented"
                            for f in findings)


def test_short_history_is_cannot_be_determined_not_none_observed():
    f = flow.run(demo_data.protocol_series("short", days=5))[0]
    assert f.status == "cannot_be_determined"
    assert drain.run("p", demo_data.pool_series("p", days=5)).status == "cannot_be_determined"


def test_pool_drain_flags_drops_only_not_rises():
    assert drain.run("d", demo_data.pool_series("d", last_mult=0.3)).status == "deviation"
    assert drain.run("u", demo_data.pool_series("u", last_mult=3.0)).status == "none_observed"


def test_peg_needs_two_venues_and_duration():
    one = [PegObservation("USDC", demo_data.T0 + m * 60, "defillama", 0.97) for m in range(30)]
    assert stable.run("USDC", one).status == "cannot_be_determined"
    assert stable.run("USDC", demo_data.peg_series("USDC", minutes=30, price=0.97)).status == "deviation"
    assert stable.run("USDC", demo_data.peg_series("USDC", minutes=5, price=0.97)).status == "none_observed"
    assert stable.run("USDC", demo_data.peg_series("USDC", minutes=30, price=1.0002)).status == "none_observed"


def test_provenance_is_captured_and_roundtrips_through_store():
    payload = {"tokens": [{"date": 1, "tokens": {"ETH": 2}}], "tokensInUsd": [{"date": 1, "tokens": {"ETH": 4000}}]}
    body = json.dumps(payload).encode()
    _, parsed, prov = get_json("https://api.llama.fi/protocol/x", "D001", "defillama", fetcher=lambda u: body)
    snaps, dropped = normalize.protocol_snapshots("x", parsed, prov)
    s = Store(":memory:")
    s.add_snapshots(snaps)
    back = s.snapshots("x")[0]
    assert dropped == 0 and back.prov.source_id == "D001" and back.prov.response_hash == prov.response_hash
    assert back.tokens["ETH"] == (2.0, 4000.0)


def test_inflow_is_flagged_only_at_its_own_threshold(monkeypatch):
    """Defect guarded: inflow never flagged (uncalibrated) vs flagged at the outflow threshold (inflows are noisier)."""
    real = flow.cfg.detector
    inflow, outflow = demo_data.protocol_series("o", last_flow_mult=1.8), demo_data.protocol_series("o", last_flow_mult=0.6)
    assert any(f.status == "deviation" for f in flow.run(inflow))                       # passes the configured inflow gate
    monkeypatch.setattr(flow.cfg, "detector", lambda d: {**real(d), "inflow_z_cutoff": 1e9})
    assert all(f.status != "deviation" for f in flow.run(inflow))                       # stricter inflow gate blocks it
    assert any(f.status == "deviation" for f in flow.run(outflow))                      # outflow unaffected
    monkeypatch.setattr(flow.cfg, "detector", lambda d: {k: v for k, v in real(d).items() if not k.startswith("inflow")})
    assert all(f.status != "deviation" for f in flow.run(inflow))                       # no inflow config -> never flagged
