"""Idea Lab runner: chunked, resumable, provenance-first.

Timeframes run coarse -> fine: the coarsest is the SCREEN (every idea), each finer one is a DEEP pass over
only the ideas that passed stage 2 on the previous one. Per timeframe: ``evaluate`` (stages 1-2) in chunks,
then ``finalize`` (stage 3, and stage 4 holdout on the FINAL timeframe only) once every chunk is done.

Files in the run directory:
  manifest.json  written FIRST (data hashes, seed, git SHA, thresholds, ...), updated at the end
  evals.jsonl    one line per finished chunk (stage 1-2 results) -- the resumable state
  chunks.done    ids of finished chunks (a chunk counts only if listed here)
  results.csv    derived from evals.jsonl after the last chunk; row order is deterministic
n_trials for the deflated Sharpe is the number of ideas screened in the run.
"""
from __future__ import annotations

import csv
import dataclasses
import hashlib
import io
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

import pandas as pd

from ..config import DATA_DIR, HUB_ROOT
from . import data as lab_data
from .ideas import Idea, generate
from .null import calibrate
from .select import FunnelConfig, IdeaResult, deep_variance, evaluate, finalize, load_config, trial_variance

RUNS_DIR: Path = DATA_DIR / "research" / "runs"
MIN_BARS = 400
SEGMENTS = ("train", "validation")
COLUMNS = ["idea_id", "template", "params_json", "symbol", "timeframe", "segment", "net_return", "sharpe_bar",
           "n_trades", "hit_rate", "max_drawdown", "stage_reached", "reason"]


def run_id_for(config: dict) -> str:
    return "run-" + hashlib.sha1(json.dumps(config, sort_keys=True, default=str).encode()).hexdigest()[:10]


def git_sha() -> str:
    try:
        out = subprocess.run(["git", "rev-parse", "HEAD"], cwd=HUB_ROOT, capture_output=True, text=True, timeout=10)
        return out.stdout.strip() if out.returncode == 0 and out.stdout.strip() else "unknown"
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def _frame_sha1(df: pd.DataFrame) -> str:
    return hashlib.sha1(pd.util.hash_pandas_object(df, index=True).to_numpy().tobytes()).hexdigest()


def load_frames(config: dict, tf: str, loader: Callable | None):
    """(frames, skipped, data_sha1, continuity, ranges) for one timeframe. Nothing is filled or repaired."""
    frames, skipped, shas, cont, rng = {}, [], {}, {}, {}
    for sym in config["symbols"]:
        if loader is None:
            path = lab_data.ensure_klines(sym, tf, config["start"], config["end"])
            df, sha = lab_data.load(sym, tf), lab_data.file_sha1(path)
        else:
            df = loader(sym, tf)
            sha = _frame_sha1(df)
        key = f"{sym}|{tf}"
        shas[key], cont[key] = sha, lab_data.continuity(df, tf)
        if len(df):
            rng[key] = [df.index[0].strftime("%Y-%m-%dT%H:%M:%SZ"), df.index[-1].strftime("%Y-%m-%dT%H:%M:%SZ"), len(df)]
        if len(df) < MIN_BARS:
            skipped.append({"symbol": sym, "timeframe": tf, "reason": f"only {len(df)} bars (< {MIN_BARS})"})
        elif float(df["Close"].pct_change().dropna().std()) == 0.0:
            skipped.append({"symbol": sym, "timeframe": tf, "reason": "flat close (std of returns is 0)"})
        else:
            frames[sym] = df
    return frames, skipped, shas, cont, rng


# ------------------------------------------------------------------- (de)serialisation
def _dump(r: IdeaResult) -> dict:
    return {"idea_id": r.idea_id, "per_symbol": r.per_symbol, "stage_reached": r.stage_reached, "reason": r.reason,
            "sr_pooled": r.sr_pooled, "n_obs": r.n_obs, "skew": r.skew, "kurt": r.kurt,
            "net_return_pooled": r.net_return_pooled, "n_trades_validation": r.n_trades_validation, "subfold_returns": r.subfold_returns}


def _load(d: dict, by_id: dict[str, Idea]) -> IdeaResult:
    return IdeaResult(d["idea_id"], d["per_symbol"], d["stage_reached"], d["reason"], None, None, d["sr_pooled"],
                      d["n_obs"], d["skew"], d["kurt"], d["net_return_pooled"], d["n_trades_validation"], d["subfold_returns"], by_id[d["idea_id"]])


def _read_state(run_dir: Path) -> tuple[set[str], dict[str, list[dict]]]:
    done_f, ev_f = run_dir / "chunks.done", run_dir / "evals.jsonl"
    done = set(done_f.read_text(encoding="utf-8").split()) if done_f.exists() else set()
    evals: dict[str, list[dict]] = {}
    if ev_f.exists():
        lines = [x for x in ev_f.read_text(encoding="utf-8", errors="replace").splitlines() if x.strip()]
        for n, line in enumerate(lines):
            try:
                rec = json.loads(line)
            except ValueError:
                if n == len(lines) - 1:  # a kill during the last write: that chunk is not in chunks.done, it re-runs
                    continue
                raise
            if rec["chunk"] in done:
                evals[rec["chunk"]] = rec["results"]  # a re-run chunk replaces its earlier line
    return done, evals


# ------------------------------------------------------------------------- results.csv
def _rows(tf: str, r: IdeaResult):
    head = [r.idea_id, r.idea.template, json.dumps(dict(r.idea.params), sort_keys=True)]
    tail = [r.stage_reached, r.reason]
    for sym, d in r.per_symbol.items():
        if "skipped" in d:
            yield head + [sym, tf, "skipped"] + [None] * 5 + [r.stage_reached, d["skipped"]]
            continue
        for seg in SEGMENTS:
            s = d[seg]
            yield head + [sym, tf, seg, s["net_return"], s["sharpe_bar"], s["n_trades"], s["hit_rate"], s["max_drawdown"]] + tail
    if r.holdout:
        for sym, s in r.holdout["per_symbol"].items():
            if "skipped" in s:
                yield head + [sym, tf, "skipped"] + [None] * 5 + tail
            else:
                yield head + [sym, tf, "holdout", s["net_return"], s["sharpe_bar"], s["n_trades"], s["hit_rate"], s["max_drawdown"]] + tail


def _write_results(run_dir: Path, final: dict[str, list[IdeaResult]]) -> None:
    if not (run_dir / "manifest.json").exists():  # provenance first: never write results without it
        raise RuntimeError(f"refusing to write results without a manifest in {run_dir}")
    buf = io.StringIO(newline="")
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(COLUMNS)
    for tf, results in final.items():
        for r in results:
            w.writerows(["" if v is None else v for v in row] for row in _rows(tf, r))
    (run_dir / "results.csv").write_bytes(buf.getvalue().encode("utf-8"))


def _prior_runs(run_dir: Path, shas: dict) -> int:
    """Other run directories next to this one that used the same data (and so the same final holdout)."""
    n = 0
    for d in run_dir.parent.iterdir() if run_dir.parent.exists() else []:
        mf = d / "manifest.json"
        if d != run_dir and mf.exists():
            try:
                n += json.loads(mf.read_text(encoding="utf-8")).get("data_sha1") == shas
            except (OSError, ValueError):
                pass
    return n


# ------------------------------------------------------------------------------- run
def run(config: dict, *, loader: Callable | None = None, out_dir: Path | None = None, resume: bool = True,
        progress: Callable[[str], None] = print, now: datetime | None = None) -> Path:
    """Run the funnel described by ``config`` and return the run directory.

    ``config``: symbols, timeframes, start, end, templates?, max_ideas?, chunk (250), seed, null_samples (200 per kind).
    ``loader(symbol, tf) -> DataFrame`` replaces the Binance cache (tests inject one).
    """
    cfg = load_config()
    tfs = sorted(config["timeframes"], key=lambda t: -lab_data.TF_SECONDS[t])  # coarse -> fine (validates names)
    seed, chunk = int(config.get("seed", 0)), int(config.get("chunk", 250))
    if chunk < 1:
        raise ValueError(f"chunk must be >= 1, got {chunk}")
    ideas = generate(config)
    by_id = {i.id: i for i in ideas}
    run_dir = Path(out_dir) if out_dir else RUNS_DIR / run_id_for(config)
    run_dir.mkdir(parents=True, exist_ok=True)
    started = now or datetime.now(timezone.utc)

    frames_by_tf, skipped, shas, cont, ranges = {}, [], {}, {}, {}
    for tf in tfs:
        fr, sk, sh, ct, rg = load_frames(config, tf, loader)
        if not fr:
            raise ValueError(f"no usable symbol for {tf}: " + "; ".join(f"{s['symbol']}: {s['reason']}" for s in sk))
        frames_by_tf[tf] = fr
        skipped += sk
        shas.update(sh), cont.update(ct), ranges.update(rg)

    manifest = {
        "run_id": run_dir.name, "symbols": config["symbols"], "timeframes": tfs, "start": config["start"],
        "end": config["end"], "ranges": ranges, "data_sha1": shas, "continuity": cont,
        "cost": {"fee": cfg.fee, "slippage": cfg.slippage, "model": "per side, on turnover; position applied next bar"},
        "thresholds": dataclasses.asdict(cfg), "n_ideas": len(ideas),
        "ideas_sha1": hashlib.sha1(",".join(by_id).encode()).hexdigest(),
        "holdout_prior_runs": _prior_runs(run_dir, shas), "seed": seed, "git_sha": git_sha(),
        "started": started.isoformat(), "finished": None, "config": config, "skipped": skipped,
        "stages": [f"screen on {tfs[0]}: all ideas"] + [f"deep on {t}: only ideas that passed stage 2 on the previous timeframe"
                                                         for t in tfs[1:]],
    }
    old_mf = run_dir / "manifest.json"
    if resume and old_mf.exists():  # saved chunks are only valid for the same code, ideas, costs, thresholds and data
        prev = json.loads(old_mf.read_text(encoding="utf-8"))
        same = lambda a, b: json.dumps(a, sort_keys=True, default=str) == json.dumps(b, sort_keys=True, default=str)  # noqa: E731
        diff = [k for k in ("config", "data_sha1", "thresholds", "git_sha", "ideas_sha1", "cost") if not same(prev.get(k), manifest[k])]
        if diff:
            raise ValueError(f"cannot resume {run_dir}: {', '.join(diff)} differ from the stored manifest; "
                             "use resume=False or another out_dir")
        manifest["started"] = prev["started"]  # a resumed run keeps its original start time
    old_mf.write_text(json.dumps(manifest, indent=1, sort_keys=True), encoding="utf-8")

    if not resume:
        for f in ("chunks.done", "evals.jsonl", "results.csv"):
            (run_dir / f).unlink(missing_ok=True)
    done, evals = _read_state(run_dir)

    final: dict[str, list[IdeaResult]] = {}
    stage_counts: dict[str, dict] = {}
    todo, var_screen, trial_var = ideas, None, {}
    for ti, tf in enumerate(tfs):
        frames, chunks = frames_by_tf[tf], [todo[i:i + chunk] for i in range(0, len(todo), chunk)]
        evaluated: list[IdeaResult] = []
        for k, batch in enumerate(chunks):
            cid = f"{tf}:{k}"
            if cid in done and cid in evals:
                progress(f"[{tf}] chunk {k + 1}/{len(chunks)} already done")
            else:
                recs = [_dump(evaluate(i, frames, cfg)) for i in batch]
                with open(run_dir / "evals.jsonl", "a", encoding="utf-8") as f:
                    f.write(json.dumps({"chunk": cid, "results": recs}) + "\n")
                with open(run_dir / "chunks.done", "a", encoding="utf-8") as f:
                    f.write(cid + "\n")
                evals[cid] = recs
                progress(f"[{tf}] chunk {k + 1}/{len(chunks)} ({len(batch)} ideas)")
            evaluated += [_load(d, by_id) for d in evals[cid]]
        if ti == 0:  # the Sharpe variance is over ALL ideas screened, carried to deeper timeframes in their units
            var_screen = var = trial_variance(evaluated)
        else:
            var = deep_variance(var_screen, tfs[0], tf)
        trial_var[tf] = var
        last = ti == len(tfs) - 1
        final[tf] = [finalize(r, frames, cfg, n_trials=len(ideas), var_sr_trials=var, holdout=last) for r in evaluated]
        stage_counts[tf] = {"evaluated": len(evaluated),
                            **{str(s): sum(r.stage_reached >= s for r in final[tf]) for s in (1, 2, 3, 4)}}
        todo = [r.idea for r in evaluated if r.stage_reached >= 2]  # deep pass input for the next timeframe

    _write_results(run_dir, final)
    last_tf = tfs[-1]
    cands = [r for r in final[last_tf] if r.stage_reached == 4]
    cands.sort(key=lambda r: (-(r.dsr or 0.0), r.idea_id))
    null = None
    if int(config.get("null_samples", 200)) > 0:  # per kind; same screen-then-deep path and variance rule as the real run
        null = calibrate(ideas, [(tf, frames_by_tf[tf]) for tf in tfs], cfg, n_null=int(config.get("null_samples", 200)), seed=seed)
        for k in ("pass_rate_by_stage", "pass_counts"):
            null[k] = {str(s): v for s, v in null[k].items()}
    used = frames_by_tf[last_tf]
    manifest.update({
        "finished": (now or datetime.now(timezone.utc)).isoformat(), "stage_counts": stage_counts, "trial_variance": trial_var, "null": null,
        "candidates": [r.idea_id for r in cands],
        "candidate_details": [{"idea_id": r.idea_id, "template": r.idea.template, "params": dict(r.idea.params),
                               "dsr": r.dsr, "holdout_net_return_pooled": r.holdout["net_return_pooled"],
                               "holdout_trades": r.holdout["n_trades"]} for r in cands],
        "observed": {"timeframe": last_tf, "symbols": len(used), "bars": int(sum(len(d) for d in used.values())),
                     "period": [str(min(d.index[0] for d in used.values())), str(max(d.index[-1] for d in used.values()))]},
    })
    (run_dir / "manifest.json").write_text(json.dumps(manifest, indent=1, sort_keys=True), encoding="utf-8")
    progress(f"done: {len(cands)} candidate(s) of {len(ideas)} ideas -> {run_dir}")
    return run_dir
