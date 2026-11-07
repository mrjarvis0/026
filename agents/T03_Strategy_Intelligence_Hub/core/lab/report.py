"""Idea Lab report: ``report.md`` from a finished run's manifest and results."""
from __future__ import annotations

import json
from pathlib import Path

from .stats import wilson_upper

LIMITS = [
    "Exits are position-based only: ATR stops/targets (T01) are not modelled.",
    "About two years of one market: one regime, no claim about any other.",
    "All funnel thresholds are starting values with no measured error rate (see Thresholds).",
    "Symbols are highly correlated, so the 60 %-of-symbols test is closer to ONE test than N; symbols are averaged per bar, not stacked.",
    "Survivorship / hindsight: `top20` is resolved at run time from CURRENT volume, so the past is chosen with hindsight; "
    "long-only drift in a rising market is positively biased.",
    "The null draws random entries independently per symbol (cross-symbol correlation is not reproduced for that null); "
    "the shuffle null keeps it. Near-duplicate parameter settings are not independent: see survivors by template.",
    "Repeat runs on the same data reuse the same final holdout; see `holdout_prior_runs` in the manifest.",
    "results.csv only exists after a completed run (resume state is evals.jsonl + chunks.done).",
    "Long-only spot; costs are the fee + slippage per side shown above, nothing else (no funding, no market impact).",
    "Survivors are labelled `candidate` only. The lab recommends nothing and trades nothing; promoting any "
    "detector to VALIDATED stays a human decision (AGENTS.md section 10).",
]


def survivors_by_template(m: dict) -> dict[str, int]:
    out: dict[str, int] = {}
    for d in m.get("candidate_details", []):
        out[d["template"]] = out.get(d["template"], 0) + 1
    return dict(sorted(out.items(), key=lambda kv: (-kv[1], kv[0])))


def verdict(m: dict) -> str:
    """EDGE FOUND only if survivors/ideas beats the UPPER 95 % Wilson bound of the null stage-3 pass rate by
    ``null_margin`` AND the survivors come from >= ``min_template_clusters`` distinct templates."""
    n_ideas, cands = m["n_ideas"], m.get("candidates", [])
    obs, th = m["observed"], m["thresholds"]
    null = m.get("null") or {}
    k3, n_null = (null.get("pass_counts") or {}).get("3"), null.get("n_pooled")
    by_t = survivors_by_template(m)
    upper = wilson_upper(k3, n_null) if k3 is not None and n_null else None
    if cands and upper is not None and len(cands) / n_ideas > upper + th["null_margin"]             and len(by_t) >= th["min_template_clusters"]:
        return (f"EDGE FOUND ({len(cands)} candidates from {len(by_t)} templates; null stage-3 pass rate "
                f"{k3 / n_null:.1%}, upper 95% bound {upper:.1%})")
    why = ""
    if cands and upper is None:
        why = f" {len(cands)} candidate(s) survived but the null calibration was not run, so no edge is claimed."
    elif cands and len(cands) / n_ideas <= upper + th["null_margin"]:
        why = (f" {len(cands)} candidate(s) of {n_ideas} ideas ({len(cands) / n_ideas:.2%}) do not exceed the upper 95% bound "
               f"{upper:.2%} of the null stage-3 pass rate ({k3}/{n_null}) by the margin {th['null_margin']:.0%}.")
    elif cands:
        why = (f" {len(cands)} candidate(s) come from only {len(by_t)} distinct template(s) "
               f"(< min_template_clusters {th['min_template_clusters']}): near-duplicate settings are one finding, not many.")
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
                 f"(pooled over {null['n_pooled']}): {json.dumps(null['pass_rate_by_stage'])}, counts {json.dumps(null['pass_counts'])}; "
                 f"by kind: {json.dumps(null['by_kind'])}")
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
    by_t = survivors_by_template(m)
    L += ["", "Survivors by template: " + (", ".join(f"{t} {n}" for t, n in by_t.items()) or "none"),
          f"Earlier runs on the same data (same holdout reused): {m.get('holdout_prior_runs', 'unknown')}"]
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
