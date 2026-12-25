"""SlowMist Hacked (layer: sensors): a public archive of crypto hacks, no key, no API: its first page, 20 newest entries.
D146. Terms: none published, no robots.txt (checked 2026-12-25); internal use, one page per poll."""
from __future__ import annotations

from agents.A003_DeFi_Flow_Intelligence.sensors.http import Fetcher, get_text

URL = "https://hacked.slowmist.io/"


def newest(fetcher: Fetcher | None = None):
    return get_text(URL, "D146", "slowmist", fetcher)
