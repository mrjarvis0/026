"""python -m agents.T04_Survival_Arena.cli doctor | replay  (paper only, no network)."""
import argparse
from pathlib import Path

from .core.arena import Arena, load_feed
from .core.store import Store
from .core.strategies import CHEATERS

HERE = Path(__file__).resolve().parent
DEFAULT_CSV = HERE.parent / "T03_Strategy_Intelligence_Hub/data/crypto_BTC-USDT_1m_354e8b08bc.csv"
DEFAULT_DB = HERE / "data" / "arena.db"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="T04 survival arena")
    sub = parser.add_subparsers(dest="cmd", required=True)
    for name in ("doctor", "replay"):
        p = sub.add_parser(name)
        p.add_argument("--csv", default=str(DEFAULT_CSV))
        if name == "replay":
            p.add_argument("--bars", type=int, default=1440)
            p.add_argument("--bots", type=int, default=50)
            p.add_argument("--seed", type=int, default=0)
            p.add_argument("--db", default=str(DEFAULT_DB))
            p.add_argument("--seed-cheaters", nargs="*", default=[], choices=list(CHEATERS))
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
    res = Arena(args.csv, store, population=args.bots, seed=args.seed).run(args.bars, args.seed_cheaters)
    print(f"bars {res['ticks']} | alive {res['alive']} | dead {res['dead']} | "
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
