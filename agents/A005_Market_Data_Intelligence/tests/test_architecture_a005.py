"""Architecture law for A005: no order path, no wallet/key access, no upward or sibling-agent imports.

Identifiers are collected with `ast` and matched as WHOLE WORDS, so `signal`, `design`, `assign`
do not trip `sign`. Tests are excluded from the scan (they legitimately name forbidden things).
"""
from __future__ import annotations

import ast
import re
from pathlib import Path

A005_DIR = Path(__file__).resolve().parents[1]

FORBIDDEN_WORDS = re.compile(r"\b(create_order|place_order|sign|withdraw|apiKey|secret)\b")
FORBIDDEN_IMPORTS = re.compile(r"^(ccxt|agents\.T01.*|backend|bootstrap|orchestrator)(\.|$)")


def _identifiers(tree: ast.AST):
    for n in ast.walk(tree):
        if isinstance(n, ast.Name):
            yield n.id, n.lineno
        elif isinstance(n, ast.Attribute):
            yield n.attr, n.lineno
        elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            yield n.name, n.lineno
        elif isinstance(n, ast.arg):
            yield n.arg, n.lineno
        elif isinstance(n, ast.keyword) and n.arg:
            yield n.arg, getattr(n.value, "lineno", 0)
        elif isinstance(n, ast.alias):
            yield n.name.split(".")[-1], getattr(n, "lineno", 0)


def _imports(tree: ast.AST):
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            for a in n.names:
                yield a.name, n.lineno
        elif isinstance(n, ast.ImportFrom) and n.level == 0 and n.module:
            yield n.module, n.lineno


def _opens_for_append(tree: ast.AST):
    for n in ast.walk(tree):
        if isinstance(n, ast.Call) and getattr(n.func, "id", getattr(n.func, "attr", None)) == "open":
            modes = [a for a in n.args[1:2]] + [k.value for k in n.keywords if k.arg == "mode"]
            for m in modes:
                if isinstance(m, ast.Constant) and isinstance(m.value, str) and "a" in m.value:
                    yield m.value, n.lineno


def violations(source: str, name: str = "<src>") -> list[str]:
    tree = ast.parse(source)
    out = [f"{name}:{ln} identifier {ident!r}" for ident, ln in _identifiers(tree) if FORBIDDEN_WORDS.search(ident)]
    out += [f"{name}:{ln} import {mod!r}" for mod, ln in _imports(tree) if FORBIDDEN_IMPORTS.match(mod)]
    out += [f"{name}:{ln} open(..., {m!r}) append mode" for m, ln in _opens_for_append(tree)]
    return out


def _source_files():
    return [p for p in A005_DIR.rglob("*.py") if "tests" not in p.relative_to(A005_DIR).parts]


def test_a005_source_is_found():
    assert len(_source_files()) >= 8  # guards against the scan silently covering nothing


def test_a005_has_no_order_path_forbidden_import_or_append_open():
    found = []
    for p in _source_files():
        found += violations(p.read_text(encoding="utf-8"), str(p.relative_to(A005_DIR)))
    assert not found, "\n".join(found)


def test_checker_flags_synthetic_violations():
    src = "import ccxt\nfrom bootstrap import x\nexchange.create_order('BTC/USDT')\nopen('f', 'ab')\n"
    flagged = "\n".join(violations(src))
    assert "import 'ccxt'" in flagged and "import 'bootstrap'" in flagged
    assert "create_order" in flagged and "append mode" in flagged


def test_checker_ignores_innocent_words():
    assert violations("signal = 1\ndesign = assign = 2\nx.signature\n") == []
