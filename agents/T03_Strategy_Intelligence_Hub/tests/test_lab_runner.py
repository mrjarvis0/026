"""Idea Lab Task 7: runner, provenance, report, CLI. Synthetic loader frames appear ONLY here."""
from __future__ import annotations

import csv
import importlib.util
import json
import socket
import sys
from datetime import datetime, timezone
from pathlib import Path

T03_ROOT = Path(__file__).resolve().parent.parent
if str(T03_ROOT) not in sys.path:
    sys.path.insert(0, str(T03_ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))  # sibling helpers (noise frames)

import pytest

from core.lab.report import write_report
from core.lab.runner import run
from test_lab_select import noise_frame

CONFIG = {"symbols": ["AAA", "BBB", "CCC"], "timeframes": ["1h"], "start": "2024-01-01", "end": "2024-02-01",
          "templates": ["sma_cross", "rsi_reversion"], "max_ideas": 40, "chunk": 10, "seed": 5, "null_samples": 4}
SEED_OF = {"AAA": 1, "BBB": 2, "CCC": 3, "SHORT": 4, "FLAT": 5}


def loader(symbol, tf):
    # synthetic noise, 600 bars per symbol; SHORT is under the 400-bar floor, FLAT has a constant close
    if symbol == "SHORT":
        return noise_frame(n=300, seed=SEED_OF[symbol])
    df = noise_frame(n=600, seed=SEED_OF[symbol])
    if symbol == "FLAT":
        df[["Open", "High", "Low", "Close"]] = 100.0
    return df


def test_end_to_end_run_writes_manifest_results_and_report(tmp_path):
    lines = []
    d = run(CONFIG, loader=loader, out_dir=tmp_path / "r", progress=lines.append)
    rows = list(csv.DictReader((d / "results.csv").open(encoding="utf-8")))
    assert list(rows[0]) == ["idea_id", "template", "params_json", "symbol", "timeframe", "segment", "net_return",
                             "sharpe_bar", "n_trades", "hit_rate", "max_drawdown", "stage_reached", "reason"]
    assert {r["symbol"] for r in rows} == {"AAA", "BBB", "CCC"}
    m = json.loads((d / "manifest.json").read_text())
    assert m["n_ideas"] == 40 and m["finished"] and m["null"]["n_null"] == 4
    assert sum("chunk" in x and "already" not in x for x in lines) == 4
    rep = write_report(d).read_text(encoding="utf-8")
    assert "**Verdict:" in rep and "## Limits" in rep and "fee 0.10%" in rep


def test_interrupted_run_resumes_to_identical_results(tmp_path):
    def boom(msg):
        if "chunk 1/" in msg:
            raise RuntimeError("killed after chunk 1")

    with pytest.raises(RuntimeError, match="killed"):
        run(CONFIG, loader=loader, out_dir=tmp_path / "a", progress=boom)
    assert not (tmp_path / "a" / "results.csv").exists()
    assert (tmp_path / "a" / "chunks.done").read_text().split() == ["1h:0"]
    lines = []
    run(CONFIG, loader=loader, out_dir=tmp_path / "a", progress=lines.append)
    assert any("chunk 1/4 already done" in x for x in lines)
    run(CONFIG, loader=loader, out_dir=tmp_path / "b", progress=lambda m: None)
    assert (tmp_path / "a" / "results.csv").read_bytes() == (tmp_path / "b" / "results.csv").read_bytes()
    assert json.loads((tmp_path / "b" / "manifest.json").read_text())["holdout_prior_runs"] == 1  # run a used the same data


def test_short_and_flat_symbols_are_skipped_with_reason(tmp_path):
    cfg = {**CONFIG, "symbols": ["AAA", "SHORT", "FLAT"]}
    m = json.loads((run(cfg, loader=loader, out_dir=tmp_path / "r", progress=lambda m: None) / "manifest.json").read_text())
    reasons = {s["symbol"]: s["reason"] for s in m["skipped"]}
    assert reasons["SHORT"].startswith("only 300 bars") and reasons["FLAT"].startswith("flat close")
    assert m["observed"]["symbols"] == 1


def test_no_result_is_written_without_provenance(tmp_path):
    d = run(CONFIG, loader=loader, out_dir=tmp_path / "r", progress=lambda m: None)
    m = json.loads((d / "manifest.json").read_text())
    assert set(m["data_sha1"]) == {f"{s}|1h" for s in CONFIG["symbols"]} and all(len(h) == 40 for h in m["data_sha1"].values())
    assert m["seed"] == 5 and m["git_sha"] and m["thresholds"]["min_trades"] == 30 and m["cost"]["fee"] == 0.001
    from core.lab.runner import _write_results
    (tmp_path / "empty").mkdir()
    with pytest.raises(RuntimeError, match="without a manifest"):
        _write_results(tmp_path / "empty", {})


def test_verdict_says_no_edge_when_nothing_survives_and_lists_observations(tmp_path):
    d = run(CONFIG, loader=loader, out_dir=tmp_path / "r", progress=lambda m: None)
    m = json.loads((d / "manifest.json").read_text())
    assert m["candidates"] == []
    line = next(x for x in write_report(d).read_text(encoding="utf-8").splitlines() if x.startswith("**Verdict"))
    assert line.startswith("**Verdict: NO EDGE FOUND (observed: 3 symbols, 1800 bars, ")


def _verdict(tmp_path, n_ideas, templates, k3, n_null):
    d = run(CONFIG, loader=loader, out_dir=tmp_path / "r", progress=lambda m: None)
    m = json.loads((d / "manifest.json").read_text())
    det = [{"idea_id": str(i), "template": t, "params": {}, "dsr": 0.97, "holdout_net_return_pooled": 0.05, "holdout_trades": 12}
           for i, t in enumerate(templates)]
    m.update(n_ideas=n_ideas, candidates=[x["idea_id"] for x in det], candidate_details=det,
             null={"n_null": n_null // 2, "n_pooled": n_null, "seed": 5, "pass_counts": {"3": k3}, "pass_rate_by_stage": {"3": k3 / n_null},
                   "by_kind": {}})
    (d / "manifest.json").write_text(json.dumps(m))
    return next(x for x in write_report(d).read_text(encoding="utf-8").splitlines() if x.startswith("**Verdict"))


def test_verdict_uses_the_wilson_upper_bound_of_the_null_not_its_raw_rate(tmp_path):
    two = ["sma_cross", "rsi_reversion"] * 5  # 10 survivors of 100 ideas = 10 %
    # 0 null passes out of 20 (raw rate 0, upper bound 16.1 %): not enough -> NO EDGE with the bound stated
    assert "NO EDGE FOUND" in _verdict(tmp_path, 100, two, 0, 20)
    assert "upper 95% bound 16.11%" in _verdict(tmp_path / "b", 100, two, 0, 20)
    # 0 of 400 (upper bound 0.95 %) + margin 2 % < 10 % -> EDGE
    assert "EDGE FOUND (10 candidates from 2 templates" in _verdict(tmp_path / "c", 100, two, 0, 400)


def test_one_template_cluster_is_not_an_edge_even_when_the_margin_is_met(tmp_path):
    line = _verdict(tmp_path, 100, ["sma_cross"] * 60, 0, 400)
    assert line.startswith("**Verdict: NO EDGE FOUND") and "only 1 distinct template" in line


def test_cli_doctor_runs_without_network(monkeypatch, capsys):
    def no_net(*a, **k):
        raise AssertionError("doctor touched the network")

    monkeypatch.setattr(socket, "socket", no_net)
    spec = importlib.util.spec_from_file_location("lab_cli", T03_ROOT / "scripts" / "lab.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.main(["doctor"]) == 0
    out = capsys.readouterr().out
    assert "config: ok" in out and "disk free" in out


def test_deep_timeframe_uses_the_screens_all_ideas_variance_scaled(tmp_path):
    cfg = {**CONFIG, "timeframes": ["15m", "1h"], "null_samples": 0}
    m = json.loads((run(cfg, loader=loader, out_dir=tmp_path / "r", progress=lambda m: None) / "manifest.json").read_text())
    assert m["timeframes"] == ["1h", "15m"] and m["trial_variance"]["1h"] > 0
    assert m["trial_variance"]["15m"] == pytest.approx(m["trial_variance"]["1h"] * 0.25)  # 900 s / 3600 s


def test_resume_refuses_a_stale_manifest_and_names_what_differs(tmp_path):
    d = run(CONFIG, loader=loader, out_dir=tmp_path / "r", progress=lambda m: None)
    orig = (d / "manifest.json").read_text()
    tampers = {"thresholds": lambda m: m["thresholds"].update(min_trades=31), "git_sha": lambda m: m.update(git_sha="other"),
               "ideas_sha1": lambda m: m.update(ideas_sha1="other"), "cost": lambda m: m["cost"].update(fee=0.5),
               "data_sha1": lambda m: m["data_sha1"].update({"AAA|1h": "0" * 40})}
    for key, tamper in tampers.items():
        m = json.loads(orig)
        tamper(m)
        (d / "manifest.json").write_text(json.dumps(m))
        with pytest.raises(ValueError, match=f"cannot resume.*{key}"):
            run(CONFIG, loader=loader, out_dir=d, progress=lambda m: None)
    run(CONFIG, loader=loader, out_dir=d, resume=False, progress=lambda m: None)  # fresh start is allowed


def test_resume_keeps_the_original_start_time(tmp_path):
    t1, t2 = datetime(2026, 1, 1, tzinfo=timezone.utc), datetime(2026, 2, 2, tzinfo=timezone.utc)
    d = run(CONFIG, loader=loader, out_dir=tmp_path / "r", progress=lambda m: None, now=t1)
    run(CONFIG, loader=loader, out_dir=d, progress=lambda m: None, now=t2)
    m = json.loads((d / "manifest.json").read_text())
    assert m["started"] == t1.isoformat() and m["finished"] == t2.isoformat()


def test_torn_trailing_line_in_evals_is_skipped_on_resume(tmp_path):
    def boom(msg):
        if "chunk 2/" in msg:
            raise RuntimeError("killed")

    with pytest.raises(RuntimeError):
        run(CONFIG, loader=loader, out_dir=tmp_path / "a", progress=boom)
    with open(tmp_path / "a" / "evals.jsonl", "a", encoding="utf-8") as f:
        f.write('{"chunk": "1h:2", "results": [{"idea_id": ')  # a kill in the middle of a write
    run(CONFIG, loader=loader, out_dir=tmp_path / "a", progress=lambda m: None)
    run(CONFIG, loader=loader, out_dir=tmp_path / "b", progress=lambda m: None)
    assert (tmp_path / "a" / "results.csv").read_bytes() == (tmp_path / "b" / "results.csv").read_bytes()
