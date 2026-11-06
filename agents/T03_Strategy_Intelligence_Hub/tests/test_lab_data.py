"""Idea Lab Task 2: cached, resumable, gap-reporting klines. No network."""
from __future__ import annotations

import gzip
import hashlib
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

T03_ROOT = Path(__file__).resolve().parent.parent
if str(T03_ROOT) not in sys.path:
    sys.path.insert(0, str(T03_ROOT))

import numpy as np
import pandas as pd
import pytest

from core.lab import data as lab_data

NOW = datetime(2024, 1, 10, 12, 30, tzinfo=timezone.utc)
HEADER = "ts,Open,High,Low,Close,Volume"


@pytest.fixture(autouse=True)
def _tmp_klines(tmp_path, monkeypatch):
    monkeypatch.setattr(lab_data, "KLINES_DIR", tmp_path / "klines")
    return tmp_path / "klines"


class FakeFetch:
    """Deterministic fake of crypto_binance.fetch; records every call."""

    def __init__(self, tf_hours=1, holes=(), version=0.0, world_end=None):
        self.calls = []
        self.step = pd.Timedelta(hours=tf_hours)
        self.holes = set(pd.Timestamp(h, tz="UTC") for h in holes)
        self.version = version
        self.world_end = world_end  # latest bar open the "exchange" has

    def __call__(self, symbol, timeframe, start, end):
        self.calls.append((symbol, timeframe, start, end))
        lo = pd.Timestamp(f"{start}T00:00:00Z")
        hi = pd.Timestamp(f"{end}T23:59:59Z")
        if self.world_end is not None:
            hi = min(hi, pd.Timestamp(self.world_end))
        idx = pd.date_range(lo, hi, freq=self.step)
        idx = idx[[t not in self.holes for t in idx]]
        if len(idx) == 0:
            raise ValueError("no data")
        base = np.asarray((idx - pd.Timestamp(0, tz='UTC')) / pd.Timedelta(hours=1), dtype=float).round() + self.version
        return pd.DataFrame(
            {"Open": base, "High": base + 1, "Low": base - 1, "Close": base + 0.5, "Volume": base * 2},
            index=idx,
        )


def _ensure(fetch, start="2024-01-01", end="2024-01-05", tf="1h", now=NOW):
    return lab_data.ensure_klines("BTC/USDT", tf, start, end, fetch=fetch, now=now)


def test_first_download_writes_cache_and_load_roundtrips(_tmp_klines):
    fake = FakeFetch()
    path = _ensure(fake)
    assert path == lab_data.cache_path("BTC/USDT", "1h")
    assert path.name == "BTC-USDT_1h.csv.gz"
    assert path.parent == _tmp_klines
    assert fake.calls == [("BTC/USDT", "1h", "2024-01-01", "2024-01-05")]
    with gzip.open(path, "rt") as fh:
        assert fh.readline().strip() == HEADER
        assert fh.readline().startswith("2024-01-01T00:00:00Z,")
    df = lab_data.load("BTC/USDT", "1h")
    assert isinstance(df.index, pd.DatetimeIndex) and str(df.index.tz) == "UTC"
    assert list(df.columns) == ["Open", "High", "Low", "Close", "Volume"]
    assert all(df[c].dtype == float for c in df.columns)
    expected = fake("BTC/USDT", "1h", "2024-01-01", "2024-01-05")
    assert len(df) == 5 * 24
    np.testing.assert_allclose(df.to_numpy(), expected.to_numpy())
    assert (df.index == expected.index).all()
    assert lab_data.file_sha1(path) == hashlib.sha1(path.read_bytes()).hexdigest()
    # no temp files left behind
    assert [p.name for p in path.parent.iterdir()] == [path.name]


def test_load_missing_file_raises_clear_error():
    with pytest.raises(FileNotFoundError, match="ETH/USDT"):
        lab_data.load("ETH/USDT", "1h")


def test_resume_fetches_only_from_last_good_day():
    _ensure(FakeFetch(), end="2024-01-03")
    fake = FakeFetch(version=0.0)
    _ensure(fake, start="2024-01-01", end="2024-01-06")
    assert len(fake.calls) == 1
    assert fake.calls[0][2] == "2024-01-03"  # last cached day, not the original start
    df = lab_data.load("BTC/USDT", "1h")
    assert len(df) == 6 * 24
    assert df.index.is_unique and df.index.is_monotonic_increasing
    assert lab_data.continuity(df, "1h")["missing"] == 0


def test_resume_dedups_keeping_newest_row():
    _ensure(FakeFetch(version=0.0), end="2024-01-02")
    _ensure(FakeFetch(version=100.0), start="2024-01-01", end="2024-01-03")
    df = lab_data.load("BTC/USDT", "1h")
    assert df.index.is_unique
    # day 2024-01-01 (before the resume day) keeps the old value, resume day onward is new
    old = df.loc["2024-01-01T05:00:00Z", "Close"]
    new = df.loc["2024-01-02T05:00:00Z", "Close"]
    base_old = (pd.Timestamp("2024-01-01T05:00:00Z") - pd.Timestamp(0, tz="UTC")) / pd.Timedelta(hours=1)
    base_new = (pd.Timestamp("2024-01-02T05:00:00Z") - pd.Timestamp(0, tz="UTC")) / pd.Timedelta(hours=1)
    assert old == base_old + 0.5
    assert new == base_new + 100.0 + 0.5


def test_earlier_start_than_cache_refetches_from_requested_start():
    _ensure(FakeFetch(), start="2024-01-03", end="2024-01-04")
    fake = FakeFetch()
    _ensure(fake, start="2024-01-01", end="2024-01-04")
    assert fake.calls[0][2] == "2024-01-01"
    assert len(lab_data.load("BTC/USDT", "1h")) == 4 * 24


def test_corrupt_tail_is_dropped_and_redownloaded():
    path = _ensure(FakeFetch(), end="2024-01-04")
    good = path.read_bytes()

    # (a) gzip truncated mid-stream
    path.write_bytes(good[: int(len(good) * 0.6)])
    fake = FakeFetch()
    _ensure(fake, end="2024-01-04")
    df = lab_data.load("BTC/USDT", "1h")
    assert len(df) == 4 * 24 and df.index.is_unique
    assert not df.isna().any().any()
    assert fake.calls[0][2] >= "2024-01-01"

    # (b) valid gzip whose last row is half written (no newline, 3 fields)
    full = [HEADER]
    exp = fake("BTC/USDT", "1h", "2024-01-01", "2024-01-02")
    for ts, r in exp.iterrows():
        full.append(f"{ts.strftime('%Y-%m-%dT%H:%M:%SZ')},{float(r.Open)!r},{float(r.High)!r},{float(r.Low)!r},{float(r.Close)!r},{float(r.Volume)!r}")
    text = "\n".join(full) + "\n2024-01-02T09:00:00Z,1.0,2."
    with gzip.open(path, "wt", newline="\n") as fh:
        fh.write(text)
    fake2 = FakeFetch()
    _ensure(fake2, end="2024-01-04")
    assert fake2.calls[0][2] == "2024-01-02"  # resumed from the last GOOD bar's day
    df = lab_data.load("BTC/USDT", "1h")
    assert len(df) == 4 * 24 and not df.isna().any().any()
    assert df.loc["2024-01-02T09:00:00Z", "Open"] != 1.0  # half row never survives

    # (b2) last row cut inside its final number: still 6 parseable fields, but no
    # newline, so it is incomplete and must not be trusted (Volume 2 != the real one)
    cut = "\n".join(full[:-1]) + "\n" + full[-1].rsplit(",", 1)[0] + ",2"
    with gzip.open(path, "wt", newline="\n") as fh:
        fh.write(cut)
    last_ts = exp.index[-1]
    assert last_ts not in lab_data.load("BTC/USDT", "1h").index  # never returned as read
    _ensure(FakeFetch(), end="2024-01-04")
    df = lab_data.load("BTC/USDT", "1h")
    assert df.loc[last_ts, "Volume"] == exp.loc[last_ts, "Volume"] != 2.0

    # (c) a complete-looking row with a non-numeric field is also a bad line
    lines = full[:10] + ["2024-01-01T09:00:00Z,x,2,3,4,5"] + full[11:]
    with gzip.open(path, "wt", newline="\n") as fh:
        fh.write("\n".join(lines) + "\n")
    fake3 = FakeFetch()
    _ensure(fake3, end="2024-01-04")
    assert len(lab_data.load("BTC/USDT", "1h")) == 4 * 24

    # (d) garbage / no valid header -> treated as empty, full redownload from start
    path.write_bytes(b"this is not gzip at all")
    fake4 = FakeFetch()
    _ensure(fake4, end="2024-01-04")
    assert fake4.calls[0][2] == "2024-01-01"
    assert len(lab_data.load("BTC/USDT", "1h")) == 4 * 24

    # (e) mid-stream bit flip: decoded prefix kept, rest redownloaded, no raise
    raw = bytearray(path.read_bytes())
    raw[len(raw) // 2] ^= 0xFF
    path.write_bytes(bytes(raw))
    _ensure(FakeFetch(), end="2024-01-04")
    df = lab_data.load("BTC/USDT", "1h")
    assert len(df) == 4 * 24 and not df.isna().any().any()


def test_failed_fetch_leaves_cache_untouched():
    path = _ensure(FakeFetch(), end="2024-01-02")
    before = path.read_bytes()

    def boom(*a, **k):
        raise RuntimeError("network down")

    with pytest.raises(RuntimeError):
        _ensure(boom, end="2024-01-05")
    assert path.read_bytes() == before
    assert [p.name for p in path.parent.iterdir()] == [path.name]


def test_future_end_is_clamped_and_forming_bar_dropped():
    # now = 2024-01-10 12:30 -> the 12:00 1h bar is still forming; 11:00 is complete
    fake = FakeFetch(world_end="2024-01-10T12:00:00Z")
    _ensure(fake, start="2024-01-09", end="2030-01-01")
    assert fake.calls[0][3] == "2024-01-10"  # end clamped to today UTC
    df = lab_data.load("BTC/USDT", "1h")
    assert df.index[-1] == pd.Timestamp("2024-01-10T11:00:00Z")


def test_unsupported_timeframe_raises():
    with pytest.raises(ValueError, match="timeframe"):
        lab_data.cache_path("BTC/USDT", "3h")
    with pytest.raises(ValueError, match="timeframe"):
        lab_data.ensure_klines("BTC/USDT", "6h", "2024-01-01", "2024-01-02", fetch=FakeFetch(), now=NOW)
    with pytest.raises(ValueError, match="timeframe"):
        lab_data.continuity(pd.DataFrame(), "7m")


def test_continuity_reports_missing_bars_and_does_not_fill():
    holes = ["2024-01-02T10:00:00Z", "2024-01-02T11:00:00Z", "2024-01-02T12:00:00Z"]
    _ensure(FakeFetch(holes=holes), end="2024-01-03")
    df = lab_data.load("BTC/USDT", "1h")
    rep = lab_data.continuity(df, "1h")
    assert rep["expected"] == 3 * 24
    assert rep["present"] == 3 * 24 - 3
    assert rep["missing"] == 3
    assert rep["gaps"] == [("2024-01-02T10:00:00Z", "2024-01-02T12:00:00Z", 3)]
    # holes stay holes
    assert pd.Timestamp("2024-01-02T11:00:00Z") not in df.index
    assert len(lab_data.load("BTC/USDT", "1h")) == 3 * 24 - 3


def test_continuity_caps_listed_gaps_at_20_largest_first_and_handles_empty():
    idx = []
    t = pd.Timestamp("2024-01-01T00:00:00Z")
    for i in range(30):  # 30 gaps of size (i % 5) + 1
        idx.append(t)
        t = t + pd.Timedelta(hours=(i % 5) + 2)
    df = pd.DataFrame({"Close": 1.0}, index=pd.DatetimeIndex(idx))
    rep = lab_data.continuity(df, "1h")
    assert len(rep["gaps"]) == 20
    sizes = [g[2] for g in rep["gaps"]]
    assert sizes == sorted(sizes, reverse=True)
    assert rep["missing"] == sum((i % 5) + 1 for i in range(29))
    empty = lab_data.continuity(pd.DataFrame(), "1h")
    assert empty == {"expected": 0, "present": 0, "missing": 0, "gaps": []}


def _t(sym, qv, hi, lo, last):
    return {"symbol": sym, "quoteVolume": qv, "highPrice": hi, "lowPrice": lo, "lastPrice": last}


def test_top_symbols_excludes_pegged_by_name_and_band():
    tickers = [
        _t("BTCUSDT", "900", "110", "90", "100"),
        _t("USDCUSDT", "5000", "1.0003", "0.9998", "1.0000"),   # pegged by name (and by band)
        _t("FDUSDUSDT", "4000", "1.2", "0.8", "1.0"),             # pegged by name, wide band
        _t("ABCUSDT", "3000", "100.1", "100.0", "100.05"),        # 0.1 % band -> stable-like
        _t("JUPUSDT", "800", "1.2", "1.0", "1.1"),                # base ends in UP: must stay
        _t("SYRUPUSDT", "700", "2.2", "2.0", "2.1"),              # ditto
        _t("ETHUSDT", "850", "55", "45", "50"),
        _t("BADUSDT", "abc", "2", "1", "1.5"),                    # bad number
        _t("ZEROUSDT", "100", "2", "1", "0"),                     # zero last
        _t("NONEUSDT", None, "2", "1", "1.5"),                    # missing
        {"symbol": "BTCEUR", "quoteVolume": "9999", "highPrice": "2", "lowPrice": "1", "lastPrice": "1.5"},
        _t("BNBBTC", "9999", "2", "1", "1.5"),                    # wrong quote
        _t("NANUSDT", "100", "nan", "1", "1.5"),                  # non-finite
    ]
    got = lab_data.top_symbols(n=20, quote="USDT", fetch=lambda: tickers)
    assert got == ["BTC/USDT", "ETH/USDT", "JUP/USDT", "SYRUP/USDT"]
    assert lab_data.top_symbols(n=2, fetch=lambda: tickers) == ["BTC/USDT", "ETH/USDT"]
    assert lab_data.top_symbols(n=0, fetch=lambda: tickers) == []
