import gzip

from agents.A013_Arbitrage_Detection_Intelligence import cli
from agents.A013_Arbitrage_Detection_Intelligence.core import config
from agents.A013_Arbitrage_Detection_Intelligence.core.history import download, run_history
from agents.A013_Arbitrage_Detection_Intelligence.core.store import Store
from agents.A013_Arbitrage_Detection_Intelligence.core.types import Quote

MIN = 60_000
NOW_MS = 100 * 86_400_000


class HistMarket:
    """1-minute candles for every minute before NOW_MS, 1000 per page; can refuse old requests like gate."""
    def __init__(self, refuse_older_than_ms=None, always_raise=False):
        self.refuse_older_than_ms, self.always_raise = refuse_older_than_ms, always_raise
        self.quotes = {"gate": {"AAA/USDT": Quote(1, 1, 1e6), "BBB/USDT": Quote(1, 1, 9e6), "CCC/USDT": Quote(1, 1, 5e6)},
                       "kucoin": {"AAA/USDT": Quote(1, 1, 1e6), "BBB/USDT": Quote(1, 1, 9e6)}}

    def ohlcv(self, exchange, symbol, since_ms, limit=1000):
        if self.always_raise:
            raise ConnectionError("down")
        if self.refuse_older_than_ms is not None and since_ms < self.refuse_older_than_ms:
            raise ValueError("candlestick too long ago")
        first = -(-since_ms // MIN) * MIN                      # next whole minute at or after `since`
        return [[t, 1.0, 2.0, 0.5, 1.5, 10.0] for t in range(first, min(first + limit * MIN, NOW_MS), MIN)]

    def prices(self):
        return self.quotes, []

    def symbols(self, exchange):
        return set(self.quotes.get(exchange, {}))


def read(path):
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        return fh.read().splitlines()


def test_download_pages_without_duplicates(tmp_path):
    rows = download(HistMarket(), "gate", "AAA/USDT", 1, tmp_path, NOW_MS)
    lines = read(tmp_path / "gate_AAA_USDT_1m.csv.gz")
    assert rows == 1440 and len(lines) == 1441 and lines[0] == "ts,open,high,low,close,volume"
    stamps = [int(line.split(",")[0]) for line in lines[1:]]
    assert stamps == sorted(set(stamps)) and stamps[0] == NOW_MS - 1440 * MIN and stamps[-1] == NOW_MS - MIN


def test_download_retries_from_recent_when_too_old(tmp_path):
    market = HistMarket(refuse_older_than_ms=NOW_MS - 9_100 * MIN)           # gate: at most 10,000 points back
    assert download(market, "gate", "AAA/USDT", 60, tmp_path, NOW_MS) == 9000


def test_download_never_raises(tmp_path):
    assert download(HistMarket(always_raise=True), "gate", "AAA/USDT", 1, tmp_path, NOW_MS) == 0
    assert list(tmp_path.glob("*")) == []


def test_run_history_falls_back_to_volume_coins_on_two_exchanges(tmp_path):
    store = Store(tmp_path / "h.db")
    out = run_history(HistMarket(), store, config.load(), NOW_MS, coins=1, days=1)
    assert sorted(out) == ["gate_BBB_USDT_1m.csv.gz", "kucoin_BBB_USDT_1m.csv.gz"]     # CCC is on one exchange only
    assert all(rows == 1440 for rows in out.values())
    assert (config.HISTORY_DIR / "gate_BBB_USDT_1m.csv.gz").exists()


def test_run_history_prefers_coins_with_gap_hits(tmp_path):
    store = Store(tmp_path / "h.db")
    store.bump_coin_hits(["AAA"], 1.0)
    out = run_history(HistMarket(), store, config.load(), NOW_MS, coins=1, days=1)
    assert sorted(out) == ["gate_AAA_USDT_1m.csv.gz", "kucoin_AAA_USDT_1m.csv.gz"]


def test_history_cli_writes_files(monkeypatch, capsys):
    monkeypatch.setattr(cli, "_make_market", HistMarket)
    monkeypatch.setattr(cli, "_now", lambda: NOW_MS / 1000)
    assert cli.main(["history", "--coins", "1", "--days", "1"]) == 0
    assert (config.HISTORY_DIR / "gate_BBB_USDT_1m.csv.gz").exists()
    assert "gate_BBB_USDT_1m.csv.gz" in capsys.readouterr().out
