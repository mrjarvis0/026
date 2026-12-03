"""Headlines published around each large event (GDELT public API, no key). Presence of a headline is
not proof it moved the price; this only collects what was being said.

    python news.py        -> data/news/<id>.json for events of 5 % or more, politely paced
"""
import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
OUT = HERE / "data" / "news"
PACE_S = 12


def fetch(start: pd.Timestamp) -> list[dict]:
    query = urllib.parse.urlencode({
        "query": "(ethereum OR bitcoin OR crypto) sourcelang:english", "mode": "artlist", "format": "json",
        "maxrecords": "15", "sort": "hybridrel",
        "startdatetime": f"{start - pd.Timedelta('12h'):%Y%m%d%H%M%S}",
        "enddatetime": f"{start + pd.Timedelta('2h'):%Y%m%d%H%M%S}"})
    with urllib.request.urlopen("https://api.gdeltproject.org/api/v2/doc/doc?" + query, timeout=90) as r:
        body = r.read().decode("utf-8", "replace")
    rows = json.loads(body).get("articles", [])  # a rate-limit notice is not JSON and raises here
    return [{"seen_utc": a["seendate"], "title": a["title"], "site": a["domain"], "url": a["url"]} for a in rows]


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    events = pd.read_csv(HERE / "data" / "out" / "events.csv", parse_dates=["start_utc"])
    big = events[events.move_pct.abs() >= 5].reindex(events.move_pct.abs().sort_values(ascending=False).index).dropna(how="all")
    failures = 0
    for n, e in enumerate(big.itertuples(), 1):
        path = OUT / f"{e.id}.json"
        if path.exists():
            continue
        for attempt in range(3):
            time.sleep(PACE_S)
            try:
                path.write_text(json.dumps(fetch(e.start_utc), ensure_ascii=False), encoding="utf-8")
                break
            except Exception as exc:
                print(f"{e.id}: {type(exc).__name__} {str(exc)[:80]}", flush=True)
                time.sleep(60)
        else:
            failures += 1
        print(f"{n}/{len(big)} {e.id}", flush=True)
        if failures >= 6:
            print("stopping: the service keeps refusing")
            break


if __name__ == "__main__":
    main()
