"""A005 manifest, event schemas and registry row must agree (the sentinel scan checks the same live)."""
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[3]
MANIFEST = yaml.safe_load((ROOT / "agents/A005_Market_Data_Intelligence/agent.yaml").read_text(encoding="utf-8"))


def test_manifest_identity_and_invariants():
    assert MANIFEST["id"] == "A005"
    assert MANIFEST["trust"]["level"] == 1
    assert MANIFEST["invariants"] == {"execution_enabled": False, "reports_deviation_only": True}
    assert MANIFEST["memory"]["writes"] == ["markets"]
    assert MANIFEST["tools"] == ["http.get", "brain.query"]
    assert {d["id"] for d in MANIFEST["evidence"]["detectors"]} == {"DET-MKT-BURST-01", "DET-MKT-THIN-01", "DET-MKT-OIJUMP-01"}
    assert all(d["maturity"] == "implemented" for d in MANIFEST["evidence"]["detectors"])


def test_produced_types_have_matching_schema_files():
    types = {p["type"]: p["schema_version"] for p in MANIFEST["produces"]}
    # volatility_burst: old name of volume_burst, kept so event files written before 2026-11-29 relay
    assert set(types) == {"a005.market.volume_burst", "a005.market.volatility_burst", "a005.market.liquidity_thin",
                          "a005.market.open_interest_jump"}
    for type_, version in types.items():
        schema = yaml.safe_load((ROOT / f"config/events/{type_}.v{version}.yaml").read_text(encoding="utf-8"))
        assert schema["type"] == type_ and schema["schema_version"] == version
        assert schema["platform"] is False
        assert schema["data"]["required"] == {"symbol": "str", "measured": "dict"}
        assert schema["data"]["optional"] == {"observed_window_s": "int"}


def test_registry_row():
    row = yaml.safe_load((ROOT / "config/agents/registry.yaml").read_text(encoding="utf-8"))["agents"]["A005"]
    assert (ROOT / row["manifest"]).is_file()
    assert (row["status"], row["trust"], row["execution_agent"]) == ("partial", 1, False)
    assert row["runtime_verified"] is False
