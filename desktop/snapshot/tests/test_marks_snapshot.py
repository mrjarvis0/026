import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from snapshot import marks  # noqa: E402

fake_latest = lambda symbol, tf: {"symbol": symbol, "tf": tf}  # noqa: E731


def test_marks_come_with_what_was_measured_for_that_timeframe(tmp_path):
    study = tmp_path / "research" / "fvg"
    study.mkdir(parents=True)
    (study / "results.json").write_text(json.dumps({"1h": {"gap": {"touch10": {"real": 75.4, "fake": 76.0}}}}), encoding="utf-8")
    (study / "results_trade.json").write_text(json.dumps({"old": {"1h": {"all": {"2R": {"net_real": -0.2}}}}}), encoding="utf-8")
    out = marks.snapshot(tmp_path, {"symbol": "ETH/USDT", "tf": "1h"}, latest=fake_latest)
    assert out["symbol"] == "ETHUSDT"
    assert out["evidence"]["gap"]["touch10"]["real"] == 75.4
    assert out["evidence"]["trade"]["net_real"] == -0.2


def test_no_study_file_means_no_numbers_not_a_crash(tmp_path):
    out = marks.snapshot(tmp_path, {"symbol": "ETH/USDT", "tf": "4h"}, latest=fake_latest)
    assert out["evidence"] == {"gap": None, "level": None, "trade": None}
