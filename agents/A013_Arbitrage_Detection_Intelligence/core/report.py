"""Plain-text report of what the recorder saw. Reads the store only."""
from __future__ import annotations

from statistics import median

from agents.A013_Arbitrage_Detection_Intelligence.core.store import Store


def build_report(store: Store, cfg: dict, now: float, hours: float = 24.0) -> str:
    since = now - hours * 3600
    episodes = store.episodes_since(since)
    rejections = store.rejection_totals(since)
    coverage = store.coverage_since(since)
    if not (episodes or rejections or coverage):
        return "no data yet - run the recorder first"

    confirmed = [e for e in episodes if e.confirmed_at is not None]
    profitable = [e for e in confirmed if e.confirm_pnl_usdt is not None and e.confirm_pnl_usdt > 0]
    open_times = [e.closed_at - e.opened_at for e in episodes if e.closed_at is not None]
    lines = [f"A013 report - last {hours:g}h", f"episodes: {len(episodes)} (confirmed {len(confirmed)})"]
    if confirmed:
        lines.append(f"still profitable on confirm book: {len(profitable)} of {len(confirmed)} "
                     f"({100 * len(profitable) / len(confirmed):.0f}%)")
    else:
        lines.append("still profitable on confirm book: n/a (no confirmed episodes)")
    lines.append(f"median open time: {median(open_times):.0f}s" if open_times else "median open time: n/a")

    lines.append("rejections:")
    lines += [f"  {reason}  {count}" for reason, count in sorted(rejections.items(), key=lambda kv: (-kv[1], kv[0]))]
    lines.append("top lanes:")
    for lane in store.top_lanes(now, hours, cfg["lane_min_episodes"], cfg["lane_top_n"]):
        lines.append(f"  {lane.coin} {lane.a}<->{lane.b}  {lane.episodes} episodes  {lane.pnl_usdt:+.2f} USDT")

    cycles = len(coverage)
    seen = {name for _, answered, failed, _ in coverage for name in answered + failed}
    lines.append("coverage:")
    for name in sorted(seen):
        answered = sum(1 for _, ok, _, _ in coverage if name in ok)
        lines.append(f"  {name}  answered {100 * answered / cycles:.0f}% of cycles")
    return "\n".join(lines)
