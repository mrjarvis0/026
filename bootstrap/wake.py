"""The Windows task "026 macro news" keeps its own times fresh.  python -m bootstrap.wake times | installed

live/install-macro-task.ps1 makes the task once, with the operator's yes. From then on every run of A006's relay (from 026 or from the task itself)
gives it the releases of the next 60 days: every seven days, and at once when a date of the next two weeks has moved. Only the times change, never what
the task starts. data/macro/wake.json says what Windows has; without that file (never installed, or removed) nothing is done."""
from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from agents.A006_Macro_Econ_Intelligence import agenda

NAME = "026 macro news"
FILE = agenda.FILE.with_name("wake.json")
DAYS, EVERY, SOON, RETRY = 60, timedelta(days=7), timedelta(days=14), timedelta(hours=1)
BEFORE = 9      # minutes before a release; less than agenda.LEAD, so that the run waits for it


def times(events: list[dict], now: datetime) -> list[dict]:
    """[{"start", "ids", "titles"}]: the releases that were shown to move a market. The Fed's minutes carry no figure to read."""
    out: dict[datetime, dict] = {}
    for e in events:
        at = datetime.fromisoformat(e["at"])
        if e.get("moves") and e["group"] != "minutes" and now + timedelta(minutes=BEFORE + 1) < at < now + timedelta(days=DAYS):
            t = out.setdefault(at, {"start": (at - timedelta(minutes=BEFORE)).isoformat(), "ids": [], "titles": []})
            t["ids"].append(e["id"])
            t["titles"].append(e["title"])
    return [out[at] for at in sorted(out)]


def command(starts: list[str]) -> str:
    """The one PowerShell line: new times for the task that is there. Each time is read as a date first, so nothing else can get in."""
    local = ", ".join(f"'{datetime.fromisoformat(s).astimezone():%Y-%m-%dT%H:%M:%S}'" for s in starts)
    return (f"$ErrorActionPreference = 'Stop'; $t = @({local}) | ForEach-Object {{ New-ScheduledTaskTrigger -Once -At ([datetime]$_) }}; "
            f"Set-ScheduledTask -TaskName '{NAME}' -Trigger $t | Out-Null")


def tell_windows(starts: list[str]) -> None:
    p = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command(starts)], capture_output=True, text=True, errors="replace", timeout=90,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if p.returncode:
        raise OSError((p.stderr or p.stdout).strip().splitlines()[0][:200] if (p.stderr or p.stdout).strip() else f"PowerShell ended with {p.returncode}")


def record(events: list[dict], now: datetime, path: Path = FILE) -> None:
    """The task was just made with these times."""
    agenda.save({"schema": 1, "renewed_at": now.isoformat(), "tried_at": now.isoformat(), "error": None, "times": times(events, now)}, path)


def renew(events: list[dict], now: datetime | None = None, path: Path = FILE, windows=tell_windows) -> str | None:
    """What was done, in words; None when there was nothing to do."""
    now = now or datetime.now(timezone.utc)
    if not path.exists():
        return None
    try:
        have = json.loads(path.read_text(encoding="utf-8"))
        last, tried, old = datetime.fromisoformat(have["renewed_at"]), datetime.fromisoformat(have["tried_at"]), list(have["times"])
    except (OSError, ValueError, KeyError, TypeError):
        have, last, tried, old = {"schema": 1, "renewed_at": None, "error": None}, None, None, []
    want = times(events, now)
    near = lambda ts: {t["start"] for t in ts if now + timedelta(minutes=2) < datetime.fromisoformat(t["start"]) < now + SOON}  # noqa: E731
    if last and now - last < EVERY and near(want) == near(old) or have.get("error") and tried and now - tried < RETRY:
        return None
    try:
        if not want:
            raise ValueError("no release to wake for in the calendar")
        windows([t["start"] for t in want])
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        agenda.save({**have, "tried_at": now.isoformat(), "error": f"{type(exc).__name__}: {exc}"[:240], "times": old}, path)
        return f"the Windows task could not be renewed: {exc}"
    agenda.save({"schema": 1, "renewed_at": now.isoformat(), "tried_at": now.isoformat(), "error": None, "times": want}, path)
    return f"Windows task renewed: {len(want)} times until {want[-1]['start'][:10]}"


def main(argv: list[str]) -> int:
    events, now = agenda.load()["events"], datetime.now(timezone.utc)
    if argv == ["times"]:
        print(json.dumps(times(events, now)))
        return 0
    if argv == ["installed"]:
        record(events, now)
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
