"""python -m agents.T04_Survival_Arena.cli doctor | replay  (paper only, no network)."""
import argparse
from pathlib import Path

from .core.arena import Arena, load_feed
from .core.generations import evolve
from .core.store import Store
from .core.strategies import CHEATERS

HERE = Path(__file__).resolve().parent
DEFAULT_CSV = HERE.parent / "T03_Strategy_Intelligence_Hub/data/crypto_BTC-USDT_1m_354e8b08bc.csv"
DEFAULT_DB = HERE / "data" / "arena.db"


def _line(g: dict) -> str:
    return (f"avg equity {g['avg_equity']:>8.2f}  in profit {g['in_profit']:g}/{g['bots']:g}  "
            f"avg trades {g['avg_trades']:>6.1f}  never traded {g['idle']:g}  dead {g['dead']:g}")


def _evolve(args, store) -> int:
    print(f"PAPER evolution on {args.minutes}m candles. Each generation plays new data; equity starts at 1000 every time.")
    try:
        out = evolve(args.csv, store, args.bots, args.generations, args.bars, args.exam_bars, args.seed,
                     args.start_bar, fresh_runs=args.fresh_runs, minutes=args.minutes, lessons=not args.no_lessons, log=lambda g: print(
                         f"gen {g['generation']:>2}  {_line(g)}  buy and hold {g['buy_and_hold']:.2f}",
                         flush=True))
    except ValueError as e:
        print(e)
        return 1
    exam = out["exam"]
    scores = exam["fresh_scores"]
    print(f"\nExam on unseen data (same window for all; 'fresh' is the mean of {len(scores)} random populations)")
    for name in ("evolved", "fresh"):
        print(f"  {name:<8} {_line(exam[name])}")
    print(f"  do nothing {out['start']:.2f} | buy and hold {exam['buy_and_hold']:.2f}")
    h = exam["evolved"]["herd"]
    print(f"  evolved bots: follow the crowd {h[1]}, go against it {h[-1]}, ignore it {h[0]}")
    gain = exam["evolved"]["avg_equity"] - exam["fresh"]["avg_equity"]
    fewer = exam["evolved"]["avg_trades"] < exam["fresh"]["avg_trades"]
    print(f"  evolved minus fresh: {gain:+.2f}" + ("  (it also trades less, so it pays less fee)" if fewer else ""))
    print(f"  fresh ranged {min(scores):.2f} to {max(scores):.2f}; evolved beat {exam['beaten']} of {len(scores)}")
    print(f"\nDiary saved in {args.db}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="T04 survival arena")
    sub = parser.add_subparsers(dest="cmd", required=True)
    for name in ("doctor", "replay", "evolve"):
        p = sub.add_parser(name)
        p.add_argument("--csv", default=str(DEFAULT_CSV))
        if name != "doctor":
            p.add_argument("--minutes", type=int, default=15, choices=(15, 60), help="candle length (never under 15)")
        if name == "replay":
            p.add_argument("--bars", type=int, default=1440)
            p.add_argument("--bots", type=int, default=50)
            p.add_argument("--seed", type=int, default=0)
            p.add_argument("--db", default=str(DEFAULT_DB))
            p.add_argument("--seed-cheaters", nargs="*", default=[], choices=list(CHEATERS))
        if name == "evolve":
            p.add_argument("--generations", type=int, default=6)
            p.add_argument("--bars", type=int, default=1440, help="candles per generation")
            p.add_argument("--exam-bars", type=int, default=None, help="default 3 x --bars")
            p.add_argument("--start-bar", type=int, default=0, help="where in the price file to begin")
            p.add_argument("--bots", type=int, default=50)
            p.add_argument("--seed", type=int, default=0)
            p.add_argument("--db", default=str(DEFAULT_DB))
            p.add_argument("--fresh-runs", type=int, default=5, help="random populations in the exam")
            p.add_argument("--no-lessons", action="store_true", help="children ignore their parent's mistakes")
    args = parser.parse_args(argv)

    if not Path(args.csv).is_file():
        print(f"price file not found: {args.csv} (pass --csv)")
        return 1
    if args.cmd == "doctor":
        feed = load_feed(args.csv)
        print(f"feed OK: {len(feed)} bars | paper only, no orders")
        return 0 if len(feed) else 1

    Path(args.db).parent.mkdir(parents=True, exist_ok=True)
    store = Store(args.db)
    if args.cmd == "evolve":
        return _evolve(args, store)
    try:
        res = Arena(args.csv, store, population=args.bots, seed=args.seed, minutes=args.minutes).run(args.bars, args.seed_cheaters)
    except ValueError as e:
        print(e)
        return 1
    print(f"{args.minutes}m candles | bars {res['ticks']} | alive {res['alive']} | dead {res['dead']} | "
          f"cheaters killed {res['killed']} | closed trades {res['trades']}")
    print(f"\nLeaderboard (top 10, started at {res['start']:.0f}, PAPER - survival is not proof of skill)")
    for r in res["leaderboard"][:10]:
        print(f"  {r['bot_id']}  {r['strategy']:<15} equity {r['equity']:>8.2f}  "
              f"trades {r['trades']:>4}  fees {r['fees']:>7.2f}{'  (holding)' if r['open'] else ''}")
    up = sum(r["equity"] > res["start"] for r in res["leaderboard"])
    print(f"  in profit: {up} of {args.bots + len(args.seed_cheaters)}")
    print("\nWhy trades ended")
    for cause, n in sorted(res["causes"].items(), key=lambda x: -x[1]):
        print(f"  {n:>6}  {cause}")
    for kind in ("cheat", "death"):
        print(f"\nLast {kind} entries")
        for r in store.diary(kind=kind, limit=3, source=res["source"]):
            print(f"  {r['ts']}  {r['bot_id']} ({r['strategy']}): {r['detail']}")
    print(f"\nDiary saved in {args.db}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
