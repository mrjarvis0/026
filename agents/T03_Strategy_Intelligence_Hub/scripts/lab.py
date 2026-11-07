"""Idea Lab CLI: fetch | run | null | report | doctor.

    python scripts/lab.py doctor
    python scripts/lab.py fetch --config lab_run.yaml
    python scripts/lab.py run --config lab_run.yaml [--no-resume] [--out DIR]
    python scripts/lab.py null --config lab_run.yaml
    python scripts/lab.py report <run_id>

Config yaml keys: symbols (list, or ``top20`` = the 24h-volume top-N USDT pairs, resolved now and frozen in the
manifest), timeframes, start, end, templates?, max_ideas?, chunk, seed, null_samples. Runs in the foreground
with a progress line per chunk; background it yourself.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

HUB_ROOT = Path(__file__).resolve().parent.parent
if str(HUB_ROOT) not in sys.path:
    sys.path.insert(0, str(HUB_ROOT))

import yaml  # noqa: E402

from core.lab import data as lab_data  # noqa: E402
from core.lab.ideas import TEMPLATES, generate  # noqa: E402
from core.lab.null import calibrate  # noqa: E402
from core.lab.report import write_report  # noqa: E402
from core.lab.runner import RUNS_DIR, git_sha, load_frames, run  # noqa: E402
from core.lab.select import load_config  # noqa: E402


def _config(path: str) -> dict:
    cfg = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    sy = cfg.get("symbols")
    if isinstance(sy, str) and sy.startswith("top"):
        cfg["symbols"] = lab_data.top_symbols(int(sy[3:] or 20))
    return cfg


def _doctor() -> int:
    ok = True
    try:
        f = load_config()
        print(f"config: ok (min_trades {f.min_trades}, min_symbol_frac {f.min_symbol_frac}, dsr_min {f.dsr_min}, "
              f"null_margin {f.null_margin}, fee {f.fee}, slippage {f.slippage})")
        print(f"ideas: {len(generate({}))} across {len(TEMPLATES)} templates")
    except Exception as e:  # report, do not crash the doctor
        ok = False
        print(f"config: FAIL {e}")
    d = lab_data.KLINES_DIR
    files = list(d.glob("*.csv.gz")) if d.exists() else []
    print(f"klines cache: {len(files)} files, {sum(p.stat().st_size for p in files) / 1e6:.1f} MB at {d}")
    runs = [p for p in RUNS_DIR.iterdir() if p.is_dir()] if RUNS_DIR.exists() else []
    print(f"runs: {len(runs)} at {RUNS_DIR}")
    free = shutil.disk_usage(HUB_ROOT).free
    print(f"disk free: {free / 1e9:.1f} GB | git: {git_sha()[:12]}")
    return 0 if ok else 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="lab.py", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("fetch", "run", "null"):
        p = sub.add_parser(name)
        p.add_argument("--config", required=True)
        if name == "run":
            p.add_argument("--no-resume", action="store_true")
            p.add_argument("--out")
    sub.add_parser("report").add_argument("run_id")
    sub.add_parser("doctor")
    a = ap.parse_args(argv)

    if a.cmd == "doctor":
        return _doctor()
    if a.cmd == "report":
        print(write_report(RUNS_DIR / a.run_id))
        return 0
    cfg = _config(a.config)
    if a.cmd == "fetch":
        for tf in cfg["timeframes"]:
            for sym in cfg["symbols"]:
                print(lab_data.ensure_klines(sym, tf, cfg["start"], cfg["end"]), flush=True)
        return 0
    if a.cmd == "run":
        print(run(cfg, out_dir=Path(a.out) if a.out else None, resume=not a.no_resume, progress=lambda m: print(m, flush=True)))
        return 0
    tfs = sorted(cfg["timeframes"], key=lambda t: -lab_data.TF_SECONDS[t])  # coarse -> fine, like the run
    tf_frames = [(tf, load_frames(cfg, tf, None)[0]) for tf in tfs]
    res = calibrate(generate(cfg), tf_frames, load_config(), n_null=int(cfg.get("null_samples", 200)), seed=int(cfg.get("seed", 0)))
    print(json.dumps(res, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
