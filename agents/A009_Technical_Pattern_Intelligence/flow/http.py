"""One small JSON GET with retries and a guard on Binance's own request-weight counter."""
from __future__ import annotations

import json
import threading
import time
import urllib.request

UA = "026-a009-flow/1.0 (read-only public market data)"


class Guard:
    """Stops hammering Binance when its `x-mbx-used-weight-1m` header says the minute is half used (limit 2400, measured 2026-12-19)."""

    def __init__(self, max_used: int = 1200, sleep=time.sleep):
        self.max_used, self.used, self._lock, self._sleep = max_used, 0, threading.Lock(), sleep

    def note(self, headers) -> None:
        for k, v in dict(headers).items():
            if k.lower() == "x-mbx-used-weight-1m":
                try:
                    with self._lock:
                        self.used = int(v)
                except ValueError:
                    pass

    def wait(self, tries: int = 3, pause: float = 5.0) -> bool:
        """True when it is fine to send; waits a little when the minute is busy, False if it stays busy."""
        for _ in range(tries):
            if self.used <= self.max_used:
                return True
            self._sleep(pause)
            self.used = 0  # the minute has rolled over by the time we look again; the next response corrects this
        return self.used <= self.max_used


def get_json(url: str, *, timeout: float = 25.0, retries: int = 2, guard: Guard | None = None, opener=urllib.request.urlopen, sleep=time.sleep):
    """Returns the decoded JSON. Raises OSError/ValueError after the last retry, with a message that names the URL's host."""
    last: Exception | None = None
    for attempt in range(retries + 1):
        if guard and not guard.wait():
            raise OSError("Binance weight guard: minute too busy")
        try:
            with opener(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=timeout) as r:
                if guard:
                    guard.note(r.headers)
                return json.loads(r.read().decode("utf-8"))
        except (OSError, ValueError) as exc:  # URLError, HTTPError, timeouts and bad JSON all land here
            last = exc
            if attempt < retries:
                sleep(1.0 + attempt)
    host = url.split("/")[2] if "//" in url else url
    raise OSError(f"{host}: {type(last).__name__}: {last}") from last
