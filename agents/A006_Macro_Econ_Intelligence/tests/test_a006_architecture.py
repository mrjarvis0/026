"""A006 is read-only, stands alone, and says only what it may."""
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
CODE = {p.name: p.read_text(encoding="utf-8") for p in ROOT.glob("*.py")}


def test_no_order_key_or_signature_primitive_in_the_code():
    banned = re.compile(r"create_order|new_order|/order\b|withdraw|transfer\(|hmac|signature=|api_key|apikey|registrationkey|secret|\.env\b", re.I)
    assert {n: m.group(0) for n, t in CODE.items() if (m := banned.search(t))} == {}


def test_it_imports_no_other_agent_and_not_the_platform():
    for name, text in CODE.items():
        for mod in re.findall(r"^\s*(?:from|import) ([\w.]+)", text, re.M):
            assert not mod.startswith(("bootstrap", "orchestrator", "brain", "security", "live")), f"{name}: {mod}"
            assert not mod.startswith("agents.") or mod.startswith("agents.A006_Macro_Econ_Intelligence"), f"{name}: {mod}"


def test_the_manifest_matches_what_is_built():
    m = yaml.safe_load((ROOT / "agent.yaml").read_text(encoding="utf-8"))
    assert m["invariants"]["execution_enabled"] is False and m["trust"]["level"] == 1
    assert [d["maturity"] for d in m["evidence"]["detectors"]] == ["implemented"], "nothing here may alert"
    assert m["produces"] == [{"type": "a006.macro.release", "schema_version": 1}]


def test_quiet_times_are_exactly_the_releases_the_study_showed():
    import json

    from agents.A006_Macro_Econ_Intelligence.groups import GROUPS
    study = json.loads((ROOT.parents[1] / "research" / "macro" / "results.json").read_text(encoding="utf-8"))["moves"]
    shown = {g: w["0..30"] for g, w in study["BTCUSDT"].items() if w["0..30"]["verdict"] == "shown"}
    assert {k for k, g in GROUPS.items() if g.quiet_after} == set(shown)
    assert all(abs(GROUPS[k].move - v["ratio"]) < .06 for k, v in shown.items())
    for k in shown:  # quiet until the last window in which Bitcoin, Ether and Solana all still moved more, at least 30 minutes
        later = [int(w.split("..")[1]) for w in ("30..60", "60..120", "120..240") if all(study[c][k][w]["verdict"] == "shown" for c in ("BTCUSDT", "ETHUSDT", "SOLUSDT"))]
        assert GROUPS[k].quiet_after == max([30, *later]), k
