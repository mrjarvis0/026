"""python -m agents.A009_Technical_Pattern_Intelligence.cli flow   ->   writes data/home/flow.json and data/home/toptraders.json (read-only public data)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def main(argv: list[str]) -> int:
    if len(argv) < 2 or argv[1] != "flow":
        print(__doc__)
        return 2
    from .flow.collector import collect
    try:
        print("[A009] flow:", json.dumps(collect(ROOT)))
        return 0
    except OSError as exc:  # the one fetch everything depends on failed (Binance tickers); the old files stay as they were
        print(f"[A009] flow failed: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
