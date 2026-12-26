"""python -m agents.A006_Macro_Econ_Intelligence.cli doctor|poll|calendar [--days 14]"""
from __future__ import annotations

import argparse
import sys
import time

from agents.A006_Macro_Econ_Intelligence import agenda, groups, sources


def _line(e: dict) -> str:
    f = [f"{n} {v.get('actual') or '-'} (forecast {v.get('forecast') or '-'}, before {v.get('previous') or '-'})" for n, v in e["figures"].items()]
    return f"{e['at'][:16].replace('T', ' ')}{'' if e['timed'] else ' (time not fixed)'}  {'* ' if e['quiet'] else '  '}{e['title']}" + "".join(f"\n{'':20}{x}" for x in f) + (f"\n{'':20}NOTE {e['note']}" if e["note"] else "")


def doctor() -> int:
    state, now, bad = agenda.load(), time.time(), 0

    def say(ok: bool, what: str) -> None:
        nonlocal bad
        bad += not ok
        print(f"[A006] {'OK  ' if ok else 'BAD '} {what}")
    lists = sources.schedule()
    say(set(lists) <= set(groups.GROUPS), f"official lists typed in config/schedule.yaml: {', '.join(lists)}")
    ends = {k: max(o["days"]) for k, o in lists.items() if k != "rbi"}  # the RBI publishes one year at a time, in March
    soon = [f"{k} until {d}" for k, d in ends.items() if agenda.ts(d + "T00:00+00:00") < now + 60 * agenda.D]
    say(not soon, "the typed dates reach at least 60 days ahead" if not soon else f"add next year's dates to config/schedule.yaml: {', '.join(soon)}")
    age = (now - agenda.ts(state["as_of"])) / 3600 if state.get("as_of") else None
    say(age is not None and age < 24, "no calendar yet: run poll" if age is None else f"calendar read {age:.1f} h ago, {len(state['events'])} releases")
    for name, src in state["sources"].items():
        if "read_at" in src:
            say(src["error"] is None, f"{name}: {src['error'] or 'read ' + src['read_at'][:16]}")
    print(f"[A006] doctor: {'OK' if not bad else f'{bad} problem(s)'}")
    return int(bool(bad))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="a006")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("doctor")
    sub.add_parser("poll")
    c = sub.add_parser("calendar")
    c.add_argument("--days", type=int, default=14)
    a = ap.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    if a.cmd == "doctor":
        return doctor()
    if a.cmd == "poll":
        r = agenda.poll()
        for x in r["failed"]:
            print(f"[A006] FAILED {x}")
        print(f"[A006] poll: {len(r['changes'])} change(s), {len(r['failed'])} failure(s)")
        return int(bool(r["failed"]))
    now, state = time.time(), agenda.load()
    if not state.get("as_of"):
        print("[A006] no calendar yet: run poll")
        return 1
    print(f"UTC. * = shown to move Bitcoin (research/macro). Read {state['as_of'][:16].replace('T', ' ')}")
    for e in state["events"]:
        if now - 7 * agenda.D <= agenda.ts(e["at"]) <= now + a.days * agenda.D:
            print(_line(e))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
