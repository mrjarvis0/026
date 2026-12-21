"""python -m snapshot <name>  ->  one JSON object on stdout. Always exit 0: a failure is {"error": ...}, which the app shows in that panel only."""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def main(argv: list[str]) -> int:
    name = argv[1] if len(argv) > 1 else ""
    try:
        if name == "agents":
            from . import agents
            out = agents.snapshot(ROOT, time.time())
        else:
            out = {"error": f"unknown snapshot {name!r}"}
    except Exception as exc:  # noqa: BLE001 - the caller needs a message, never a traceback
        out = {"error": f"{type(exc).__name__}: {exc}"}
    sys.stdout.write(json.dumps(out))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
