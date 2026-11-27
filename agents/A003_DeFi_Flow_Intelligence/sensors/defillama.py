"""DeFiLlama endpoints (layer: sensors). All keyless, probed live 2026-11-08.

D001 /protocol/{slug} (per-token quantity + USD, daily, ~31 MB for big protocols) · D003 stablecoins (+prices)
D002 yields /pools + /chart/{pool} (daily pool TVL history) · D007 /hacks (1341 labelled incidents)
D004 protocol list. NOTE D006 bridges.llama.fi returned 402 Payment Required: paid, not used.
"""
from __future__ import annotations

from agents.A003_DeFi_Flow_Intelligence.sensors.http import Fetcher, get_json, get_text, safe_pool_id, safe_slug

BASE = "https://api.llama.fi"
STABLE_BASE = "https://stablecoins.llama.fi"
YIELDS_BASE = "https://yields.llama.fi"
FAMILY = "defillama"


def protocol(slug: str, fetcher: Fetcher | None = None):
    return get_json(f"{BASE}/protocol/{safe_slug(slug)}", "D001", FAMILY, fetcher)


def protocols(fetcher: Fetcher | None = None):
    return get_json(f"{BASE}/protocols", "D001", FAMILY, fetcher)


def stablecoins(fetcher: Fetcher | None = None):
    return get_json(f"{STABLE_BASE}/stablecoins?includePrices=true", "D003", FAMILY, fetcher)


def yield_pools(fetcher: Fetcher | None = None):
    return get_json(f"{YIELDS_BASE}/pools", "D002", FAMILY, fetcher)


def yield_chart(pool: str, fetcher: Fetcher | None = None):
    return get_json(f"{YIELDS_BASE}/chart/{safe_pool_id(pool)}", "D002", FAMILY, fetcher)


def hacks(fetcher: Fetcher | None = None):
    return get_json(f"{BASE}/hacks", "D007", FAMILY, fetcher)


def stablecoin_prices(fetcher: Fetcher | None = None):
    """D003 /stablecoinprices: daily USD price per stablecoin since 2021 (~6 MB, free, probed 2026-11-09)."""
    return get_json(f"{STABLE_BASE}/stablecoinprices", "D003", FAMILY, fetcher)


def defihacklabs_readme(year: int | None = None, fetcher: Fetcher | None = None):
    """Independent incident labels (Apache-2.0 repo SunWeb3Sec/DeFiHackLabs). year=None -> current-year README; else past/<year>."""
    base = "https://raw.githubusercontent.com/SunWeb3Sec/DeFiHackLabs/main"
    path = "README.md" if year is None else f"past/{int(year)}/README.md"
    return get_text(f"{base}/{path}", "L001", "defihacklabs", fetcher)
