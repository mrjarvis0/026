"""Architecture tests: downward-only imports, no cross-agent imports, no execution path."""
import ast
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
PKG = "agents.A003_DeFi_Flow_Intelligence"
LAYERS = ["core", "sensors", "ingestion", "validation", "normalization", "store", "detectors", "evaluation"]
BANNED = ["sendTransaction", "sign_transaction", "private_key", "create_order", "eth_sendRawTransaction",
          "bullish", "bearish", "price target", "should buy"]


def _py(skip_tests=True):
    for p in ROOT.rglob("*.py"):
        if "tests" in p.relative_to(ROOT).parts and skip_tests:
            continue
        yield p


def _imports(path):
    for n in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(n, ast.ImportFrom) and n.module:
            yield n.module
        elif isinstance(n, ast.Import):
            for a in n.names:
                yield a.name


def test_imports_are_downward_only():
    for p in _py():
        rel = p.relative_to(ROOT).parts
        if len(rel) < 2 or rel[0] not in LAYERS:
            continue
        mine = LAYERS.index(rel[0])
        for mod in _imports(p):
            if mod.startswith(PKG + "."):
                layer = mod.split(".")[2]
                if layer in LAYERS:
                    assert LAYERS.index(layer) <= mine, f"{p.name} (layer {rel[0]}) imports upward from {layer}"


def test_no_import_of_other_agents_or_platform():
    for p in _py():
        for mod in _imports(p):
            assert not re.match(r"agents\.(?!A003_)", mod), f"{p.name} imports {mod}"
            assert mod.split(".")[0] not in {"bootstrap", "orchestrator", "security", "brain"}, f"{p.name} imports {mod}"


def test_no_execution_primitives_or_advice_wording_in_live_code():
    for p in _py():
        text = p.read_text(encoding="utf-8")
        for token in BANNED:
            assert token not in text, f"{token!r} in {p.name}"


def test_manifest_invariants_and_detector_maturity():
    m = yaml.safe_load((ROOT / "agent.yaml").read_text(encoding="utf-8"))
    assert m["invariants"]["execution_enabled"] is False and m["invariants"]["reports_deviation_only"] is True
    assert m["trust"]["level"] == 1 and m["evidence"]["coverage_required_for_absence"] is True
    assert all(d["maturity"] == "implemented" for d in m["evidence"]["detectors"])
