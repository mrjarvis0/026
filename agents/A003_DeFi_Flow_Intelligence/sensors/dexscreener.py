"""DexScreener (layer: sensors). D022. Keyless, snapshot only (no history)."""
from __future__ import annotations

import re

from agents.A003_DeFi_Flow_Intelligence.sensors.http import Fetcher, UnsafeRequest, get_json

BASE = "https://api.dexscreener.com"
FAMILY = "dexscreener"


ADDR_RE = re.compile(r"^(0x[0-9a-fA-F]{40}|[1-9A-HJ-NP-Za-km-z]{32,44})$")


def token(address: str, fetcher: Fetcher | None = None):
    """All pairs of one canonical token contract (EVM 0x... or Solana base58)."""
    if not ADDR_RE.match(address or ""):
        raise UnsafeRequest(f"invalid token address: {address!r}")
    return get_json(f"{BASE}/latest/dex/tokens/{address}", "D022", FAMILY, fetcher)


def search(query: str, fetcher: Fetcher | None = None):
    return get_json(f"{BASE}/latest/dex/search?q={query}", "D022", FAMILY, fetcher)
