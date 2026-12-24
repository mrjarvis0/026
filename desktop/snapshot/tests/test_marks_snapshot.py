import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from snapshot import marks  # noqa: E402

fake_latest = lambda symbol, tf, market: {"symbol": symbol, "tf": tf, "market": market}  # noqa: E731


def test_marks_come_with_what_was_measured_for_that_timeframe(tmp_path):
    study = tmp_path / "research" / "fvg"
    study.mkdir(parents=True)
    (study / "results.json").write_text(json.dumps({"1h": {"gap": {"touch10": {"real": 75.4, "fake": 76.0}}}}), encoding="utf-8")
    (study / "results_trade.json").write_text(json.dumps({"old": {"1h": {"all": {"2R": {"net_real": -0.2}}}}}), encoding="utf-8")
    out = marks.snapshot(tmp_path, {"symbol": "ETH/USDT", "tf": "1h"}, latest=fake_latest)
    assert out["symbol"] == "ETHUSDT"
    assert out["evidence"]["gap"]["touch10"]["real"] == 75.4
    assert out["evidence"]["trade"]["net_real"] == -0.2


def test_the_sweep_test_is_one_number_for_all_coins_weighted_by_trades(tmp_path):
    study = tmp_path / "research" / "liquidity"
    study.mkdir(parents=True)
    cell = lambda n, x: {"sweep strong r2": {"n": n, "net": x, "gross": x + 0.2, "gross_fake": x + 0.1}}  # noqa: E731
    (study / "results.json").write_text(json.dumps({"1h": {"A": cell(100, -0.4), "B": cell(300, -0.2)}}), encoding="utf-8")
    ask = {"symbol": "ETH/USDT", "tf": "1h"}
    assert marks.snapshot(tmp_path, ask, latest=fake_latest)["evidence"]["sweep"] == {"coins": 200, "n": 400, "net": -0.25, "gross": -0.05, "gross_fake": -0.15}
    assert marks.snapshot(tmp_path, {**ask, "tf": "1d"}, latest=fake_latest)["evidence"]["sweep"] is None


def test_the_market_is_passed_on_and_is_spot_when_not_named(tmp_path):
    ask = {"symbol": "ETH/USDT", "tf": "1h"}
    assert marks.snapshot(tmp_path, {**ask, "market": "perp"}, latest=fake_latest)["market"] == "perp"
    assert marks.snapshot(tmp_path, ask, latest=fake_latest)["market"] == "spot"


def test_no_study_file_means_no_numbers_not_a_crash(tmp_path):
    out = marks.snapshot(tmp_path, {"symbol": "ETH/USDT", "tf": "4h"}, latest=fake_latest)
    assert out["evidence"] == {"gap": None, "level": None, "trade": None, "sweep": None}
