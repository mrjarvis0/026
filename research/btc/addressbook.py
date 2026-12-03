"""Bitcoin addresses whose owner is PUBLICLY stated: exchanges' and protocols' own published wallets.

Sources: DefiLlama-Adapters `projects/helper/bitcoin-book` (open source) and Bitfinex's published
wallets file. Only organisations; no attempt is made to identify any person.
"""
from __future__ import annotations

import re
from pathlib import Path

BOOK = Path(__file__).resolve().parent / "data" / "addressbook"
DEFILLAMA = "https://github.com/DefiLlama/DefiLlama-Adapters/tree/main/projects/helper/bitcoin-book"
BITFINEX = "https://github.com/bitfinexcom/pub/blob/main/wallets.txt"

_ADDR = r"(?:bc1[ac-hj-np-z02-9]{11,87}|[13][1-9A-HJ-NP-Za-km-z]{25,34})"
_QUOTED = re.compile(rf"""['"]({_ADDR})['"]""")
_BLOCK = re.compile(r"""(?:\bconst\s+([A-Za-z_][\w]*)\s*=|["']?([A-Za-z_][\w-]*)["']?\s*:)\s*\[(.*?)\]""", re.S)
FILE_ENTITY = {"okex.js": "okx", "bitmex.js": "bitmex", "kucoin.js": "kucoin", "bitkub-cex.js": "bitkub"}


def parse_index(text: str) -> dict[str, str]:
    """{address: entity} from `const name = [...]` and `name: [...]` blocks."""
    out: dict[str, str] = {}
    for const, key, body in _BLOCK.findall(text):
        name = const or key
        if name in ("owners", "imports", "addresses"):
            continue
        for address in _QUOTED.findall(body):
            out.setdefault(address, name)
    return out


def parse_bitfinex(text: str) -> dict[str, str]:
    """Lines `<address> - BTC hot|cold wallet`."""
    out = {}
    for line in text.splitlines():
        m = re.match(rf"\s*({_ADDR})\s*-\s*BTC\b(.*)", line)
        if m:
            out[m.group(1)] = "bitfinex" + (" (cold)" if "cold" in m.group(2) else " (hot)" if "hot" in m.group(2) else "")
    return out


def load(root: Path = BOOK) -> list[dict]:
    rows: dict[str, dict] = {}
    for file, entity in FILE_ENTITY.items():
        path = root / file
        if path.exists():
            for address in _QUOTED.findall(path.read_text(encoding="utf-8")):
                rows.setdefault(address, {"address": address, "entity": entity, "source": DEFILLAMA})
    index = root / "index.js"
    if index.exists():
        for address, entity in parse_index(index.read_text(encoding="utf-8")).items():
            rows.setdefault(address, {"address": address, "entity": entity, "source": DEFILLAMA})
    bfx = root / "bitfinex_wallets.txt"
    if bfx.exists():
        for address, entity in parse_bitfinex(bfx.read_text(encoding="utf-8")).items():
            rows[address] = {"address": address, "entity": entity, "source": BITFINEX}
    return sorted(rows.values(), key=lambda r: (r["entity"], r["address"]))
