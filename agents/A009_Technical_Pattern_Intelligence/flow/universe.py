"""Which 200 coins: Binance USDT spot pairs, minus stablecoins, wrapped, gold and leveraged tokens, ranked by market cap when CoinGecko answers, else by 24 h volume."""
from __future__ import annotations

# Not "crypto demand": dollars, wrapped copies of another coin, gold, leveraged tokens (spec 5.9 skips these).
EXCLUDED_BASES = {
    "USDT", "USDC", "FDUSD", "TUSD", "USDP", "DAI", "BUSD", "USDE", "USDS", "PYUSD", "USD1", "RLUSD", "BFUSD", "XUSD", "UST", "USTC", "AEUR", "EURI", "EUR", "GBP", "TRY", "BRL",
    "WBTC", "WBETH", "BETH", "WBNB", "STETH", "WEETH", "CBBTC", "LSETH", "RETH", "BNSOL", "XAUT", "PAXG",
}
LEVERAGED_SUFFIXES = ("UP", "DOWN", "BULL", "BEAR")
MIN_QUOTE_VOLUME = 100_000  # a pair with no real trading says nothing


def _candidates(tickers: list[dict]) -> list[dict]:
    out = []
    for t in tickers:
        sym = t.get("symbol", "")
        if not sym.endswith("USDT"):
            continue
        base = sym[:-4]
        if not base or base in EXCLUDED_BASES or (len(base) > 5 and base.endswith(LEVERAGED_SUFFIXES)):
            continue
        try:
            qv, last = float(t["quoteVolume"]), float(t["lastPrice"])
        except (KeyError, TypeError, ValueError):
            continue
        if qv >= MIN_QUOTE_VOLUME and last > 0:
            out.append({"symbol": sym, "base": base, "quoteVolume": qv, "lastPrice": last})
    return out


def _market_caps(coingecko: list[dict] | None) -> dict[str, list[dict]]:
    by: dict[str, list[dict]] = {}
    for c in coingecko or []:
        if isinstance(c, dict) and c.get("symbol") and c.get("market_cap_rank") and c.get("current_price"):
            by.setdefault(str(c["symbol"]).upper(), []).append(c)
    return by


def pick_universe(tickers: list[dict], coingecko: list[dict] | None, n: int = 200) -> tuple[list[dict], str]:
    """Returns (coins, how_ranked). Each coin: symbol, base, rank (1 = biggest), mcRank (CoinGecko rank or None), quoteVolume.
    A CoinGecko row only counts when its price is within 35 % of Binance's, because tickers collide (two coins called the same)."""
    cands = _candidates(tickers)
    caps = _market_caps(coingecko)
    ranked, unranked = [], []
    for c in cands:
        match = None
        for cg in sorted(caps.get(c["base"], []), key=lambda x: x["market_cap_rank"]):
            if abs(cg["current_price"] / c["lastPrice"] - 1) <= 0.35:
                match = cg
                break
        if match:
            ranked.append({**c, "mcRank": int(match["market_cap_rank"])})
        else:
            unranked.append({**c, "mcRank": None})
    ranked.sort(key=lambda c: c["mcRank"])
    unranked.sort(key=lambda c: c["quoteVolume"], reverse=True)
    ordered = (ranked + unranked) if ranked else unranked
    how = "market_cap" if ranked else "volume"
    return [{**c, "rank": i + 1} for i, c in enumerate(ordered[:n])], how
