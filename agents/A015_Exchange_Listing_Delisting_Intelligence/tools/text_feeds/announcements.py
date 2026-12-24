"""Exchange announcement feeds — the earliest-detection layer (README §4.3).

An exchange announces a spot listing or delisting days before the market list changes, so this is
where early warning comes from. Free, keyless sources only. Two rules:

- **A failed source raises** (``fetch``). "Could not look" must never read as "nothing announced".
- **Titles and bodies are untrusted text.** ``parse`` extracts only tokens, pairs, an effective date
  and a reason from them; anything about futures, margin, loans, bots or tokenised stocks is not a
  spot event and yields nothing.
"""
from __future__ import annotations

import html
import json
import re
import time
from datetime import datetime, timezone
from urllib.parse import urlsplit

from ..http import get_json, get_text

_BINANCE = "https://www.binance.com/bapi/composite/v1/public/cms/article/"
_BINANCE_CATALOG = {"listing": 48, "delisting": 161}
PACE_S = 2.0        # gap between requests in bulk reads (backfill, evaluate): Binance answers 429 quickly
# article pages we may read when a title names no coin (exact hosts: the URL comes from the feed)
_ARTICLE_HOSTS = {"kucoin": "www.kucoin.com", "bitget": "www.bitget.com", "okx": "www.okx.com"}
_OKX = "https://www.okx.com/api/v5/support/announcements?annType=announcements-{}"
_KUCOIN = "https://api.kucoin.com/api/v3/announcements?annType={}&lang=en_US&pageSize=20"
_BITGET = "https://api.bitget.com/api/v2/public/annoucements?annType={}&language=en_US"

# Not a spot listing/delisting of a crypto market.
_NOT_SPOT = re.compile(
    r"futures|perpetual|x-perp|\bswaps?\b|margin|\bloans?\b|options?\b|\bbots?\b|binance alpha|bstocks|"
    r"tradfi|stock|collateral|\bearn\b|convert\b|migration|postpone|copy.?trad", re.I)
_TICKER = r"(?:[a-z]{1,2})?[A-Z0-9]{1,15}"
_PAIR = re.compile(r"\b([A-Z0-9]{1,15}/[A-Z]{3,5})\b")
_NOT_TICKERS = {"UTC", "USD", "USDT", "USDC", "EUR", "BTC", "ETH", "NEW", "THE", "MULTIPLE", "SELECTED", "SPOT"}
_MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september",
           "october", "november", "december"]
_ISO_DATE = re.compile(r"\b(20\d\d)-(\d\d)-(\d\d)(?:\s+(\d\d?):(\d\d)\s*\(UTC\))?")
_WORD_DATE = re.compile(r"\b(" + "|".join(_MONTHS) + r")\s+(\d{1,2}),\s*(20\d\d)", re.I)


def _ms_to_iso(ms) -> str | None:
    try:
        return datetime.fromtimestamp(int(ms) / 1000, tz=timezone.utc).isoformat()
    except (TypeError, ValueError, OverflowError, OSError):
        return None


_CLOCK = r"(\d{1,2}):(\d\d)\s*([ap]\.?m\.?)?"
_WORDS = r"(?:" + "|".join(_MONTHS) + r")\s+\d{1,2},\s*20\d\d"
# "at 8:00 am - 9:00 am UTC on December 11, 2026" / "December 11, 2026, 10:00 AM (UTC)" / "2026-11-20 03:00 (UTC)"
_TIME_THEN_DATE = re.compile(rf"{_CLOCK}(?:\s*-\s*{_CLOCK})?\s*\(?UTC\)?\s*on\s+({_WORDS})", re.I)
# "at 8:00 on December 7, 2026 (UTC)": the zone comes after the date
_TIME_DATE_ZONE = re.compile(rf"{_CLOCK}\s+on\s+({_WORDS})\s*\(?UTC\)?", re.I)
# also OKX's table form "October 3, 2026, 08:00 - 10:00 UTC"; "UTC+8" is a local time, never taken as UTC
_DATE_THEN_TIME = re.compile(
    rf"({_WORDS})(?:\s*,|\s+at)?\s+{_CLOCK}(?:\s*-\s*{_CLOCK})?\s*\(?UTC(?!\s*[+\-]\s*\d)\)?", re.I)
_ISO_TIMED = re.compile(r"(20\d\d-\d\d-\d\d)\s+(\d{1,2}):(\d\d)\s*\(UTC\)")
# a sentence about these dates is about something else than the market closing
_OTHER_DEADLINE = re.compile(r"deposit|withdraw|\bbots?\b|margin|loan|convert|\bearn\b|savings|copy.?trad|positions?\b|liquidat", re.I)
_CLOSING = re.compile(r"delist|cease|remove", re.I)


def _day(text: str) -> tuple[int, int, int] | None:
    if match := _ISO_DATE.search(text):
        return int(match.group(1)), int(match.group(2)), int(match.group(3))
    if match := _WORD_DATE.search(text):
        return int(match.group(3)), _MONTHS.index(match.group(1).lower()) + 1, int(match.group(2))
    return None


def _hour(hour: str, half: str | None) -> int:
    value = int(hour)
    if not half:
        return value
    return value % 12 + (12 if half.lower().startswith("p") else 0)


def _timed(body: str) -> list[tuple[tuple[int, int, int], int, int, int]]:
    """(day, hour, minute, position) for every UTC time that can be the delisting itself: times in sentences
    that say delist/remove/cease, else (a schedule table) any time not tied to another deadline."""
    found, saying = [], []
    for pattern in (_TIME_THEN_DATE, _TIME_DATE_ZONE, _DATE_THEN_TIME, _ISO_TIMED):
        for match in pattern.finditer(body):
            # the whole sentence, also what follows the time ("... 03:00 (UTC), cancel orders in margin accounts")
            ends = [i for i in (body.find("\n", match.end()), body.find(". ", match.end())) if i >= 0]
            sentence = body[max(body.rfind("\n", 0, match.start()), body.rfind(". ", 0, match.start())) + 1:
                            min(ends, default=len(body))]
            if _OTHER_DEADLINE.search(sentence):
                continue
            g = match.groups()
            if pattern is _TIME_THEN_DATE:
                day, hour, minute = _day(g[6]), _hour(g[0], g[2] or g[5]), int(g[1])
            elif pattern is _TIME_DATE_ZONE:
                day, hour, minute = _day(g[3]), _hour(g[0], g[2]), int(g[1])
            elif pattern is _DATE_THEN_TIME:
                day, hour, minute = _day(g[0]), _hour(g[1], g[3]), int(g[2])
            else:
                day, hour, minute = _day(g[0]), int(g[1]), int(g[2])
            if day:
                found.append((day, hour, minute, match.start()))
                if _CLOSING.search(sentence):
                    saying.append(found[-1])
    return sorted(saying or found)   # earliest moment first: where pairs close on different days, warn for the first


def _effective_at(title: str, body: str) -> tuple[str | None, bool]:
    """(UTC time, whether the hour is really stated). A date alone comes back as 00:00 with False."""
    title_day = _day(title)
    for day, hour, minute, _ in _timed(body):
        if title_day is None or day == title_day:
            if when := _iso(*day, hour, minute):
                return when, True
    day = title_day
    if day is None:         # no date in the title: only a date in a sentence that speaks of the delisting
        for sentence in re.split(r"\n|\. ", body):
            if re.search(r"delist|remove|cease trading", sentence, re.I) and not _OTHER_DEADLINE.search(sentence):
                if day := _day(sentence):
                    break
    return (_iso(*day), False) if day else (None, False)


def _iso(year, month, day, hour=None, minute=None) -> str | None:
    try:
        return datetime(int(year), int(month), int(day), int(hour or 0), int(minute or 0),
                        tzinfo=timezone.utc).isoformat()
    except ValueError:
        return None


def _reason(title: str, body: str) -> str:
    """Only what the text itself states. Binance's notice lists 'regulatory requirements' as one of a
    dozen generic review factors, so a keyword anywhere in the body proves nothing."""
    if re.search(r"regulat|complian|mica|sanction", title, re.I):
        return "regulatory"
    if re.search(r"liquidity", title, re.I):
        return "low-liquidity"
    if re.search(r"periodic(ally)? review|special treatment rules|most recent reviews", body, re.I):
        return "periodic-review"
    return "unspecified"


def _spot_tickers(title: str) -> list[str]:
    parens = [t for t in re.findall(rf"\(({_TICKER})\)", title) if t not in _NOT_TICKERS and not t.isdigit()]
    if parens:
        return list(dict.fromkeys(parens))
    match = re.search(r"\b(?:de)?list(?:ing)?\b\s+(.*?)(?=\s+(?-i:[Ss]pot|[Ff]or|[Oo]n|[Tt]rading|[Ww]ith)\b|$)", title, re.I)
    if not match:
        return []
    out = []
    for part in re.split(r",|\s+and\s+|&", match.group(1)):
        part = part.strip()
        if re.fullmatch(_TICKER, part) and part.upper() not in _NOT_TICKERS and not part.isdigit():
            out.append(part)
    return list(dict.fromkeys(out))


def _from_body(body: str) -> tuple[list[str], list[str]]:
    """(tokens, pairs) from the one section of an article that lists them. Anything else on the page
    (related links, examples) is ignored; an unfamiliar layout gives nothing."""
    section = re.search(r"Token to Be Delisted\s*\n(.*?)\n\s*The delisting schedule", body, re.I | re.S)
    if section:
        return re.findall(rf"\(({_TICKER})\)\s*$", section.group(1), re.M), []
    for pattern in (r"delist the following trading pairs[^\n]*?:\s*([^\n]+)",
                    r"Affected trading pairs?(?: are as follows)?\s*:?\s*\n([^\n]+)",
                    r"\(UTC\)\s*:\s*([^\n]+)"):
        line = re.search(pattern, body, re.I)
        if line:
            return [], _PAIR.findall(line.group(1))
    return [], []


def parse(title: str, body: str = "") -> dict:
    """{spot, tokens, pairs, effective_at, reason}. ``pairs`` are single pairs removed/added; ``tokens``
    are whole assets. Heuristic: an announcement it cannot read gives empty lists, never a guess."""
    title = re.split(r"\s+and\s+convert\b", (title or "").strip())[0]   # 'list xANT ... and convert ... futures'
    empty = {"spot": False, "tokens": [], "pairs": [], "effective_at": None, "effective_time_known": False,
             "reason": "unspecified"}
    if _NOT_SPOT.search(title) or not re.search(r"\b(de)?list|removal of spot|delisting", title, re.I):
        return empty
    pairs = _PAIR.findall(title)
    tokens = [] if pairs else _spot_tickers(title)
    if not tokens and not pairs:
        tokens, pairs = _from_body(body or "")
    # upper case like the market list: OKX writes "xANT" for what trades as XANT
    return {"spot": True, "tokens": list(dict.fromkeys(t.upper() for t in tokens)),
            "pairs": list(dict.fromkeys(pairs)),
            **dict(zip(("effective_at", "effective_time_known"), _effective_at(title, body or ""))),
            "reason": _reason(title, body or "")}


def _item(exchange: str, kind: str, ident, title, url, announced_ms, body: str = "", code: str | None = None) -> dict:
    return {"exchange": exchange, "kind": kind, "id": str(ident), "title": str(title or "")[:300], "url": url,
            "announced_at": _ms_to_iso(announced_ms), "body": str(body or "")[:600], "code": code}


def _require_list(value, what: str) -> list:
    if not isinstance(value, list) or not value:
        raise ValueError(f"{what}: unexpected or empty response")
    return value


def _binance_articles(kind: str, page: int) -> list:
    """Two undocumented list paths; the second (no publish time) covers the first breaking."""
    query = f"catalogId={_BINANCE_CATALOG[kind]}&pageNo={page}&pageSize=20"
    try:
        data = get_json(f"{_BINANCE}list/query?type=1&{query}")
        articles = [a for c in ((data.get("data") or {}).get("catalogs") or []) for a in (c.get("articles") or [])]
        if articles:
            return articles
        failure: Exception = ValueError("binance: unexpected or empty response")
    except Exception as exc:  # noqa: BLE001 - try the other path before giving up
        if getattr(exc, "code", None) in (418, 429):
            raise                   # rate limited: asking elsewhere only makes it longer
        failure = exc
    try:
        return (get_json(f"{_BINANCE}catalog/list/query?{query}").get("data") or {}).get("articles") or []
    except Exception:  # noqa: BLE001 - report the first path's failure
        raise failure from None


def _binance(kind: str, page: int = 1) -> list[dict]:
    articles = _binance_articles(kind, page)
    return [_item("binance", kind, a.get("code"), a.get("title"),
                  f"https://www.binance.com/en/support/announcement/{a.get('code')}", a.get("releaseDate"),
                  code=a.get("code")) for a in _require_list(articles, "binance")]


def _okx(kind: str) -> list[dict]:
    data = get_json(_OKX.format("new-listings" if kind == "listing" else "delistings"))
    rows = [d for group in (data.get("data") or []) for d in (group.get("details") or [])]
    return [_item("okx", kind, d.get("url"), d.get("title"), d.get("url"), d.get("pTime"))
            for d in _require_list(rows, "okx")]


def _kucoin(kind: str) -> list[dict]:
    rows = (get_json(_KUCOIN.format("new-listings" if kind == "listing" else "delistings")).get("data") or {}).get("items")
    return [_item("kucoin", kind, d.get("annId"), d.get("annTitle"), d.get("annUrl"), d.get("cTime"),
                  body=d.get("annDesc")) for d in _require_list(rows, "kucoin")]


def bitget_page(answer: dict, kind: str) -> tuple[list[dict], str | None]:
    """(items, cursor of the next page). On 2026-12-23 Bitget moved the list into data.list and cTime to createdTime; both are read."""
    data = answer.get("data")
    rows = data.get("list") if isinstance(data, dict) else data
    items = [_item("bitget", kind, d.get("annId"), d.get("annTitle"), d.get("annUrl"), d.get("createdTime") or d.get("cTime"))
             for d in rows or []]
    return items, (data.get("cursor") if isinstance(data, dict) else None) or (items[-1]["id"] if items else None)


def _bitget(kind: str) -> list[dict]:
    items, _ = bitget_page(get_json(_BITGET.format("coin_listings" if kind == "listing" else "symbol_delisting")), kind)
    return _require_list(items, "bitget")


SOURCES = {"listing": {"binance": _binance, "okx": _okx, "kucoin": _kucoin, "bitget": _bitget},
           "delisting": {"binance": _binance, "okx": _okx, "kucoin": _kucoin, "bitget": _bitget}}


def fetch(exchange: str, kind: str) -> list[dict]:
    """Newest announcements of one kind from one exchange. Raises when the source cannot be read."""
    return SOURCES[kind][exchange](kind)


def binance_history(kind: str, pages: int) -> list[dict]:
    """Older Binance announcements, newest first (for backfill)."""
    items = []
    for page in range(1, pages + 1):
        items.extend(_binance(kind, page))
        time.sleep(PACE_S)
    return items


def fetch_all(kind: str = "listing", exchanges: list[str] | None = None) -> tuple[list[dict], dict[str, str]]:
    """(items, {exchange: error}) — one blocked source never hides the others, and is always named."""
    items: list[dict] = []
    errors: dict[str, str] = {}
    for name in (exchanges or list(SOURCES[kind])):
        if name not in SOURCES[kind]:
            continue
        try:
            items.extend(fetch(name, kind))
        except Exception as exc:  # noqa: BLE001 - reported to the caller, never swallowed
            errors[name] = f"{type(exc).__name__}: {exc}"
    return items, errors


def _plain_text(node) -> str:
    if not isinstance(node, dict):
        return ""
    if node.get("node") == "text":
        return str(node.get("text", ""))
    inner = "".join(_plain_text(c) for c in node.get("child", []))
    return inner + ("\n" if node.get("tag") in ("p", "li", "tr") else "")


def _page_text(page: str) -> str:
    page = re.sub(r"(?is)<(script|style|noscript|head)[^>]*>.*?</\1>", " ", page)
    page = re.sub(r"(?i)</(p|li|tr|h\d|div)>|<br\s*/?>", "\n", page)
    text = html.unescape(re.sub(r"<[^>]+>", "", page))
    return "\n".join(line.strip() for line in text.split("\n") if line.strip())


def with_body(item: dict, limit: int = 4000) -> dict:
    """Read the article of a new notice when the title is not enough: Binance always (pairs and the exact
    time are only there), others only when the title names no coin. A failed read raises."""
    if item.get("exchange") == "binance" and item.get("code"):
        data = get_json(f"{_BINANCE}detail/query?articleCode={item['code']}").get("data") or {}
        return {**item, "body": _plain_text(json.loads(data.get("body") or "{}"))[:limit]}
    parsed = parse(item["title"])
    complete = (parsed["tokens"] or parsed["pairs"]) and (item.get("kind") != "delisting"
                                                          or parsed["effective_time_known"])
    host = _ARTICLE_HOSTS.get(item.get("exchange"))
    url = urlsplit(item.get("url") or "")
    if not parsed["spot"] or complete or not host or url.scheme != "https" or url.hostname != host:
        return item
    text = _page_text(get_text(item["url"]))
    start = re.search(r"Token to Be Delisted|delist the following|Affected trading pair|Delisting time|will delist", text, re.I)
    return {**item, "body": text[max(0, start.start() - 600):][:limit]} if start else item
