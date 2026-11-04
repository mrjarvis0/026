"""Checks for fetch.py with a fake client (no network, no key).  Run: python -m research.nq.test_fetch"""
from __future__ import annotations

import tempfile
from pathlib import Path

import pandas as pd

from research.nq.fetch import COLS, coverage, download, load_bars, main, quote


class _Frame:
    def __init__(self, df):
        self.df = df

    def to_df(self):
        return self.df


class FakeClient:
    """Records get_range calls; returns 3 bars from the requested start, plus junk columns."""

    def __init__(self):
        self.range_calls = []
        outer = self

        class Meta:
            def get_cost(self, **kw): return 1.23
            def get_record_count(self, **kw): return 5_000_000
            def get_billable_size(self, **kw): return 280_000_000

        class TS:
            def get_range(self, **kw):
                outer.range_calls.append(kw)
                idx = pd.date_range(kw["start"], periods=3, freq="1min", tz="UTC", name="ts_event")
                return _Frame(pd.DataFrame(
                    {"rtype": 33, "publisher_id": 1, "instrument_id": 7, "open": 1.0, "high": 2.0,
                     "low": 0.5, "close": 1.5, "volume": 10, "symbol": "NQH4"}, index=idx))

        self.metadata, self.timeseries = Meta(), TS()


def _write(d: Path, year: int, stamps: list[str]):
    idx = pd.to_datetime(stamps, utc=True)
    df = pd.DataFrame({"ts_event": idx, "open": 1.0, "high": 1.0, "low": 1.0, "close": 1.0,
                       "volume": 1, "instrument_id": 1})
    df.to_parquet(d / f"year={year}.parquet", index=False)


def test_quote_returns_cost_without_download():
    c = FakeClient()
    q = quote(c, "2010-06-06", "2026-11-04")
    assert q == {"cost_usd": 1.23, "record_count": 5_000_000, "size_bytes": 280_000_000}
    assert c.range_calls == []


def test_download_writes_one_file_per_year():
    c = FakeClient()
    with tempfile.TemporaryDirectory() as d:
        paths = download(c, "2023-12-30", "2024-01-03", Path(d))
        assert sorted(p.name for p in paths) == ["year=2023.parquet", "year=2024.parquet"]
        assert list(pd.read_parquet(paths[0]).columns) == ["ts_event", *COLS]
    assert {k["symbols"] for k in c.range_calls} == {"NQ.c.0"}
    assert {k["schema"] for k in c.range_calls} == {"ohlcv-1m"}


def test_main_without_yes_does_not_download():
    c = FakeClient()
    with tempfile.TemporaryDirectory() as d:
        assert main(["--start", "2023-01-01", "--end", "2023-02-01", "--out-dir", d], client=c) == 0
        assert list(Path(d).iterdir()) == []
    assert c.range_calls == []


def test_loader_sorts_and_drops_duplicate_timestamps():
    with tempfile.TemporaryDirectory() as d:
        _write(Path(d), 2023, ["2023-01-03 10:02", "2023-01-03 10:00", "2023-01-03 10:00", "2023-01-03 10:01"])
        bars = load_bars(Path(d))
    assert bars.index.is_unique and bars.index.is_monotonic_increasing and len(bars) == 3


def test_coverage_flags_gap():
    with tempfile.TemporaryDirectory() as d:
        _write(Path(d), 2023, ["2023-01-03 10:00", "2023-01-03 10:01", "2023-01-20 10:00"])
        cov = coverage(Path(d))
    assert int(cov.loc[0, "bars"]) == 3 and int(cov.loc[0, "gaps_gt_3d"]) == 1


def test_api_key_falls_back_to_dotenv_in_a_parent_dir():
    import os
    from research.nq.fetch import api_key
    saved = os.environ.pop("DATABENTO_API_KEY", None)
    try:
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / ".env").write_text('OTHER=1\nDATABENTO_API_KEY="db-test123"\n', encoding="utf-8")
            sub = Path(d) / "a" / "b"
            sub.mkdir(parents=True)
            assert api_key(sub) == "db-test123"
            os.environ["DATABENTO_API_KEY"] = "db-fromenv"
            assert api_key(sub) == "db-fromenv"      # real env var wins
    finally:
        os.environ.pop("DATABENTO_API_KEY", None)
        if saved is not None:
            os.environ["DATABENTO_API_KEY"] = saved


def _serve(expected_key="db-testkey"):
    """Local HTTP server speaking the Databento shapes we rely on; records every request."""
    import base64
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer
    from urllib.parse import parse_qs, urlparse

    seen = []

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a): pass

        def _go(self, form):
            u = urlparse(self.path)
            seen.append({"method": self.command, "path": u.path, "params": {**parse_qs(u.query), **form},
                         "auth": self.headers.get("Authorization")})
            want = "Basic " + base64.b64encode(f"{expected_key}:".encode()).decode()
            if self.headers.get("Authorization") != want:
                body, code = b"401 auth_invalid_username_in_basic_auth\nbad key", 401
            elif u.path.endswith("get_cost"):
                body, code = b"1.5", 200
            elif u.path.endswith("get_record_count"):
                body, code = b"1234", 200
            elif u.path.endswith("get_billable_size"):
                body, code = b"5678", 200
            else:
                body, code = (b"ts_event,rtype,publisher_id,instrument_id,open,high,low,close,volume,symbol\n"
                              b"2024-01-02T14:30:00.000000000Z,33,1,42,17000.25,17001.0,16999.5,17000.75,12,NQH4\n"), 200
            self.send_response(code)
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self): self._go({})

        def do_POST(self):
            n = int(self.headers.get("Content-Length", 0))
            self._go(parse_qs(self.rfile.read(n).decode()))

    srv = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_port}/v0", seen


def test_rest_client_roundtrip_over_real_http():
    from research.nq.fetch import HistoricalREST
    srv, base, seen = _serve()
    try:
        c = HistoricalREST("db-testkey", base_url=base)
        q = quote(c, "2024-01-02", "2024-01-03")
        assert q == {"cost_usd": 1.5, "record_count": 1234, "size_bytes": 5678}
        df = c.timeseries.get_range(dataset="GLBX.MDP3", symbols="NQ.c.0", schema="ohlcv-1m",
                                    stype_in="continuous", start="2024-01-02", end="2024-01-03").to_df()
    finally:
        srv.shutdown()
    assert df.index.name == "ts_event" and str(df.index.tz) == "UTC"
    assert df["instrument_id"].iloc[0] == 42 and df["open"].iloc[0] == 17000.25
    post = [s for s in seen if s["method"] == "POST"][0]
    assert post["path"] == "/v0/timeseries.get_range"
    assert post["params"]["encoding"] == ["csv"] and post["params"]["pretty_px"] == ["true"]
    assert post["params"]["stype_in"] == ["continuous"] and post["params"]["schema"] == ["ohlcv-1m"]


def test_rest_client_bad_key_raises_without_leaking_it():
    from research.nq.fetch import HistoricalREST
    srv, base, _ = _serve()
    try:
        c = HistoricalREST("db-wrongkey-secret", base_url=base)
        try:
            c.metadata.get_cost(dataset="GLBX.MDP3", symbols="NQ.c.0", schema="ohlcv-1m",
                                stype_in="continuous", start="2024-01-02", end="2024-01-03")
        except RuntimeError as e:
            assert "401" in str(e) and "wrongkey" not in str(e)
        else:
            raise AssertionError("no RuntimeError on 401")
    finally:
        srv.shutdown()


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
    print("OK")
