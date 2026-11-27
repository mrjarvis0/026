"""Security tests for the sensor layer: every guard is named for the attack it blocks."""
import pytest

from agents.A003_DeFi_Flow_Intelligence.sensors import defillama, http
from agents.A003_DeFi_Flow_Intelligence.sensors.http import ResponseTooLarge, UnsafeRequest, check_url, get_json


@pytest.mark.parametrize("url", [
    "http://api.llama.fi/protocols",                    # plain http
    "https://evil.example.com/protocols",               # host not allowlisted
    "https://api.llama.fi.evil.com/protocols",          # lookalike suffix
    "https://user:pw@api.llama.fi/protocols",           # credentials in url
    "https://api.llama.fi:8443/protocols",              # non-standard port
    "file:///etc/passwd",
])
def test_unsafe_urls_are_refused_before_any_fetch(url):
    called = []
    with pytest.raises(UnsafeRequest):
        get_json(url, "D001", "x", fetcher=lambda u: called.append(u) or b"{}")
    assert not called


@pytest.mark.parametrize("slug", ["../etc/passwd", "a/b", "a b", "", "A" * 200, "x?y=1", "x#y", "-lead"])
def test_path_traversal_and_injection_in_slug_is_refused(slug):
    with pytest.raises(UnsafeRequest):
        defillama.protocol(slug, fetcher=lambda u: b"{}")


def test_valid_slug_and_pool_id_are_accepted():
    body, parsed, prov = defillama.protocol("aave-v3", fetcher=lambda u: b"{}")
    assert parsed == {} and prov.endpoint.endswith("/protocol/aave-v3")
    defillama.yield_chart("747c1d2a-c668-4682-b9f9-296708a3dd90", fetcher=lambda u: b"{}")
    with pytest.raises(UnsafeRequest):
        defillama.yield_chart("../x", fetcher=lambda u: b"{}")


def test_oversized_response_is_refused(monkeypatch):
    monkeypatch.setattr(http, "MAX_BYTES", 10)
    with pytest.raises(ResponseTooLarge):
        get_json("https://api.llama.fi/protocols", "D001", "x", fetcher=lambda u: b"[" + b"1," * 20 + b"1]")


def test_redirect_off_allowlist_is_blocked():
    h = http._SameHostRedirect()
    with pytest.raises(UnsafeRequest):
        h.redirect_request(None, None, 302, "Found", {}, "https://evil.example.com/x")


def test_allowlist_contains_only_public_https_hosts():
    assert all("." in h and not h.startswith("localhost") for h in http.ALLOWED_HOSTS)
    check_url("https://api.dexscreener.com/latest/dex/search?q=USDC")


def test_no_secret_is_sent_in_headers_or_url(monkeypatch):
    seen = {}

    def fake(url):
        seen["url"] = url
        return b"{}"
    defillama.protocol("aave-v3", fetcher=fake)
    assert "key" not in seen["url"].lower() and "token" not in seen["url"].lower()
    assert "Authorization" not in http.UA


def test_binance_klines_rejects_bad_symbol_interval_and_limit():
    import pytest
    from agents.A003_DeFi_Flow_Intelligence.sensors import binance
    from agents.A003_DeFi_Flow_Intelligence.sensors.http import UnsafeRequest
    for args in (("USDC/USDT", "1m", 0), ("USDCUSDT", "1s", 0), ("USDCUSDT&x=1", "1m", 0), ("USDCUSDT", "1m", -1)):
        with pytest.raises(UnsafeRequest):
            binance.klines(*args, fetcher=lambda u: b"[]")
    binance.klines("USDCUSDT", "1m", 0, fetcher=lambda u: b"[]")
