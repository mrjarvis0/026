"""Marks for the Market chart: A009's structure on the last 300 finished candles, with what the study measured for that timeframe."""
import json


def _read(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


SWEEP_COINS = {"15m": 53, "1h": 200, "4h": 200}  # research/liquidity/PREREGISTRATION.md


def sweep(root, tf):
    """Trading every sweep of a strong level at 2R: both groups of coins together, weighted by their trades."""
    groups = [g["sweep strong r2"] for g in _read(root / "research" / "liquidity" / "results.json").get(tf, {}).values() if "sweep strong r2" in g]
    n = sum(g["n"] for g in groups)
    return {"coins": SWEEP_COINS[tf], "n": n, **{k: round(sum(g[k] * g["n"] for g in groups) / n, 3) for k in ("net", "gross", "gross_fake")}} if n else None


def evidence(root, tf):
    study = _read(root / "research" / "fvg" / "results.json").get(tf, {})
    trade = _read(root / "research" / "fvg" / "results_trade.json").get("old", {}).get(tf, {}).get("all", {}).get("2R")
    return {"gap": study.get("gap"), "level": study.get("level"), "trade": trade, "sweep": sweep(root, tf)}


def snapshot(root, args, latest=None):
    if latest is None:
        from agents.A009_Technical_Pattern_Intelligence.cli import latest
    out = latest(str(args["symbol"]).replace("/", ""), str(args["tf"]), market=str(args.get("market", "spot")))
    return {**out, "evidence": evidence(root, out["tf"])}
