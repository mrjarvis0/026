"""Gate's announcement WebSocket (public, keyless): spot listing and delisting notices as they are posted.

The same rules as the polled feeds apply — it goes through the state watcher, so the first message is a
baseline, a resent notice is not a second event, and titles are untrusted text. Health is written to its
own file (never the poller's, which another process rewrites). One listener per machine.
"""
from __future__ import annotations

import asyncio
import json
import socket
import time
from datetime import datetime, timezone
from pathlib import Path

from ..core import poll_status, watcher
from ..detectors import signals
from .text_feeds import announcements as feeds

URL = "wss://api.gateio.ws/ws/v4/ann"
CHANNELS = {"announcement.summary_listing": "listing", "announcement.summary_delisting": "delisting"}
STATUS_FILE = Path(__file__).resolve().parents[1] / "memory" / "listen_status.json"
HEARTBEAT_S = 60
RETRY_MAX_S = 60
LOCK_PORT = 47015      # held while listening; the OS releases it however the process ends


def refusal(raw: str) -> str | None:
    """The reason the server refused a subscription, if this message is that."""
    try:
        message = json.loads(raw)
        if message.get("event") == "subscribe" and (message.get("error")
                                                    or message.get("result", {}).get("status") != "success"):
            return f"subscribe refused: {message.get('channel')} {message.get('error')}"
    except (ValueError, AttributeError, TypeError):
        return None
    return None


def handle(raw: str) -> int:
    """One socket message -> events logged (0 for acknowledgements, other channels and junk)."""
    try:
        message = json.loads(raw)
        kind = CHANNELS[message["channel"]]
        if message.get("event") != "update":
            return 0
        result = message["result"]
        url, title = str(result["origin_url"]), str(result["title"])
        published = int(result.get("published_at") or 0) * 1000
    except (ValueError, KeyError, TypeError, AttributeError):
        return 0
    item = feeds._item("gate", kind, url, title, url, published or None, body=result.get("brief"))
    outcome = watcher.run_source(f"watch.announcement_{kind}.gate", "gate", lambda: {url: item},
                                 signals.announcements, guard=False, keep_old=True)
    for report in outcome["reports"]:
        print(f"[A015] gate {report['event_type']} {report['symbol']} {report.get('effective_at') or ''}")
    return len(outcome["reports"])


def _health(ok: bool, messages: int, error: str | None = None) -> None:
    try:
        poll_status.write_poll_status({"listen.gate": {
            "ok": ok, "error": error, "observed_at": datetime.now(timezone.utc).isoformat(),
            "spot_markets": messages}}, path=STATUS_FILE)
    except OSError as exc:
        print(f"[A015] could not write listen status: {exc}")


async def run(seconds: float | None = None, connect=None) -> int:
    """Listen (reconnecting with backoff) for ``seconds``, or for good. 0 if it ever connected."""
    if connect is None:
        import websockets
        connect = websockets.connect
    deadline = time.monotonic() + seconds if seconds else None
    left = lambda: HEARTBEAT_S if deadline is None else min(HEARTBEAT_S, max(0.0, deadline - time.monotonic()))
    messages, connected, delay = 0, False, 1.0
    while deadline is None or time.monotonic() < deadline:
        try:
            async with connect(URL) as ws:
                for channel in CHANNELS:
                    await ws.send(json.dumps({"time": int(time.time()), "channel": channel,
                                              "event": "subscribe", "payload": ["en"]}))
                connected, delay = True, 1.0
                while deadline is None or time.monotonic() < deadline:
                    _health(True, messages)
                    try:
                        raw = await asyncio.wait_for(ws.recv(), left())
                    except asyncio.TimeoutError:
                        continue
                    messages += 1
                    if why := refusal(raw):
                        raise ConnectionError(why)      # a channel we did not get must show as failed
                    handle(raw)
                    _health(True, messages)
        except Exception as exc:  # noqa: BLE001 - any socket failure: record, wait, reconnect
            _health(False, messages, f"{type(exc).__name__}: {exc}")
            await asyncio.sleep(min(delay, left()))
            delay = min(delay * 2, RETRY_MAX_S)
    return 0 if connected else 1


def acquire_lock() -> socket.socket | None:
    lock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        lock.bind(("127.0.0.1", LOCK_PORT))
    except OSError:
        lock.close()
        return None
    return lock
