import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "desktop"), str(ROOT)]
from snapshot import rules  # noqa: E402


def test_the_coin_is_passed_on_without_its_slash():
    ask = lambda *a: {"asked": a}  # noqa: E731
    assert rules.now({"symbol": "ETH/USDT", "tf": "4h", "market": "perp"}, ask) == {"asked": ("ETHUSDT", "4h", "perp")}


def test_the_whole_book_comes_with_text_and_a_reason_for_every_rule_without_code():
    b = rules.book(ROOT)
    json.dumps(b)
    assert len(b["rules"]) > 370 and len({r["id"] for r in b["rules"]}) == len(b["rules"])
    for r in b["rules"]:
        assert r["name"] and r["group"] and len(r["text"]) > 60, r["id"]
        assert (r["kind"] in ("event", "state", "note")) == (r["why"] is None), r["id"]
