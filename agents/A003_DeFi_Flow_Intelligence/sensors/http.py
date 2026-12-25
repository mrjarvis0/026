"""HTTP sensor (layer: sensors). Public GET only, hardened.

Guards: https only; host allowlist (no redirect may leave it); slug allowlist regex; response size cap;
timeout; per-host throttle; bounded retry/backoff on 429/5xx. No secrets are ever sent. Fetcher is
injectable so tests run offline.
"""
from __future__ import annotations

import hashlib
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from typing import Callable

from agents.A003_DeFi_Flow_Intelligence.core.models import Provenance

Fetcher = Callable[[str], bytes]
UA = "026-A003/0.1 (read-only research)"
ALLOWED_HOSTS = frozenset({"api.llama.fi", "stablecoins.llama.fi", "yields.llama.fi", "api.dexscreener.com",
                           "api.binance.com",    # public klines, HISTORY for evaluation only (live prices belong to A005)
                           "hacked.slowmist.io", "www.binance.com",   # incident list; Binance's public list of coin names
                           "raw.githubusercontent.com"})   # evaluation labels only: DeFiHackLabs README (Apache-2.0), fixed paths
MAX_BYTES = 64 * 1024 * 1024          # aave-v3 /protocol is ~31 MB; anything beyond 64 MB is refused
TIMEOUT_S = 60
MIN_INTERVAL_S = {"api.llama.fi": 1.0, "stablecoins.llama.fi": 1.0, "yields.llama.fi": 1.0, "api.dexscreener.com": 1.0}
MAX_TRIES = 3
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{0,80}$")
POOL_RE = re.compile(r"^[A-Za-z0-9-]{8,64}$")
_last_call: dict[str, float] = {}


class UnsafeRequest(ValueError):
    pass


class ResponseTooLarge(ValueError):
    pass


def safe_slug(slug: str) -> str:
    if not isinstance(slug, str) or not SLUG_RE.match(slug):
        raise UnsafeRequest(f"invalid protocol slug: {slug!r}")
    return slug


def safe_pool_id(pool: str) -> str:
    if not isinstance(pool, str) or not POOL_RE.match(pool):
        raise UnsafeRequest(f"invalid pool id: {pool!r}")
    return pool


def check_url(url: str) -> None:
    u = urllib.parse.urlsplit(url)
    if u.scheme != "https" or u.hostname not in ALLOWED_HOSTS or u.username or u.password or (u.port not in (None, 443)):
        raise UnsafeRequest(f"url not allowed: {u.scheme}://{u.hostname}")


class _SameHostRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        check_url(newurl)                      # a redirect may not leave the allowlist
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _throttle(host: str) -> None:
    wait = MIN_INTERVAL_S.get(host, 1.0) - (time.monotonic() - _last_call.get(host, 0.0))
    if wait > 0:
        time.sleep(wait)
    _last_call[host] = time.monotonic()


def _urllib_fetch(url: str) -> bytes:
    opener = urllib.request.build_opener(_SameHostRedirect)
    host = urllib.parse.urlsplit(url).hostname
    for attempt in range(1, MAX_TRIES + 1):
        _throttle(host)
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
        try:
            with opener.open(req, timeout=TIMEOUT_S) as r:
                body = r.read(MAX_BYTES + 1)
            if len(body) > MAX_BYTES:
                raise ResponseTooLarge(f"response over {MAX_BYTES} bytes")
            return body
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and attempt < MAX_TRIES:
                try:
                    delay = min(float(e.headers.get("Retry-After", 2 ** attempt)), 30.0)
                except ValueError:
                    delay = 2.0 ** attempt
                time.sleep(delay)
                continue
            raise
        except (urllib.error.URLError, TimeoutError):
            if attempt >= MAX_TRIES:
                raise
            time.sleep(2.0 ** attempt)
    raise RuntimeError("unreachable")


def _get(url: str, source_id: str, family: str, fetcher: Fetcher | None) -> tuple[bytes, None, Provenance]:
    check_url(url)
    body = (fetcher or _urllib_fetch)(url)
    if len(body) > MAX_BYTES:
        raise ResponseTooLarge(f"response over {MAX_BYTES} bytes")
    prov = Provenance(source_id=source_id, endpoint=url,
                      fetched_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                      response_hash=hashlib.sha256(body).hexdigest(), family=family)
    return body, None, prov


def get_text(url: str, source_id: str, family: str, fetcher: Fetcher | None = None) -> tuple[bytes, str, Provenance]:
    """Same guards as get_json, for plain-text bodies (markdown label lists)."""
    body, _, prov = _get(url, source_id, family, fetcher)
    return body, body.decode("utf-8", errors="replace"), prov


def get_json(url: str, source_id: str, family: str, fetcher: Fetcher | None = None) -> tuple[bytes, object, Provenance]:
    """Return (raw_body, parsed_json, provenance). Raises on unsafe URL / network / JSON error;
    callers isolate failures per source."""
    body, _, prov = _get(url, source_id, family, fetcher)
    return body, json.loads(body), prov
