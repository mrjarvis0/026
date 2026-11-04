"""Databento NQ 1-minute bars -> data/market/nq_1m/year=YYYY.parquet.

python -m research.nq.fetch --start 2010-06-06 --end 2026-11-04          # prints the exact cost, downloads nothing
python -m research.nq.fetch --start 2010-06-06 --end 2026-11-04 --yes    # downloads
Key: env DATABENTO_API_KEY or a gitignored .env (never a CLI arg, never printed).
"""
from __future__ import annotations

import argparse
import base64
import datetime as dt
import io
import json
import os
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import pandas as pd

DATASET, SCHEMA, SYMBOL = "GLBX.MDP3", "ohlcv-1m", "NQ.c.0"   # NQ.c.0 = calendar-rolled front month, unadjusted
OUT_DIR = Path("data/market/nq_1m")
COLS = ["open", "high", "low", "close", "volume", "instrument_id"]


def api_key(start: Path | None = None) -> str | None:
    """Env var first, else DATABENTO_API_KEY=... from the nearest .env up the directory tree (gitignored)."""
    if os.environ.get("DATABENTO_API_KEY"):
        return os.environ["DATABENTO_API_KEY"]
    here = (start or Path.cwd()).resolve()
    for d in (here, *here.parents):
        f = d / ".env"
        if f.is_file():
            for line in f.read_text(encoding="utf-8").splitlines():
                k, _, v = line.strip().partition("=")
                if k.strip() == "DATABENTO_API_KEY" and v.strip():
                    return v.strip().strip("\"'")
    return None


class _Result:
    def __init__(self, df: pd.DataFrame):
        self._df = df

    def to_df(self) -> pd.DataFrame:
        return self._df


class HistoricalREST:
    """Minimal stdlib client for the Databento Historical HTTP API. Same call shape as the
    `databento` package (metadata.get_cost, timeseries.get_range(...).to_df()), which has no
    Python 3.14 wheels. Key goes only into the Basic-auth header, never into errors or logs."""

    def __init__(self, key: str, base_url: str = "https://hist.databento.com/v0"):
        self._auth = "Basic " + base64.b64encode(f"{key}:".encode()).decode()
        self._base = base_url.rstrip("/")
        outer = self

        class Meta:
            def get_cost(self, **kw): return float(json.loads(outer._call("metadata.get_cost", kw)))
            def get_record_count(self, **kw): return int(json.loads(outer._call("metadata.get_record_count", kw)))
            def get_billable_size(self, **kw): return int(json.loads(outer._call("metadata.get_billable_size", kw)))

        class TS:
            def get_range(self, **kw):
                body = outer._call("timeseries.get_range",
                                   {**kw, "encoding": "csv", "compression": "none", "pretty_px": "true",
                                    "pretty_ts": "true", "map_symbols": "true"}, post=True)
                if not body.strip():
                    return _Result(pd.DataFrame(columns=COLS, index=pd.DatetimeIndex([], tz="UTC", name="ts_event")))
                df = pd.read_csv(io.BytesIO(body))
                df["ts_event"] = pd.to_datetime(df["ts_event"], utc=True)
                return _Result(df.set_index("ts_event"))

        self.metadata, self.timeseries = Meta(), TS()

    def _call(self, name: str, params: dict, post: bool = False) -> bytes:
        qs = urllib.parse.urlencode(params)
        req = urllib.request.Request(
            f"{self._base}/{name}" + ("" if post else f"?{qs}"),
            data=qs.encode() if post else None, method="POST" if post else "GET",
            headers={"Authorization": self._auth})
        try:
            with urllib.request.urlopen(req, timeout=900) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"Databento {name}: HTTP {e.code}: {e.read()[:300].decode('utf-8', 'replace')}") from None
        except urllib.error.URLError as e:
            raise RuntimeError(f"Databento {name}: {e.reason}") from None


def _query(start: str, end: str) -> dict:
    return dict(dataset=DATASET, symbols=SYMBOL, schema=SCHEMA, stype_in="continuous", start=start, end=end)


def quote(client, start: str, end: str) -> dict:
    kw = _query(start, end)
    return {"cost_usd": client.metadata.get_cost(**kw),
            "record_count": client.metadata.get_record_count(**kw),
            "size_bytes": client.metadata.get_billable_size(**kw)}


def download(client, start: str, end: str, out_dir: Path) -> list[Path]:
    """One request and one parquet file per calendar year (end is exclusive)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    s, e, paths = pd.Timestamp(start), pd.Timestamp(end), []
    for year in range(s.year, e.year + 1):
        a, b = max(s, pd.Timestamp(year=year, month=1, day=1)), min(e, pd.Timestamp(year=year + 1, month=1, day=1))
        if a >= b:
            continue
        df = client.timeseries.get_range(**_query(a.strftime("%Y-%m-%d"), b.strftime("%Y-%m-%d"))).to_df()
        if df.empty:
            continue   # reported as unobserved by coverage(), never filled in
        path = out_dir / f"year={year}.parquet"
        df[COLS].reset_index().to_parquet(path, index=False)
        paths.append(path)
    return paths


def coverage(out_dir: Path) -> pd.DataFrame:
    rows = []
    for p in sorted(out_dir.glob("year=*.parquet")):
        ts = pd.read_parquet(p, columns=["ts_event"])["ts_event"].sort_values()
        rows.append({"year": int(p.stem.split("=")[1]), "bars": len(ts), "first": ts.iloc[0], "last": ts.iloc[-1],
                     "gaps_gt_3d": int((ts.diff() > pd.Timedelta(days=3)).sum())})
    return pd.DataFrame(rows, columns=["year", "bars", "first", "last", "gaps_gt_3d"])


def load_bars(out_dir: Path, start: str | None = None, end: str | None = None) -> pd.DataFrame:
    """Reads only the needed years; sorted, duplicate timestamps dropped. end is exclusive."""
    lo = pd.Timestamp(start, tz="UTC") if start else None
    hi = pd.Timestamp(end, tz="UTC") if end else None
    parts = []
    for p in sorted(out_dir.glob("year=*.parquet")):
        y = int(p.stem.split("=")[1])
        if (lo is not None and y < lo.year) or (hi is not None and y > hi.year):
            continue
        parts.append(pd.read_parquet(p))
    if not parts:
        raise FileNotFoundError(f"no bars for {start}..{end} in {out_dir}; run research.nq.fetch first")
    bars = pd.concat(parts).set_index("ts_event").sort_index()
    bars = bars[~bars.index.duplicated(keep="last")]
    if lo is not None:
        bars = bars[bars.index >= lo]
    if hi is not None:
        bars = bars[bars.index < hi]
    return bars


def main(argv: list[str] | None = None, client=None) -> int:
    ap = argparse.ArgumentParser(description="Fetch NQ 1-minute bars from Databento.")
    ap.add_argument("--start", default="2010-06-06")
    ap.add_argument("--end", default=dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d"))
    ap.add_argument("--out-dir", type=Path, default=OUT_DIR)
    ap.add_argument("--yes", action="store_true", help="download after seeing the quote")
    a = ap.parse_args(argv)

    if client is None:
        key = api_key()
        if not key:
            print("DATABENTO_API_KEY not found (environment or a .env file in this or a parent folder).")
            return 2
        client = HistoricalREST(key)

    q = quote(client, a.start, a.end)
    print(f"{SYMBOL} {SCHEMA} {a.start} -> {a.end}: ${q['cost_usd']:.2f}, "
          f"{q['record_count']:,} records, {q['size_bytes'] / 1e6:,.0f} MB")
    if not a.yes:
        print("Nothing downloaded. Re-run with --yes to download.")
        return 0
    download(client, a.start, a.end, a.out_dir)
    print(coverage(a.out_dir).to_string(index=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
