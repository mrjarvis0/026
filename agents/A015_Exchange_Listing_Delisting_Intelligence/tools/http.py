"""One keyless GET -> JSON helper for A015's public sources. Responses are untrusted input."""
from __future__ import annotations

import json
import urllib.request

_HEADERS = {"User-Agent": "Mozilla/5.0", "Accept": "application/json", "clienttype": "web", "lang": "en"}
MAX_BYTES = 30_000_000


def get_text(url: str, timeout: int = 30, accept: str = "*/*") -> str:
    request = urllib.request.Request(url, headers={**_HEADERS, "Accept": accept})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        body = response.read(MAX_BYTES + 1)
    if len(body) > MAX_BYTES:
        raise ValueError(f"response larger than {MAX_BYTES} bytes")
    return body.decode("utf-8", "replace")


def get_json(url: str, timeout: int = 30):
    return json.loads(get_text(url, timeout, "application/json"))
