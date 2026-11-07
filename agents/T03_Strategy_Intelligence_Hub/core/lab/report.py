"""Idea Lab report: ``report.md`` from a finished run's manifest and results."""
from __future__ import annotations

import json
from pathlib import Path

LIMITS = [
    "Exits are position-based only: ATR stops/targets (T01) are not modelled.",
    "About two years of one market: one regime, no claim about any other.",
    "All funnel thresholds are starting values with no measured error rate (see Thresholds).",
    "Long-only spot; costs are the fee + slippage per side shown above, nothing else (no funding, no market impact).",
    "Survivors are labelled `candidate` only. The lab recommends nothing and trades nothing; promoting any "
    "detector to VALIDATED stays a human decision (AGENTS.md section 10).",
]


def verdict(m: dict) -> str:
    n_ideas, cands = m["n_ideas"], m.get("candidates", [])
    obs = m["observed"]
    null = (m.get("null") or {}).get("pass_rate_by_stage", {})
    null3 = null.get("3", null.get(3))
    margin = m["thresholds"]["null_margin"]
    if cands and null3 is not None and len(cands) / n_ideas > null3 + margin:
        return f"EDGE FOUND ({len(cands)} candidates; null pass rate {null3:.1%})"
    why = ""
    if cands and null3 is None:
        why = f" {len(cands)} candidate(s) survived but the null calibration was not run, so no edge is claimed."
    elif cands:
        why = (f" {len(cands)} candidate(s) of {n_ideas} ideas ({len(cands) / n_ideas:.2%}) do not exceed the null "
               f"stage-3 pass rate {null3:.2%} by the margin {margin:.0%}.")
    return (f"NO EDGE FOUND (observed: {obs['symbols']} symbols, {obs['bars']} bars, "
            f"{obs['period'][0][:10]} to {obs['period'][1][:10]}){why}")


def write_report(run_dir: Path) -> Path:
    run_dir = Path(run_dir)
    m = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
    if not m.get("finished") or not (run_dir / "results.csv").exists():
        raise ValueError(f"run {run_dir.name} is not finished (no results.csv / finish time): resume it first")
    c = m["cost"]
    L = [f"# Idea Lab report: {m['run_id']}", "", f"**Verdict: {verdict(m)}**", "",
         f"- Cost model: fee {c['fee']:.2%} + slippage {c['slippage']:.2%} per side ({c['model']})",
         f"- Ideas screened: {m['n_ideas']} | seed {m['seed']} | code {m['git_sha']}",
         f"- Symbols: {', '.join(m['symbols'])} | timeframes (screen first): {', '.join(m['timeframes'])}",
         f"- Period requested: {m['start']} to {m['end']} | run {m['started']} to {m['finished']}", "",
         "## Funnel", "", "| timeframe | evaluated | stage 1 | stage 2 | stage 3 | stage 4 (holdout, final tf only) |",
         "|---|---|---|---|---|---|"]
    for tf, s in m["stage_counts"].items():
        L.append(f"| {tf} | {s['evaluated']} | {s['1']} | {s['2']} | {s['3']} | {s['4']} |")
    L += ["", "Stages stated: " + "; ".join(m["stages"]) + ".", "", "## Null calibration", ""]
    null = m.get("null")
    if null:
        L.append(f"{null['n_null']} sampled ideas per null kind, seed {null['seed']}; share passing each stage "
                 f"(pooled): {json.dumps(null['pass_rate_by_stage'])}; by kind: {json.dumps(null['by_kind'])}")
    else:
        L.append("Not run (null_samples = 0): no edge can be claimed without it.")
    L += ["", "## Candidates (survived stage 4; label `candidate`, maturity `implemented`)", ""]
    if m["candidate_details"]:
        L += ["| idea | template | params | deflated Sharpe | holdout net return | holdout trades |", "|---|---|---|---|---|---|"]
        for d in m["candidate_details"][:10]:
            L.append(f"| {d['idea_id']} | {d['template']} | {json.dumps(d['params'], sort_keys=True)} | {d['dsr']:.3f} "
                     f"| {d['holdout_net_return_pooled']:.2%} | {d['holdout_trades']} |")
    else:
        L.append("None.")
    L += ["", "## Skipped symbols", ""]
    L += [f"- {s['symbol']} {s['timeframe']}: {s['reason']}" for s in m["skipped"]] or ["None."]
    L += ["", "## Data gaps (missing bars are reported, never filled)", ""]
    for key, ct in m["continuity"].items():
        L.append(f"- {key}: {ct['present']} of {ct['expected']} bars present, {ct['missing']} missing in {ct['n_gaps']} gap(s)")
    L += ["", "## Thresholds (starting values, unmeasured)", "", f"`{json.dumps(m['thresholds'], sort_keys=True)}`", "",
          "## Limits", ""] + [f"- {x}" for x in LIMITS]
    out = run_dir / "report.md"
    out.write_text("\n".join(L) + "\n", encoding="utf-8")
    return out
