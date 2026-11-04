"""CLI + report.  python -m research.nq.run --start 2011-01-01 [--mnq] [--fee 1.5] [--slippage-ticks 2]"""
from __future__ import annotations

import argparse
import dataclasses
import datetime as dt
from pathlib import Path

import numpy as np
import pandas as pd

from .costs import MNQ, NQ, CostModel
from .engine import Result, run
from .strategies import ema_cross, htf_trend

DATA_DIR = Path("data/market/nq_1m")
OUT_DIR = Path("data/research/nq")


def build_report(result: Result, costs: CostModel, bars: pd.DataFrame, strategy: str = "") -> str:
    t, eq = result.trades, result.equity
    daily = eq.resample("1D").last().dropna().diff().fillna(eq.resample("1D").last().dropna())
    sharpe = daily.mean() / daily.std() * np.sqrt(252) if len(daily) > 1 and daily.std() > 0 else float("nan")
    max_dd = float((eq.cummax() - eq).max()) if len(eq) else 0.0
    win = float((t.net > 0).mean()) if len(t) else float("nan")
    lines = [
        "# NQ backtest report", "",
        "## Assumptions (not facts - replace with your broker's real numbers)",
        *([f"- strategy: {strategy}"] if strategy else []),
        *[f"- {k}: {v}" for k, v in dataclasses.asdict(costs).items()],
        f"- bars: {len(bars)}  ({bars.index[0]} -> {bars.index[-1]})" if len(bars) else "- bars: 0", "",
        "## Totals (USD)",
        f"- gross: {result.gross:,.2f}", f"- fees: {result.fees:,.2f}",
        f"- slippage: {result.slippage:,.2f}", f"- net: {result.net:,.2f}",
        f"- trades: {len(t)}  win rate: {win:.1%}", f"- sharpe (daily, ann. sqrt(252)): {sharpe:.2f}",
        f"- max drawdown: {max_dd:,.2f}", "",
        "## Per year (by exit time)", "", "| year | trades | gross | fees | slippage | net |", "|---|---|---|---|---|---|",
    ]
    if len(t):
        for y, g in t.groupby(pd.to_datetime(t.exit_ts, utc=True).dt.year):
            lines.append(f"| {y} | {len(g)} | {g.gross.sum():,.2f} | {g.fees.sum():,.2f} | "
                         f"{g.slippage.sum():,.2f} | {g.net.sum():,.2f} |")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Backtest the sample strategy on stored NQ 1-minute bars.")
    ap.add_argument("--start"), ap.add_argument("--end")
    ap.add_argument("--data-dir", type=Path, default=DATA_DIR)
    ap.add_argument("--out", type=Path, default=OUT_DIR)
    ap.add_argument("--mnq", action="store_true", help="use $2/point MNQ instead of $20/point NQ")
    ap.add_argument("--fee", type=float, help="USD per contract per side")
    ap.add_argument("--slippage-ticks", type=float)
    ap.add_argument("--strategy", choices=["ema", "htf"], default="ema")
    ap.add_argument("--tf", type=int, default=60, help="htf: bar size in minutes")
    ap.add_argument("--fast", type=int, help="EMA length (default 20)")
    ap.add_argument("--slow", type=int, help="EMA length (default 50 for htf, 100 for ema)")
    a = ap.parse_args(argv)

    from .fetch import load_bars   # lazy: keeps databento out of the engine path
    costs = MNQ if a.mnq else NQ
    costs = dataclasses.replace(costs, **{k: v for k, v in
                                          {"fee_per_side": a.fee, "slippage_ticks": a.slippage_ticks}.items()
                                          if v is not None})
    bars = load_bars(a.data_dir, a.start, a.end)
    fast = a.fast or 20
    if a.strategy == "htf":
        slow = a.slow or 50
        strat, label = htf_trend(a.tf, fast, slow), f"htf_trend({a.tf}min, fast={fast}, slow={slow}), long/short"
    else:
        slow = a.slow or 100
        strat, label = ema_cross(fast, slow), f"ema_cross(fast={fast}, slow={slow}) on 1-min bars (toy)"
    result = run(bars, strat, costs)
    text = build_report(result, costs, bars, label)
    out = a.out / dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out.mkdir(parents=True)
    result.trades.to_csv(out / "trades.csv", index=False)
    result.equity.to_csv(out / "equity.csv")
    (out / "report.md").write_text(text, encoding="utf-8")
    print(text, f"\n\nSaved to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
