"""Public incident lists and the prices around them. No key, nothing private sent. One request a second to SlowMist.

    python research/incidents/fetch.py list      SlowMist archive -> data/research/incidents/slowmist.json
    python research/incidents/fetch.py names     the agent's own name -> coin table -> book.json
    python research/incidents/fetch.py prices    1h candles around each event of events.json (written by study.py)
"""
import json
import sys
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from agents.A003_DeFi_Flow_Intelligence.normalization import incidents as inc  # noqa: E402

DATA = ROOT / "data" / "research" / "incidents"
HOUR = 3_600_000


def get(url: str, timeout: float = 30, tries: int = 3) -> bytes:
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "026-A003/0.1 (read-only research)"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except OSError:
            if attempt == tries - 1:
                raise
            time.sleep(3 * (attempt + 1))
    raise RuntimeError("unreachable")


def put(name: str, obj) -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    (DATA / name).write_text(json.dumps(obj, indent=0, ensure_ascii=False), encoding="utf-8")


def archive(pages: int = 112) -> None:
    """Two pages at a time, each kept as it comes: the site needs 5 to 10 s a page. 112 pages reach back to 2021."""
    folder = DATA / "pages"
    folder.mkdir(parents=True, exist_ok=True)

    def one(page: int) -> None:
        path = folder / f"{page:03d}.json"
        if not path.exists():
            path.write_text(json.dumps(inc.slowmist(get(f"https://hacked.slowmist.io/?c=&page={page}", 60).decode("utf-8")),
                                       ensure_ascii=False), encoding="utf-8")
            time.sleep(1)
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(one, range(1, pages + 1)))
    seen, rows = set(), []
    for path in sorted(folder.glob("*.json")):
        for r in json.loads(path.read_text(encoding="utf-8")):  # a new entry during the run moves one row to the next page
            if (r["name"], r["day"]) not in seen and r["day"] >= "2021":
                seen.add((r["name"], r["day"]))
                rows.append(r)
    put("slowmist.json", rows)
    print(len(rows), "entries,", sum(r["alert_ms"] is not None for r in rows), "with an alert time, back to", rows[-1]["day"])


def book() -> None:
    from agents.A003_DeFi_Flow_Intelligence.incidents import coin_names
    DATA.mkdir(parents=True, exist_ok=True)
    got = coin_names(int(time.time()), DATA / "names.json")
    put("book.json", got)
    print(len(got), "names,", sum(v is None for v in got.values()), "of them shared by two coins")


def candles(symbol: str, start: int, hours: int) -> list:
    q = urllib.parse.urlencode({"symbol": symbol, "interval": "1h", "startTime": start, "limit": hours})
    return [[k[0], float(k[1])] for k in json.loads(get(f"https://data-api.binance.vision/api/v3/klines?{q}"))]


def prices() -> None:
    events = json.loads((DATA / "events.json").read_text(encoding="utf-8"))
    wanted = {(s, e["start"]) for e in events for s in (e["coin"] + "USDT", "BTCUSDT")}
    with ThreadPoolExecutor(6) as pool:
        got = list(pool.map(lambda w: [*w, candles(w[0], w[1], 230)], sorted(wanted)))
    put("prices.json", got)
    print(len(got), "price windows")


if __name__ == "__main__":
    {"list": archive, "names": book, "prices": prices}[sys.argv[1]]()
