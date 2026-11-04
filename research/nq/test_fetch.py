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


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
    print("OK")
