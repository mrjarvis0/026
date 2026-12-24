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
        elif name == "events":
            from . import events
            args = json.loads(argv[2]) if len(argv) > 2 else {}
            out = events.snapshot(ROOT, time.time(), window_h=int(args.get("windowH", 24)), include_us=bool(args.get("includeUs")))
        elif name == "home":
            from . import home
            out = home.snapshot(ROOT, time.time())
        elif name == "journal":
            from . import bench, journal
            now = time.time()
            mine = journal.rows(ROOT)
            out = {"asOf": now, "mine": mine, "bench": bench.snapshot(ROOT, now)}
        elif name == "journal-add":
            from . import journal
            out = {"id": journal.add(ROOT, json.loads(argv[2]))}  # ValueError text goes to the form as is
        elif name == "marks":
            sys.path.insert(0, str(ROOT))  # A009 lives under agents/
            from . import marks
            out = marks.snapshot(ROOT, json.loads(argv[2]))
        elif name in ("rules", "rulebook"):
            sys.path.insert(0, str(ROOT))
            from . import rules
            out = rules.now(json.loads(argv[2])) if name == "rules" else rules.book(ROOT)
        elif name == "setups":
            sys.path.insert(0, str(ROOT))  # the rules live in research/setups, where they were measured
            from . import setups
            out = setups.snapshot(ROOT, json.loads(argv[2])["market"], time.time())
        elif name == "t01rules":
            from . import t01rules
            out = t01rules.snapshot(ROOT, json.loads(argv[2]))
        else:
            out = {"error": f"unknown snapshot {name!r}"}
    except Exception as exc:  # noqa: BLE001 - the caller needs a message, never a traceback
        out = {"error": f"{type(exc).__name__}: {exc}"}
    sys.stdout.write(json.dumps(out))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
