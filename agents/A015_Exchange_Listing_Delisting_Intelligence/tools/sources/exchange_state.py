"""Public, keyless exchange state: scheduled removal times, risk tags, deposit/withdraw switches.

Each function returns the whole universe as ``{key: value}`` (so a truncated reply is detectable) and
raises on an unexpected shape. Shapes were captured live on 2026-12-04.
"""
from __future__ import annotations

from datetime import datetime, timezone

from ..http import get_json


def _rows(value, what: str) -> list:
    if not isinstance(value, list) or not value:
        raise ValueError(f"{what}: unexpected or empty response")
    return value


def _need_field(rows: list, key: str, what: str) -> list:
    """Undocumented replies change without notice; a missing field must fail, not read as "none"."""
    if not any(key in r for r in rows):
        raise ValueError(f"{what}: field {key!r} is gone from the reply")
    return rows


def _iso(value, unit: int) -> str | None:
    try:
        number = int(value or 0)
    except (TypeError, ValueError):
        return None
    return datetime.fromtimestamp(number / unit, timezone.utc).isoformat() if number > 0 else None


# --- scheduled removal -------------------------------------------------------

def schedules(exchange: str) -> dict[str, str | None]:
    return {symbol.upper(): at for symbol, at in _schedules(exchange).items()}


def _schedules(exchange: str) -> dict[str, str | None]:
    if exchange == "okx":
        rows = _rows(get_json("https://www.okx.com/api/v5/public/instruments?instType=SPOT").get("data"), "okx")
        _need_field(rows, "expTime", "okx")
        return {r["instId"].replace("-", "/", 1): _iso(r.get("expTime"), 1000) for r in rows}
    if exchange == "bitget":
        rows = _rows(get_json("https://api.bitget.com/api/v2/spot/public/symbols").get("data"), "bitget")
        _need_field(rows, "offTime", "bitget")
        return {f"{r['baseCoin']}/{r['quoteCoin']}": _iso(r.get("offTime"), 1000) for r in rows}
    if exchange == "gate":
        rows = _rows(get_json("https://api.gateio.ws/api/v4/spot/currency_pairs"), "gate")
        # `delisting_time` is optional: Gate sends it only on pairs that have one, so its absence means
        # "nothing scheduled". `trade_status` is on every pair and proves the reply still has its shape.
        _need_field(rows, "trade_status", "gate")
        return {f"{r['base']}/{r['quote']}": _iso(r.get("delisting_time"), 1) for r in rows}
    raise KeyError(exchange)


# --- exchange's own risk tag -------------------------------------------------

def risk_tags(exchange: str) -> dict[str, list[str]]:
    return {symbol.upper(): tags for symbol, tags in _risk_tags(exchange).items()}


def _risk_tags(exchange: str) -> dict[str, list[str]]:
    if exchange == "binance":
        rows = _rows(get_json("https://www.binance.com/bapi/asset/v2/public/asset-service/product/"
                              "get-products?includeEtf=true").get("data"), "binance")
        _need_field(rows, "tags", "binance products")
        tags: dict[str, list[str]] = {}
        for r in rows:   # only 'Monitoring' is a delisting-risk tag; 'Seed' etc. are categories
            tags[r["b"]] = ["Monitoring"] if "Monitoring" in (r.get("tags") or []) else tags.get(r["b"], [])
        return tags
    if exchange == "gate":
        rows = _rows(get_json("https://api.gateio.ws/api/v4/spot/currency_pairs"), "gate")
        return {f"{r['base']}/{r['quote']}": ["ST"] if r.get("st_tag") else [] for r in rows}
    if exchange == "kucoin":
        rows = _rows(get_json("https://api.kucoin.com/api/v2/symbols").get("data"), "kucoin")
        return {r["symbol"].replace("-", "/", 1): ["ST"] if r.get("st") else [] for r in rows}
    raise KeyError(exchange)


# --- deposit / withdraw ------------------------------------------------------

def _flag(value) -> bool:
    return str(value).strip().lower() == "true"


def _any_chain(chains: list, deposit_key: str, withdraw_key: str) -> dict:
    return {"deposit": any(_flag(c.get(deposit_key)) for c in chains),
            "withdraw": any(_flag(c.get(withdraw_key)) for c in chains)}


def wallets(exchange: str) -> dict[str, dict]:
    """asset -> {deposit, withdraw}: enabled on at least one chain."""
    return {asset.upper(): status for asset, status in _wallets(exchange).items()}


def _wallets(exchange: str) -> dict[str, dict]:
    if exchange == "binance":
        rows = _rows(get_json("https://www.binance.com/bapi/capital/v1/public/capital/getNetworkCoinAll").get("data"),
                     "binance")
        _need_field(rows, "depositAllEnable", "binance coins")
        return {r["coin"]: {"deposit": bool(r.get("depositAllEnable")), "withdraw": bool(r.get("withdrawAllEnable"))}
                for r in rows}
    if exchange == "gate":
        rows = _rows(get_json("https://api.gateio.ws/api/v4/spot/currencies"), "gate")
        return {r["currency"]: {"deposit": not r.get("deposit_disabled"), "withdraw": not r.get("withdraw_disabled")}
                for r in rows}
    if exchange == "kucoin":
        rows = _rows(get_json("https://api.kucoin.com/api/v3/currencies").get("data"), "kucoin")
        return {r["currency"]: _any_chain(r.get("chains") or [], "isDepositEnabled", "isWithdrawEnabled")
                for r in rows}
    if exchange == "bitget":
        rows = _rows(get_json("https://api.bitget.com/api/v2/spot/public/coins").get("data"), "bitget")
        return {r["coin"]: _any_chain(r.get("chains") or [], "rechargeable", "withdrawable") for r in rows}
    if exchange == "coinbase":
        rows = _rows(get_json("https://api.exchange.coinbase.com/currencies"), "coinbase")
        return {r["id"]: {"deposit": r.get("status") == "online", "withdraw": r.get("status") == "online"}
                for r in rows}
    raise KeyError(exchange)


# --- scheduled opening -------------------------------------------------------

_OPENINGS = {   # url, rows key, open-time field, unit, base, quote
    "gate": ("https://api.gateio.ws/api/v4/spot/currency_pairs", None, "buy_start", 1, "base", "quote"),
    "bitget": ("https://api.bitget.com/api/v2/spot/public/symbols", "data", "openTime", 1000, "baseCoin", "quoteCoin"),
    "kucoin": ("https://api.kucoin.com/api/v2/symbols", "data", "tradingStartTime", 1000, "baseCurrency",
               "quoteCurrency"),
    "okx": ("https://www.okx.com/api/v5/public/instruments?instType=SPOT", "data", "listTime", 1000, "baseCcy",
            "quoteCcy"),
}


def listing_schedules(exchange: str) -> dict[str, str | None]:
    """symbol -> the time the exchange's own record says trading opens (past ones included, so a short
    reply is detectable; only future ones are reported)."""
    url, rows_key, field, unit, base, quote = _OPENINGS[exchange]
    reply = get_json(url)
    rows = _need_field(_rows(reply.get(rows_key) if rows_key else reply, exchange), field, exchange)
    return {f"{r[base]}/{r[quote]}".upper(): _iso(r.get(field), unit) for r in rows}


# --- maintenance -------------------------------------------------------------

_STATUS_PAGES = {"coinbase": "status.exchange.coinbase.com", "kraken": "status.kraken.com",
                 "gemini": "status.gemini.com"}


def _stamp(value) -> str | None:
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).astimezone(timezone.utc).isoformat()
    except ValueError:
        return None


def _window(title, starts, ends, status) -> dict:
    return {"title": str(title or "")[:200], "starts_at": starts, "ends_at": ends, "status": str(status or "")}


def maintenance(exchange: str) -> dict[str, dict]:
    """id -> {title, starts_at, ends_at, status}. Empty is a real answer (none planned); a reply without
    its list is not."""
    if exchange in _STATUS_PAGES:
        reply = get_json(f"https://{_STATUS_PAGES[exchange]}/api/v2/scheduled-maintenances.json")
        rows = reply.get("scheduled_maintenances")
        if not isinstance(rows, list):
            raise ValueError(f"{exchange}: field 'scheduled_maintenances' is gone from the reply")
        return {r["id"]: _window(r.get("name"), _stamp(r.get("scheduled_for")), _stamp(r.get("scheduled_until")),
                                 r.get("status")) for r in rows}
    if exchange == "okx":
        reply = get_json("https://www.okx.com/api/v5/system/status")
        if reply.get("code") != "0" or not isinstance(reply.get("data"), list):
            raise ValueError("okx: field 'data' is gone from the reply")
        return {f"{r.get('begin')}|{r.get('title')}": _window(r.get("title"), _iso(r.get("begin"), 1000),
                                                              _iso(r.get("end"), 1000), r.get("state"))
                for r in reply["data"]}
    if exchange == "binance":   # only says whether the system is under maintenance right now
        reply = get_json("https://api.binance.com/sapi/v1/system/status")
        if "status" not in reply:
            raise ValueError("binance: field 'status' is gone from the reply")
        return {} if reply["status"] == 0 else {"system": _window("System maintenance", None, None, "in_progress")}
    raise KeyError(exchange)


def ethereum_contracts() -> dict[str, str]:
    """asset -> Ethereum token address, from Gate's public currency list."""
    rows = _rows(get_json("https://api.gateio.ws/api/v4/spot/currencies"), "gate")
    return {r["currency"].upper(): chain["addr"] for r in rows for chain in (r.get("chains") or [])
            if chain.get("name") == "ETH" and str(chain.get("addr") or "").startswith("0x")}
