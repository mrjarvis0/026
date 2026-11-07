"""Idea Lab klines: cached, resumable, corruption-safe, gap-reporting.

Separate from ``core.data.base`` (a per-request CSV cache). Here one file per
(symbol, timeframe) is extended in place:

* format  : gzip CSV, header ``ts,Open,High,Low,Close,Volume``, ``ts`` = UTC ISO-8601 ``Z``
* writes  : atomic (temp file in the same directory + ``os.replace``), deterministic bytes
* damage  : a truncated stream / half row / bad line is dropped with everything after it;
            the valid prefix is kept and the download resumes from its last bar's UTC date
* holes   : never filled. ``continuity`` reports them; ``load`` returns them as holes
"""
from __future__ import annotations

import csv
import gzip
import hashlib
import io
import json
import math
import os
import tempfile
import urllib.request
import zlib
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Callable

import pandas as pd

from ..config import DATA_DIR

KLINES_DIR: Path = DATA_DIR / "research" / "klines"

COLUMNS = ["Open", "High", "Low", "Close", "Volume"]
HEADER = "ts," + ",".join(COLUMNS)
_TS_FMT = "%Y-%m-%dT%H:%M:%SZ"

TF_SECONDS = {"1m": 60, "5m": 300, "15m": 900, "30m": 1800,
              "1h": 3600, "2h": 7200, "4h": 14400, "1d": 86400}

PEGGED_BASES = frozenset({"USDC", "FDUSD", "TUSD", "USDP", "DAI", "EUR", "AEUR",
                          "USD1", "RLUSD", "USDE", "PYUSD", "USDS"})
MIN_BAND = 0.005  # 24 h (high-low)/last below this = stable-like, excluded
TICKER_URL = "https://api.binance.com/api/v3/ticker/24hr"
MAX_GAPS_LISTED = 20


def _tf_seconds(tf: str) -> int:
    if tf not in TF_SECONDS:
        raise ValueError(f"unsupported timeframe {tf!r}; supported: {', '.join(TF_SECONDS)}")
    return TF_SECONDS[tf]


def cache_path(symbol: str, tf: str) -> Path:
    _tf_seconds(tf)
    return KLINES_DIR / f"{symbol.replace('/', '-')}_{tf}.csv.gz"


def file_sha1(path: Path | str) -> str:
    h = hashlib.sha1()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# --- reading (damage tolerant) ----------------------------------------------------

def _decompress_prefix(raw: bytes) -> bytes:
    """Decompressed bytes of a gzip stream; never raises.

    Truncation (stream just ends, ``eof`` False) keeps the valid prefix. ANY stream error
    (bad code/distance mid-stream, CRC/length mismatch at the end) means the file is
    untrusted: a flipped bit can leave every line parseable with a wrong digit, so
    nothing is returned. Trailing bytes after a clean end of stream are ignored.
    """
    d = zlib.decompressobj(wbits=31)
    out = bytearray()
    try:
        for i in range(0, len(raw), 4096):
            out += d.decompress(raw[i:i + 4096])
            if d.eof:
                break
    except (zlib.error, EOFError, OSError, ValueError):
        return b""
    return bytes(out)


def _ohlcv_ok(o: float, h: float, l: float, c: float, v: float) -> bool:
    return l > 0 and h >= max(o, c) and l <= min(o, c) and v >= 0


def _parse_row(line: str) -> tuple[pd.Timestamp, list[float]] | None:
    parts = line.split(",")
    if len(parts) != 6:
        return None
    try:
        ts = datetime.strptime(parts[0], _TS_FMT).replace(tzinfo=timezone.utc)
        vals = [float(p) for p in parts[1:]]
    except ValueError:
        return None
    if not all(math.isfinite(v) for v in vals) or not _ohlcv_ok(*vals):
        return None
    return pd.Timestamp(ts), vals


def _read_cache(path: Path) -> pd.DataFrame | None:
    """Valid prefix of the cache as a frame (possibly empty), or None if no valid header.

    Only COMPLETE (newline-terminated) lines that parse are kept; everything from the
    first bad or out-of-order line on is dropped. Never raises on damage.
    """
    try:
        raw = path.read_bytes()
    except OSError:
        return None
    text = _decompress_prefix(raw).decode("utf-8", errors="replace")
    lines = text.split("\n")[:-1]  # the last piece has no newline: incomplete by definition
    if not lines or lines[0].strip() != HEADER:
        return None
    index, rows = [], []
    for line in lines[1:]:
        parsed = _parse_row(line.strip())
        if parsed is None or (index and parsed[0] <= index[-1]):
            break
        index.append(parsed[0])
        rows.append(parsed[1])
    df = pd.DataFrame(rows, columns=COLUMNS, index=pd.DatetimeIndex(index, tz="UTC", name="ts"), dtype=float)
    return df


def load(symbol: str, tf: str) -> pd.DataFrame:
    """The cached frame as stored: UTC DatetimeIndex, float columns, holes stay holes."""
    path = cache_path(symbol, tf)
    if not path.exists():
        raise FileNotFoundError(f"no cached klines for {symbol} {tf} at {path}; run ensure_klines first")
    df = _read_cache(path)
    if df is None:
        raise ValueError(f"cached klines for {symbol} {tf} at {path} are unreadable (no valid header)")
    return df


# --- writing ----------------------------------------------------------------------

def _write_atomic(path: Path, df: pd.DataFrame) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    buf = io.StringIO(newline="")
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["ts"] + COLUMNS)
    for ts, row in zip(df.index, df[COLUMNS].itertuples(index=False)):
        w.writerow([ts.strftime(_TS_FMT)] + [repr(float(v)) for v in row])
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=path.name + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as raw, gzip.GzipFile(fileobj=raw, mode="wb", mtime=0) as gz:
            gz.write(buf.getvalue().encode("utf-8"))
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def _clean_fetched(df: pd.DataFrame, tf_seconds: int, now: datetime) -> pd.DataFrame:
    """UTC, numeric, finite, de-duplicated, sorted, without the still-forming bar.

    Raises ValueError (naming the first offending timestamp) if a complete bar violates
    Low > 0, High >= max(Open, Close), Low <= min(Open, Close), Volume >= 0: invalid
    exchange data is never stored.
    """
    df = df[COLUMNS].apply(pd.to_numeric, errors="coerce")
    idx = pd.DatetimeIndex(df.index)
    df.index = idx.tz_localize("UTC") if idx.tz is None else idx.tz_convert("UTC")
    df.index.name = "ts"
    df = df[df.apply(lambda col: col.map(math.isfinite)).all(axis=1)]
    df = df[~df.index.duplicated(keep="last")].sort_index()
    complete = df.index + pd.Timedelta(seconds=tf_seconds) <= pd.Timestamp(now)
    df = df[complete].astype(float)
    ok = df.apply(lambda r: _ohlcv_ok(r.Open, r.High, r.Low, r.Close, r.Volume), axis=1)
    if len(df) and not ok.all():
        bad = df.index[~ok.to_numpy()][0]
        raise ValueError(f"invalid OHLCV row at {bad.strftime(_TS_FMT)}: {df.loc[bad].to_dict()}")
    return df


def ensure_klines(symbol: str, tf: str, start: str, end: str, *,
                  fetch: Callable | None = None, now: datetime | None = None) -> Path:
    """Create or extend the cache for (symbol, tf) so it covers [start, end].

    ``start``/``end`` are ``YYYY-MM-DD`` (UTC). ``end`` is clamped to today UTC and the
    still-forming last bar is dropped. An existing cache is resumed from its last good
    bar's date (that day is refetched and de-duplicated, newest row wins); a requested
    ``start`` earlier than the cache's first bar refetches from ``start``. A hole older
    than the resume day is only reported by ``continuity`` and is never repaired, unless
    a request with an earlier ``start`` refetches it.
    """
    step = _tf_seconds(tf)
    if fetch is None:
        from ..data.crypto_binance import fetch as _binance_fetch
        fetch = _binance_fetch
    now = datetime.now(timezone.utc) if now is None else now
    now = now.replace(tzinfo=timezone.utc) if now.tzinfo is None else now.astimezone(timezone.utc)

    start_d = date.fromisoformat(start)
    end_d = min(date.fromisoformat(end), now.date())
    path = cache_path(symbol, tf)

    existing = _read_cache(path) if path.exists() else None
    if existing is not None and existing.empty:
        existing = None
    fetch_start = start_d
    if existing is not None and existing.index[0].date() <= start_d:
        fetch_start = existing.index[-1].date()

    new = None
    if fetch_start <= end_d:
        got = fetch(symbol, tf, fetch_start.isoformat(), end_d.isoformat())
        new = _clean_fetched(got, step, now)
    elif existing is None:
        raise ValueError(f"start {start} is after end {end_d} (end clamped to today UTC)")

    parts = [p for p in (existing, new) if p is not None and not p.empty]
    if not parts:
        raise ValueError(f"no complete bars for {symbol} {tf} {start}..{end_d}")
    merged = pd.concat(parts)
    merged = merged[~merged.index.duplicated(keep="last")].sort_index()
    _write_atomic(path, merged)
    return path


# --- continuity -------------------------------------------------------------------

def continuity(df: pd.DataFrame, tf: str) -> dict:
    """Report missing bars between the first and last timestamp. Never fills anything.

    ``gaps`` lists up to 20 largest gaps as (first missing bar, last missing bar, n_missing),
    largest first (ties in time order); ``n_gaps`` is the total number of gaps.
    """
    step = pd.Timedelta(seconds=_tf_seconds(tf))
    idx = pd.DatetimeIndex(df.index).unique().sort_values()
    if len(idx) == 0:
        return {"expected": 0, "present": 0, "missing": 0, "n_gaps": 0, "gaps": []}
    expected = int(round((idx[-1] - idx[0]) / step)) + 1
    gaps = []
    for a, b in zip(idx[:-1], idx[1:]):
        n = int(round((b - a) / step)) - 1
        if n > 0:
            gaps.append(((a + step).strftime(_TS_FMT), (b - step).strftime(_TS_FMT), n))
    gaps.sort(key=lambda g: (-g[2], g[0]))
    return {"expected": expected, "present": len(idx), "missing": expected - len(idx),
            "n_gaps": len(gaps), "gaps": gaps[:MAX_GAPS_LISTED]}


# --- liquid universe --------------------------------------------------------------

def _http_tickers() -> list[dict]:
    req = urllib.request.Request(TICKER_URL, headers={"User-Agent": "t03-idea-lab"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _num(v) -> float | None:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) and x > 0 else None


def top_symbols(n: int = 20, quote: str = "USDT", fetch: Callable[[], list[dict]] | None = None) -> list[str]:
    """Top-``n`` ``BASE/QUOTE`` spot pairs by 24 h quote volume, minus pegged coins.

    Excluded: bases in PEGGED_BASES and pairs whose 24 h (high-low)/last < 0.005. Rows
    with missing, zero or non-numeric fields are skipped, never guessed.

    Network/JSON errors propagate (URLError, HTTPError, JSONDecodeError). ValueError
    ("no usable tickers") if the response is not a list or no row survives parsing.
    """
    tickers = (fetch or _http_tickers)()
    if not isinstance(tickers, list):
        raise ValueError("no usable tickers")
    ranked = []
    for t in tickers:
        sym = t.get("symbol") if isinstance(t, dict) else None
        if not isinstance(sym, str) or not sym.endswith(quote) or len(sym) == len(quote):
            continue
        base = sym[: -len(quote)]
        if base in PEGGED_BASES:
            continue
        qv, hi, lo, last = (_num(t.get(k)) for k in ("quoteVolume", "highPrice", "lowPrice", "lastPrice"))
        if None in (qv, hi, lo, last) or hi < lo:
            continue
        if (hi - lo) / last < MIN_BAND:
            continue
        ranked.append((qv, f"{base}/{quote}"))
    if not ranked:
        raise ValueError("no usable tickers")
    ranked.sort(key=lambda r: -r[0])
    return [s for _, s in ranked[: max(n, 0)]]
