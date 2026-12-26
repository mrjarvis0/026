"""python -m agents.A006_Macro_Econ_Intelligence.cli doctor|poll|rates|calendar [--days 14]"""
from __future__ import annotations

import argparse
import json
import sys
import time

from agents.A006_Macro_Econ_Intelligence import agenda, context, groups


def _line(e: dict) -> str:
    f = [f"{n} {v.get('actual') or '-'} (forecast {v.get('forecast') or '-'}{' ' + v['forecast_from'] if v.get('forecast_from') else ''}, before {v.get('previous') or '-'})" for n, v in e["figures"].items()]
    return f"{e['at'][:16].replace('T', ' ')}{'' if e['timed'] else ' (time not fixed)'}  {'* ' if e.get('moves') else '  '}{e['title']}{' [' + ', '.join(e['moves']) + ']' if e.get('moves') else ''}" + "".join(f"\n{'':20}{x}" for x in f) + (f"\n{'':20}NOTE {e['note']}" if e["note"] else "")


def doctor() -> int:
    state, now, bad = agenda.load(), time.time(), 0

    def say(ok: bool, what: str) -> None:
        nonlocal bad
        bad += not ok
        print(f"[A006] {'OK  ' if ok else 'BAD '} {what}")
    ends = {k: d for k, d in (state.get("ends") or {}).items() if k in ("fomc", "cpi", "jobs", "ppi", "pce", "ecb", "boe", "boj")}
    short = [f"{groups.GROUPS[k].title} until {d}" for k, d in ends.items() if agenda.ts(d + "T00:00+00:00") < now + 30 * agenda.D]
    say(bool(ends) and not short, "no dates yet: run poll" if not ends else "every list of dates reaches at least 30 days ahead" if not short else f"no newer dates found: {'; '.join(short)}")
    by_hand = sorted({e["title"] for e in state["events"] if e["source"] == "the typed list" and agenda.ts(e["at"]) > now})
    say(not by_hand, "every date comes from its publisher, none from the typed list" if not by_hand else f"only the typed list knows these dates, their publisher is not read: {', '.join(by_hand)}")
    age = (now - agenda.ts(state["as_of"])) / 3600 if state.get("as_of") else None
    say(age is not None and age < 24, "no calendar yet: run poll" if age is None else f"calendar read {age:.1f} h ago, {len(state['events'])} releases")
    for name, src in state["sources"].items():
        if "read_at" in src:
            say(src["error"] is None, f"{name}: {src['error'] or 'read ' + src['read_at'][:16]}")
    try:
        parts = json.loads(context.FILE.read_text(encoding="utf-8"))["parts"]
        gaps = [f"{k} ({v['error']})" for k, v in parts.items() if v["error"]]
        say(not gaps, "rates, yields, currencies and India's figures read" if not gaps else f"not read: {', '.join(gaps)}")
    except (OSError, ValueError, KeyError):
        say(False, "no rates and yields yet: run rates")
    print(f"[A006] doctor: {'OK' if not bad else f'{bad} problem(s)'}")
    return int(bool(bad))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="a006")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("doctor")
    sub.add_parser("poll")
    sub.add_parser("rates")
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
    if a.cmd == "rates":
        failed = context.refresh()
        for x in failed:
            print(f"[A006] FAILED {x}")
        for name, part in json.loads(context.FILE.read_text(encoding="utf-8"))["parts"].items():
            print(f"{name:10} {part['data']}")
        return int(bool(failed))
    now, state = time.time(), agenda.load()
    if not state.get("as_of"):
        print("[A006] no calendar yet: run poll")
        return 1
    print(f"UTC. * = shown to move the markets named behind it (research/macro). Read {state['as_of'][:16].replace('T', ' ')}")
    for e in state["events"]:
        if now - 7 * agenda.D <= agenda.ts(e["at"]) <= now + a.days * agenda.D:
            print(_line(e))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
