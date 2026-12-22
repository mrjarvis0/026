"""A009 is read-only: nothing in its code can sign, order, transfer or hold a key."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BANNED = re.compile(r"create_order|new_order|/order\b|/api/v3/order|withdraw|transfer\(|hmac|signature=|X-MBX-APIKEY|api_key|apikey|secret|\.env|POST", re.I)


def test_no_order_key_or_signature_primitive_in_the_code():
    hits = [f"{p.relative_to(ROOT)}: {m.group(0)}" for p in ROOT.rglob("*.py") if "tests" not in p.parts for m in [BANNED.search(p.read_text(encoding="utf-8"))] if m]
    assert hits == []


def test_every_network_call_is_a_plain_get_of_public_data():
    src = (ROOT / "flow" / "http.py").read_text(encoding="utf-8")
    assert "urllib.request.Request(url, headers=" in src and "method=" not in src and "data=" not in src
