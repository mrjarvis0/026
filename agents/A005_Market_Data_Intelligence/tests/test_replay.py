"""C4: measure DET-MKT-BURST-01 on historical 1 s klines (data.binance.vision zip layout)."""
import random
import zipfile
from datetime import datetime, timezone

from agents.A005_Market_Data_Intelligence import cli
from agents.A005_Market_Data_Intelligence.core import features as f
from agents.A005_Market_Data_Intelligence.core import replay

T0 = int(datetime(2026, 11, 1, tzinfo=timezone.utc).timestamp())


def _write(path, rows, unit=1_000_000):
    """rows: (second offset, close, volume). Columns as published: spot files use microseconds since 2025."""
    lines = []
    for sec, close, vol in rows:
        t = (T0 + sec) * unit
        lines.append(f"{t},{close},{close},{close},{close},{vol},{t + unit - 1},0,1,{vol / 2},0,0")
    with zipfile.ZipFile(path, "w") as z:
        z.writestr(path.stem + ".csv", "\n".join(lines) + "\n")


def _rows(seconds, bursts=(), calm=0.00001, wild=0.003, seed=1):
    """Quiet market; at each burst second volume jumps for 5 s and price swings for the next 70 s."""
    rng, price, out = random.Random(seed), 100.0, []
    for s in range(seconds):
        hot = any(b <= s < b + 70 for b in bursts)
        price *= 1 + rng.gauss(0, wild if hot else calm * rng.uniform(0.5, 1.5))
        vol = 500.0 if any(b <= s < b + 5 for b in bursts) else rng.uniform(5, 15)
        out.append((s, round(price, 8), round(vol, 6)))
    return out


def test_reads_both_timestamp_units(tmp_path):
    _write(tmp_path / "BTCUSDT-1s-2026-11-01.zip", [(0, 100, 1), (1, 101, 2)], unit=1_000_000)
    _write(tmp_path / "BTCUSDT-1s-2026-11-02.zip", [(2, 102, 3)], unit=1_000)
    bars = list(replay.read_klines(sorted(tmp_path.glob("*.zip"))))
    assert [b["t"] for b in bars] == [T0 * 1000, (T0 + 1) * 1000, (T0 + 2) * 1000]
    assert bars[1]["c"] == "101" and bars[1]["V"] == "1.0"


def test_rolling_z_matches_the_live_feature():
    bars = [f.Bar1s(i * 1000, 100, 100, 100, 100, random.Random(i).uniform(1, 50), 0) for i in range(900)]
    rolling = replay.RollingZ()
    for i, bar in enumerate(bars):
        std, _ = rolling.add(bar.volume)
        live = f.volume_burst_z(bars[: i + 1])
        assert (std is None) == (live is None)
        if live is not None:
            assert abs(std - live) < 1e-6


def test_a_burst_that_precedes_volatility_beats_the_base_rate(tmp_path):
    bursts = range(4000, 40_000, 900)
    _write(tmp_path / "BTCUSDT-1s-2026-11-01.zip", _rows(41_000, bursts))
    report = replay.evaluate(tmp_path, thresholds=(5.0,))
    row = report["symbols"]["BTCUSDT"]["std"]["5.0"]
    assert row["events"] >= 20 and row["hit_rate"] > 0.9
    assert row["base_rate"] < 0.3 and row["lift"] > 3


def test_noise_has_no_edge_and_few_events_are_not_a_verdict(tmp_path):
    _write(tmp_path / "ETHUSDT-1s-2026-11-01.zip", _rows(12_000, bursts=(6000,), wild=0.00001))
    report = replay.evaluate(tmp_path, thresholds=(5.0,))
    assert report["verdict"]["std"]["status"] == "not enough events"  # nothing is claimed from a handful


def test_threshold_is_chosen_on_train_and_judged_on_later_data(tmp_path):
    day = list(range(4000, 40_000, 600))
    for d in range(1, 4):  # three files = three days; the last is held out
        _write(tmp_path / f"BTCUSDT-1s-2026-11-0{d}.zip", _rows(41_000, day, seed=d))
    report = replay.evaluate(tmp_path, thresholds=(3.0, 5.0))
    v = report["verdict"]["std"]
    assert v["threshold"] in (3.0, 5.0) and v["holdout"]["events"] >= 30
    assert report["holdout_files"] == ["BTCUSDT-1s-2026-11-03.zip"]
    assert v["status"] == "beats base rate on holdout"


def test_cli_replay_reports_and_refuses_an_empty_folder(tmp_path, capsys):
    assert cli.main(["replay", "--data", str(tmp_path)]) == 1
    assert "no 1s kline zips" in capsys.readouterr().out
    _write(tmp_path / "BTCUSDT-1s-2026-11-01.zip", _rows(6000, bursts=(4500,)))
    assert cli.main(["replay", "--data", str(tmp_path)]) == 0
    assert "BTCUSDT" in capsys.readouterr().out
