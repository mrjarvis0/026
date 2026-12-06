"""Alerts — only for facts whose detector is ``validated`` (AGENTS.md: the maturity gate).

Delivers to ``data/alerts/alerts.jsonl`` and one Windows notification per run. While every A015 detector
is ``implemented`` this consumer delivers nothing, on purpose; the operator promotes a detector (in its
manifest) after reading ``cli evaluate``.   python -m bootstrap.consumers.alerter   shows the last alerts.
"""
from __future__ import annotations

import json
import os
import subprocess
from datetime import datetime, timedelta
from pathlib import Path

from orchestrator.event_bus.store import ConsumeStats, EventStore

NAME = "alerter"
TYPES = ["a015.*"]
ALERTS_FILE = Path(__file__).resolve().parents[2] / "data" / "alerts" / "alerts.jsonl"
FRESH = timedelta(hours=1)      # older facts are recorded, but nobody is interrupted for them
# text arrives from exchanges: it is passed in the environment, never pasted into the script
_BALLOON = ("Add-Type -AssemblyName System.Windows.Forms,System.Drawing;"
            "$n=New-Object System.Windows.Forms.NotifyIcon;"
            "$n.Icon=[System.Drawing.SystemIcons]::Information;$n.Visible=$true;"
            "$n.ShowBalloonTip(10000,$env:ALERT_TITLE,$env:ALERT_TEXT,'Info');Start-Sleep 8;$n.Dispose()")


def line_of(event: dict) -> str:
    data = event.get("data") or {}
    when = data.get("effective_at") or data.get("starts_at") or ""
    return " ".join(str(part) for part in (data.get("exchange"), event["type"].removeprefix("a015."),
                                           data.get("symbol") or data.get("title"), when) if part)


def notify(lines: list[str]) -> None:
    if os.name != "nt" or not lines:
        return
    env = {**os.environ, "ALERT_TITLE": f"026: {len(lines)} exchange alert(s)",
           "ALERT_TEXT": "\n".join(lines[:4])[:250]}
    try:
        subprocess.Popen(["powershell", "-NoProfile", "-NonInteractive", "-Command", _BALLOON], env=env,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except OSError as exc:
        print(f"[alerter] notification not shown: {exc}")


def run_once(store: EventStore, path: Path | None = None, send=notify) -> ConsumeStats:
    target = Path(path or ALERTS_FILE)
    fresh: list[str] = []

    def handle(event: dict) -> None:
        target.parent.mkdir(parents=True, exist_ok=True)
        text = line_of(event)
        with target.open("a", encoding="utf-8") as out:
            out.write(json.dumps({"event_id": event["event_id"], "at": event["observed_at"], "text": text,
                                  "maturity": event["detector"]["maturity"],
                                  "evidence": event.get("evidence")}) + "\n")
        if store.now() - datetime.fromisoformat(event["observed_at"]) <= FRESH:
            fresh.append(text)

    total = ConsumeStats()
    for _ in range(100):
        s = store.consume(NAME, handle, types=TYPES, min_maturity="validated", batch=200, max_attempts=20)
        for name in ("delivered", "skipped_other_type", "skipped_low_maturity", "failed", "parked"):
            setattr(total, name, getattr(total, name) + getattr(s, name))
        if s.delivered + s.skipped_other_type + s.skipped_low_maturity + s.parked == 0:
            break
    send(fresh)
    return total


def main() -> int:
    try:
        lines = ALERTS_FILE.read_text(encoding="utf-8").splitlines()
    except OSError:
        lines = []
    for line in lines[-20:]:
        try:
            alert = json.loads(line)
        except ValueError:      # a line half-written by a crash
            continue
        print(f"{alert['at'][:16]}  {alert['text']}".encode("ascii", "replace").decode())
    print(f"[alerter] {len(lines)} alert(s) so far")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
