"""Normalization (layer: normalization). Feed rows -> A007's canonical record.

Written against the REAL dump shape (LuxAlgo market-trackers-data, CC0), not a fixture:
congress rows carry `member.name` / `transactedAt` / `side`, insider rows carry
`insider.name` / `code` / `acquiredDisposed`. An earlier version read a hand-written mock
shape, so every live row normalized to None.

The one judgement this module makes is `side`, and it makes it narrowly on purpose --
see SEC_CODE_SIDE.
"""
import hashlib

# SEC Form 3/4/5 transaction codes. ONLY an open-market purchase or sale is a decision to
# buy or sell. A grant (A), option exercise (M), tax withholding (F), gift (G), disposition
# to the issuer (D), conversion (C) and "other" (J) are not: an executive awarded shares did
# not choose to buy them, and reading that as a purchase would invent a trade the filing does
# not report. 27% of live rows carry no code at all (Form 3 initial holdings, derivative
# lines); those are side-less too. Anything not in this map has no side, and a side-less row
# never reaches a direction-matching detector.
SEC_CODE_SIDE = {"P": "buy", "S": "sell"}

# Congressional PTR disclosures. "exchange" and the partial-sale variants are not a plain
# direction, so they get no side rather than a guessed one.
CONGRESS_SIDE = {"buy": "buy", "purchase": "buy", "sell": "sell", "sale": "sell"}


def insider_side(code):
    """'P'/'S' -> 'buy'/'sell'. Every other SEC code, and a missing one, -> None."""
    if not code:
        return None
    return SEC_CODE_SIDE.get(str(code).strip().upper())


def congress_side(side):
    """'buy'/'sell' (and the Purchase/Sale wording) -> canonical. Anything else -> None."""
    if not side:
        return None
    return CONGRESS_SIDE.get(str(side).strip().lower())


def _natural_id(*parts):
    """Fallback identity, used only when the publisher gave a row no id of its own."""
    key = "|".join("" if p is None else str(p).strip().lower() for p in parts)
    return hashlib.sha1(key.encode("utf-8")).hexdigest()[:16]


def _ticker(raw):
    """Upper-cased symbol, or None. The feed leaves `ticker` null when the filing named no
    trading symbol -- 93% of congressional rows (bonds, funds, structured notes). Coercing
    those to "" would collect them under one phantom ticker."""
    t = raw.get("ticker")
    return t.strip().upper() if isinstance(t, str) and t.strip() else None


def _amount_range(raw):
    """(min, max) as the publisher's own integers, or (None, None) when nothing was disclosed.
    (0, 0) is not used: "amount not disclosed" and "$0 traded" are different facts."""
    rng = raw.get("amountRange")
    if not isinstance(rng, dict):
        return None, None
    lo, hi = rng.get("min"), rng.get("max")
    lo = lo if isinstance(lo, (int, float)) else None
    hi = hi if isinstance(hi, (int, float)) else None
    return lo, hi


def _provenance(raw):
    """(source_url, confidence, needs_review). No provenance block -> no invented source."""
    p = raw.get("provenance")
    if not isinstance(p, dict):
        return None, None, False
    url = p.get("sourceUrl")
    return (url if isinstance(url, str) else None), p.get("confidence"), bool(p.get("needsReview"))


def _number(value):
    return value if isinstance(value, (int, float)) else None


def normalize_congress_row(raw):
    """One congressional Periodic Transaction Report line -> canonical record."""
    member = raw.get("member") if isinstance(raw.get("member"), dict) else {}
    amount_min, amount_max = _amount_range(raw)
    source_url, confidence, needs_review = _provenance(raw)
    ticker = _ticker(raw)
    return {
        "id": raw.get("id") or _natural_id("congress", member.get("name"), ticker,
                                           raw.get("transactedAt"), raw.get("side"),
                                           amount_min, amount_max, raw.get("rowIndex")),
        "politician": member.get("name"),
        "bioguide_id": member.get("bioguideId"),
        "party": member.get("party"),
        "state": member.get("state"),
        "chamber": raw.get("chamber"),
        "ticker": ticker,
        "asset_type": raw.get("assetType"),
        "asset_description": raw.get("assetDescription"),
        "owner": raw.get("owner"),
        "side": congress_side(raw.get("side")),
        "raw_side": raw.get("side"),
        "transaction_date": raw.get("transactedAt"),
        "filing_date": raw.get("filedAt"),
        "amount_min": amount_min,
        "amount_max": amount_max,
        "source_url": source_url,
        "source_confidence": confidence,
        "needs_review": needs_review,
        "source_id": "S119",
    }


def normalize_insider_row(raw):
    """One SEC Form 3/4/5 ownership line -> canonical record."""
    insider = raw.get("insider") if isinstance(raw.get("insider"), dict) else {}
    source_url, confidence, needs_review = _provenance(raw)
    ticker = _ticker(raw)
    shares, price = _number(raw.get("shares")), _number(raw.get("pricePerShare"))
    return {
        "id": raw.get("id") or _natural_id("insider", insider.get("name"), ticker,
                                           raw.get("transactedAt"), raw.get("code"), shares, price),
        "insider_name": insider.get("name"),
        "insider_cik": insider.get("cik"),
        "insider_title": insider.get("title"),
        "is_director": bool(insider.get("isDirector")),
        "is_officer": bool(insider.get("isOfficer")),
        "is_ten_pct_owner": bool(insider.get("isTenPctOwner")),
        "issuer_name": raw.get("issuerName"),
        "issuer_cik": raw.get("issuerCik"),
        "ticker": ticker,
        "form_type": raw.get("formType"),
        "sec_code": raw.get("code"),
        "side": insider_side(raw.get("code")),
        "security_title": raw.get("securityTitle"),
        "is_derivative": bool(raw.get("isDerivative")),
        "transaction_date": raw.get("transactedAt"),
        "filing_date": raw.get("filedAt"),
        "shares": shares,
        "price": price,
        "value": (shares * price) if (shares is not None and price is not None) else None,
        "shares_owned_after": _number(raw.get("sharesOwnedAfter")),
        "source_url": source_url,
        "source_confidence": confidence,
        "needs_review": needs_review,
        "source_id": "S028",
    }
