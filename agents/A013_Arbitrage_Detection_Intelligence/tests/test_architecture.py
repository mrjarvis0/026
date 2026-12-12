"""A013 is read-only and stands alone: no order or key primitive, no import from another agent."""
from pathlib import Path

AGENT = Path(__file__).resolve().parents[1]
SOURCES = [p for p in AGENT.rglob("*.py") if "tests" not in p.parts and "__pycache__" not in p.parts]
BANNED = ("create_order", "place_order", "submit_order", "execute_trade", "private_key", "apiKey",
          "fetch_balance", ".withdraw(", ".transfer(")


def test_sources_were_found():
    assert len(SOURCES) >= 10


def test_no_import_of_other_agents():
    for path in SOURCES:
        for line in path.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if stripped.startswith(("import agents.", "from agents.")):
                assert "A013_Arbitrage_Detection_Intelligence" in stripped, f"{path.name}: {stripped}"


def test_no_order_or_key_primitives():
    for path in SOURCES:
        text = path.read_text(encoding="utf-8")
        for token in BANNED:
            assert token not in text, f"{path.name} contains {token!r}"
