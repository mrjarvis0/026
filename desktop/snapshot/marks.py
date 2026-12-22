"""Marks for the Market chart: A009's structure on the last 300 finished candles, with what the study measured for that timeframe."""
import json


def _read(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def evidence(root, tf):
    study = _read(root / "research" / "fvg" / "results.json").get(tf, {})
    trade = _read(root / "research" / "fvg" / "results_trade.json").get("old", {}).get(tf, {}).get("all", {}).get("2R")
    return {"gap": study.get("gap"), "level": study.get("level"), "trade": trade}


def snapshot(root, args, latest=None):
    if latest is None:
        from agents.A009_Technical_Pattern_Intelligence.cli import latest
    out = latest(str(args["symbol"]).replace("/", ""), str(args["tf"]))
    return {**out, "evidence": evidence(root, out["tf"])}
