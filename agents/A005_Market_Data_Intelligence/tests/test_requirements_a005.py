"""Regression: A005 imported `websockets` and `yaml` while the root requirements.txt declared neither, so a fresh
environment died with ImportError and the launcher respawned the daemon every 60 s forever."""
import ast
import re
import sys
from pathlib import Path

A005 = Path(__file__).resolve().parents[1]
REQUIREMENTS = A005.parents[1] / "requirements.txt"
PROJECT = {"agents", "core"}
DIST = {"yaml": "pyyaml"}      # import name -> distribution name where they differ


def _third_party_imports() -> set[str]:
    found = set()
    for path in A005.rglob("*.py"):
        if "tests" in path.relative_to(A005).parts:
            continue
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                found |= {a.name.split(".")[0] for a in node.names}
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                found.add(node.module.split(".")[0])
    return found - set(sys.stdlib_module_names) - PROJECT


def _declared() -> set[str]:
    names = set()
    for line in REQUIREMENTS.read_text(encoding="utf-8").splitlines():
        m = re.match(r"\s*([A-Za-z0-9_.-]+)", line)
        if m and not line.lstrip().startswith("#"):
            names.add(m.group(1).lower().replace("_", "-"))
    return names


def test_every_third_party_import_of_a005_is_declared_in_the_root_requirements():
    imports = _third_party_imports()
    assert {"websockets", "yaml"} <= imports            # the scan really sees them
    missing = {i for i in imports if DIST.get(i, i).lower().replace("_", "-") not in _declared()}
    assert not missing, f"undeclared in requirements.txt: {sorted(missing)}"
