"""A013 CLI. Run from the repo root:

    python -m agents.A013_Arbitrage_Detection_Intelligence.cli doctor
"""
from __future__ import annotations

import argparse
import os

from agents.A013_Arbitrage_Detection_Intelligence.core import config


def doctor(live: bool = False) -> int:
    if live:
        print("[A013] doctor --live: not available yet")
        return 1
    cfg = config.load()
    exchanges, watch_only = cfg.get("exchanges") or {}, cfg.get("watch_only") or []
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    writable = os.access(config.DATA_DIR, os.W_OK)
    print(f"[A013] verifiable exchanges : {list(exchanges)}")
    print(f"[A013] watch-only exchanges : {watch_only}")
    print(f"[A013] data dir writable    : {writable} ({config.DATA_DIR})")
    ok = bool(exchanges) and bool(watch_only) and writable
    print("[A013] doctor:", "OK" if ok else "FAIL")
    return 0 if ok else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="a013")
    sub = parser.add_subparsers(dest="cmd", required=True)
    doc = sub.add_parser("doctor", help="check config and the data directory")
    doc.add_argument("--live", action="store_true", help="also check that the exchanges answer (network)")
    args = parser.parse_args(argv)
    if args.cmd == "doctor":
        return doctor(live=args.live)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
