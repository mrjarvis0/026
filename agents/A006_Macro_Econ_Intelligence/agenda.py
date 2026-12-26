"""The calendar: dates, expectations and results, put together in one file, data/macro/calendar.json.

Nobody types a date. Several lists say when a release comes; a later one in `LAYERS` knows better than an earlier one, and a difference is
noted. config/schedule.yaml is only what is left when a list cannot be read.
A forecast is frozen when its release is out: what was known before is never changed afterwards. Every result and every date that moved is
also a line in data/macro/log.jsonl, with the time it was read here."""
from __future__ import annotations

import json
import os
import time
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

from agents.A006_Macro_Econ_Intelligence import forecasts as fc, groups as g, sources as s, world as w

ROOT = Path(__file__).resolve().parents[2]
FILE = ROOT / "data" / "macro" / "calendar.json"
H, D = 3600, 86400
KEEP, AHEAD = 90 * D, 400 * D
EVERY = {"copy": D, "fed": 12 * H, "bea": 12 * H, "nyfed": 12 * H, "ecb": 2 * D, "boe": 2 * D, "boj": D, "rbi": 6 * H, "week": H, "kalshi": 2 * H, "nowcast": 12 * H}
DATES = ("copy", "fed", "bea", "nyfed", "ecb", "boe", "boj", "rbi", "week")
RETRY = 15 * 60
WATCH = 10 * D         # how long a missing result is looked for: a laptop that was off finds it later, with the hour it was read
TRIES = (20, 50, 80, 120, 180, 240, 300, 420, 600, 900, 1200)   # seconds after a release
LEAD, STAY = 12 * 60, 20 * 60   # `follow` waits for a release this long before it, and stays this long after it
BLS_PER_DAY = 24       # its open interface allows 25 a day without a key
BY_HAND = {"jolts", "cpi", "jobs", "ppi"}
INDIA = {"in_cpi", "in_iip", "in_gdp"}
READ = {"fomc", "pce", "gdp", "retail", "rbi", *BY_HAND, *INDIA}


def iso(t: float) -> str:
    return datetime.fromtimestamp(t, timezone.utc).isoformat()


def ts(text: str) -> float:
    return datetime.fromisoformat(text).timestamp()


def load(path: Path = FILE) -> dict:
    try:
        d = json.loads(path.read_text(encoding="utf-8"))
        return d if d["schema"] == 1 and isinstance(d["events"], list) and isinstance(d["sources"], dict) else {"schema": 1, "events": [], "sources": {}}
    except (OSError, ValueError, KeyError, TypeError):
        return {"schema": 1, "events": [], "sources": {}}


def save(state: dict, path: Path = FILE) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(state, indent=1, ensure_ascii=False), encoding="utf-8")
    for _ in range(20):     # Windows refuses while another program has the file open for a moment
        try:
            return os.replace(tmp, path)
        except PermissionError:
            time.sleep(.05)
    os.replace(tmp, path)


def event(group: str | None, moment: datetime, source: str, title: str | None = None, country: str | None = None, key: str | None = None) -> dict:
    known = g.GROUPS.get(group)
    day = g.day_of(group, moment) if known else moment.date().isoformat()
    return {"id": key or f"{group}:{day}", "group": group or "other", "day": day, "at": moment.isoformat(), "timed": bool(not known or known.clock),
            "country": known.country if known else country, "title": known.title if known else title, "moves": known.moves if known else {},
            "quiet": g.quiet(group, moment) if known else None, "source": source, "note": None, "figures": {}}


def combine(layers: list[tuple[str, dict[str, list[str]], bool]]) -> dict[str, dict[str, tuple[str, str | None]]]:
    """(name, lists, whole), the least sure first -> group -> day -> (name, note). A whole list speaks for every month from its first to its last
    day: what it leaves out is off. The others only speak for the months they name."""
    out: dict[str, dict[str, tuple[str, str | None]]] = {}
    for name, lists, whole in layers:
        for group, days in lists.items():
            have, months = out.setdefault(group, {}), {d[:7] for d in days}
            if not days:
                continue
            for m in {d[:7] for d in have if min(months) <= d[:7] <= max(months)} | months if whole else months:
                was = sorted(d for d in have if d[:7] == m)
                now = sorted(d for d in days if d[:7] == m)
                note = f"date changed: {name} says {', '.join(now)}, {have[was[0]][0]} said {', '.join(was)}" if was and now and was != now else None
                for d in was:
                    del have[d]
                have.update({d: (name, note) for d in now})
    return out


def merge(official: dict[str, dict[str, tuple[str, str | None]]], week: dict | None, old: list[dict], now: float, week_read_at: str | None = None) -> tuple[list[dict], list[dict]]:
    """All events, and what changed since the last look. The weekly list knows the exact hour and a late change of date, so it wins in its week."""
    out: dict[str, dict] = {}
    for group, days in official.items():
        for day, (source, note) in days.items():
            e = event(group, g.at(group, day), source)
            e["note"] = note
            if now - KEEP <= ts(e["at"]) <= now + AHEAD:
                out[e["id"]] = e
    if week:
        first, last = week["first"], week["last"]
        seen = {(r["group"], g.day_of(r["group"], datetime.fromtimestamp(r["at"], timezone.utc))) for r in week["rows"] if r["group"]}
        for e in list(out.values()):
            known = g.GROUPS[e["group"]]
            if not (first <= e["day"] <= last) or (e["group"], e["day"]) in seen or not known.feed or known.currency == "INR":
                continue
            elsewhere = [d for grp, d in seen if grp == e["group"] and f"{grp}:{d}" not in out]
            if elsewhere:
                out.pop(e["id"])
                m = event(e["group"], g.at(e["group"], elsewhere[0]), e["source"])
                m["note"] = f"moved: {e['source']} says {e['day']}, this week's list {elsewhere[0]}"
                out[m["id"]] = m
            else:
                e["note"] = "not in this week's list: the date may have changed"
        for r in week["rows"]:
            moment = datetime.fromtimestamp(r["at"], timezone.utc)
            key = f"{r['group']}:{g.day_of(r['group'], moment)}" if r["group"] else f"other:{r['currency']}:{r['name']}:{moment.date()}"
            e = out.setdefault(key, event(r["group"], moment, "this week's list (Forex Factory, unofficial)", f"{r['currency']} {r['name']}", r["currency"], key))
            if r["group"] and e["timed"]:
                e["at"], e["quiet"] = moment.isoformat(), g.quiet(r["group"], moment)
            if r["name"] not in (g.GROUPS[r["group"]].marks if r["group"] else ()):
                e["figures"][r["name"]] = {"forecast": r["forecast"], "previous": r["previous"], "forecast_from": fc.FF, "forecast_read_at": week_read_at, "actual": None}
    changes, before = [], {e["id"]: e for e in old}
    for k, was in before.items():
        e = out.get(k)
        if e is None:
            if now - KEEP <= ts(was["at"]) < now:
                out[k] = was            # past: stays as it was seen
            elif was["group"] != "other" and ts(was["at"]) >= now:
                changes.append({"kind": "date_dropped", "id": k, "title": was["title"], "at": was["at"]})
            continue
        for name, f in was["figures"].items():
            mine = e["figures"].get(name)
            if ts(e["at"]) <= now or mine is None:
                e["figures"][name] = f  # released: forecast and previous stay as they were read before
        for extra in ("tries", "tried_at"):
            if extra in was:
                e[extra] = was[extra]
    for k, e in out.items():
        if before and k not in before and e["group"] in official and ts(e["at"]) >= now and ts(e["at"]) <= now + AHEAD - 2 * D:
            changes.append({"kind": "date_added", "id": k, "title": e["title"], "at": e["at"]})
    return sorted(out.values(), key=lambda e: (e["at"], e["id"])), changes


def surprise(f: dict) -> float | None:
    a, b = s.number(f.get("actual")), s.number(f.get("forecast"))
    return round(a[0] - b[0], 4) if a and b and a[1] == b[1] else None


def next_try(age: float) -> float:
    """Seconds after the release of the first look that comes later than `age`: close together at first, every 20 minutes for two hours, then
    every three hours. A day without a result stays inside the questions BLS allows."""
    later = [t for t in TRIES if t > age]
    if later:
        return later[0]
    step = 1200 if age < 2 * H else 3 * H
    return (age // step + 1) * step


def due(e: dict, now: float) -> bool:
    if e["group"] not in READ or any(f.get("actual") for f in e["figures"].values()):
        return False
    at = ts(e["at"])
    return next_try(max(0.0, e.get("tried_at", at) - at)) <= now - at <= WATCH


def results(events: list[dict], state: dict, now: float, get) -> tuple[list[dict], list[str]]:
    """Read what is out. Nothing found is no error for two hours: publishers are late."""
    todo, new, failed = [e for e in events if due(e, now)], [], []
    lists: dict[str, list[dict]] = {}

    def news(url: str) -> list[dict]:
        if url not in lists:
            lists[url] = s.news(get(url))
        return lists[url]
    today, numbers = iso(now)[:10], None
    used = state["sources"].setdefault("bls", {"day": today, "asked": 0})
    if used.get("day") != today:
        used.update(day=today, asked=0)
    asked = sorted({e["group"] for e in todo} & BY_HAND)
    for e in todo:
        e["tried_at"], e["tries"] = now, e.get("tries", 0) + 1
        try:
            if e["group"] in BY_HAND:
                if numbers is None:
                    if used["asked"] >= BLS_PER_DAY:
                        raise ValueError(f"{BLS_PER_DAY} questions to BLS today, no more until tomorrow")
                    used["asked"] += 1
                    numbers = s.bls(get(s.BLS, s.bls_body(asked, int(today[:4]))))
                got, url = s.bls_figures(e["group"], numbers, g.month_of(e["group"], e["day"])), s.BLS
            elif e["group"] == "fomc":
                link = next((i["link"] for i in news(s.FED_NEWS) if i["day"] == e["day"] and "FOMC statement" in i["title"]), None)
                got, url = (s.statement(get(link)) if link else {}), link
            elif e["group"] == "pce":
                link = s.pce_link(news(s.BEA_NEWS), e["day"])
                got, url = (s.pce(get(link)) if link else {}), link
            elif e["group"] == "gdp":
                got, url = s.gdp(news(s.BEA_NEWS), e["day"]), s.BEA_NEWS
            elif e["group"] == "rbi":
                url = w.rbi_link(get(w.RBI_POLICY))
                said = w.rbi(get(url))
                got = {"RBI Repo Rate": f"{said['rate']:.2f}%"} if said["day"] == e["day"] else {}
            elif e["group"] in INDIA:
                url = w.india_url(e["group"], e["day"])
                got = w.india_figure(e["group"], e["day"], get(url))
            else:
                got, url = s.retail(news(s.CENSUS), e["day"]), s.CENSUS
        except (OSError, ValueError, KeyError, TypeError) as exc:
            failed.append(f"{e['id']}: {type(exc).__name__}: {exc}")
            continue
        for name, value in got.items():
            f = e["figures"].setdefault(name, {"forecast": None, "previous": None})
            f.update(actual=value, read_at=iso(now), result_from=url)
            f["surprise"] = surprise(f)
            f["seconds_after"] = round(now - ts(e["at"]))
        if got:
            new.append({"kind": "result", "id": e["id"], "title": e["title"], "at": e["at"], "figures": {n: e["figures"][n] for n in got}})
    return new, failed


@contextmanager
def alone(path: Path = FILE):
    """True while no other process looks: the supervisor and the wake-up task may meet, and the later writer would drop the other's result."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.with_name("poll.lock").open("a+") as fh:
        try:
            if os.name == "nt":
                import msvcrt
                fh.seek(0)
                msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            yield False
            return
        yield True      # the lock goes with the file


def _nyfed(now: float, get) -> dict[str, list[str]]:
    """This month and the next one."""
    out: dict[str, list[str]] = {}
    first = datetime.fromtimestamp(now, timezone.utc).replace(day=1)
    for d in (first, (first + timedelta(days=32)).replace(day=1)):
        for group, days in s.nyfed_dates(get(s.nyfed_url(d.year, d.month)), d.year, d.month).items():
            out.setdefault(group, []).extend(days)
    return out


def _kalshi(events: list[dict], now: float, get) -> dict[str, dict[str, str]]:
    """event id -> figure -> what is traded, for the releases of the next 45 days. One question that fails does not take the others along."""
    out, answered, broken = {}, 0, None
    for e in events:
        if 0 < ts(e["at"]) - now < 45 * D:
            for ticker, name in fc.tickers(e["group"], e["day"]).items():
                try:
                    v = fc.middle(get(fc.KALSHI_URL.format(event=ticker)), name)
                    answered += 1
                except (OSError, ValueError, KeyError, TypeError) as exc:
                    broken = exc
                    continue
                if v:
                    out.setdefault(e["id"], {})[name] = v
    if broken and not answered:
        raise broken
    return out


def poll(path: Path = FILE, now: float | None = None, get=s.get, schedule: Path = s.SCHEDULE, quick: bool = False) -> dict:
    """One look: read what is old (quick: nothing, only results), put it together, fetch results that are out. Returns {"changes", "failed", "alive"};
    alive = at least one source of dates answers. The file is always written."""
    now = now or time.time()
    state, failed = load(path), []
    src, today = state["sources"], iso(now)[:10]

    def read(name: str, url: str, fetch) -> dict | list | None:
        me = src.setdefault(name, {"url": url, "read_at": None, "tried_at": None, "error": None, "data": None})
        fresh = me["read_at"] and now - ts(me["read_at"]) < EVERY[name]
        if not quick and not fresh and not (me["tried_at"] and me["error"] and now - ts(me["tried_at"]) < RETRY):
            me["tried_at"] = iso(now)
            try:
                me["data"], me["read_at"], me["error"] = fetch(), iso(now), None
            except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError) as exc:
                me["error"] = f"{type(exc).__name__}: {exc}"[:200]
                failed.append(f"{name}: {me['error']}")
        return me["data"]
    page = lambda url, parse: lambda: parse(get(url))  # noqa: E731
    only = lambda group, days: {group: days} if days else {}  # noqa: E731
    typed = {k: v for k, v in s.schedule(schedule).items()}
    rbi = read("rbi", w.RBI_POLICY, lambda: w.rbi(get(w.rbi_link(get(w.RBI_POLICY)))))
    layers = [("the typed list", {k: v["days"] for k, v in typed.items()}, False),
              ("India's statistics ministry (its fixed days)", w.india_days(today), False),
              ("a copy of the agencies' schedules", read("copy", s.COPY, page(s.COPY, s.copy_dates)) or {}, True),
              ("BEA", read("bea", s.BEA_DATES, page(s.BEA_DATES, s.bea_dates)) or {}, True),
              ("Federal Reserve", read("fed", s.FED_DATES, page(s.FED_DATES, lambda t: s.fed_dates(t, int(today[:4])))) or {}, True),
              ("ECB", only("ecb", read("ecb", w.ECB_DATES, page(w.ECB_DATES, w.ecb))), True),
              ("Bank of England", only("boe", read("boe", w.BOE_DATES, page(w.BOE_DATES, w.boe))), True),
              ("Bank of Japan", only("boj", read("boj", w.BOJ_DATES, page(w.BOJ_DATES, w.boj))), True),
              ("Reserve Bank of India", {"rbi": [rbi["day"], rbi["next"]] if rbi["day"] else [rbi["next"]]} if rbi else {}, False),
              ("New York Fed", read("nyfed", s.NYFED, lambda: _nyfed(now, get)) or {}, False)]
    official = combine(layers)
    weekly = read("week", s.WEEK, page(s.WEEK, s.week))
    events, changes = merge(official, weekly, state["events"], now, src["week"]["read_at"])
    traded = read("kalshi", fc.KALSHI_URL, lambda: _kalshi(events, now, get)) or {}
    fc.attach(events, traded, read("nowcast", fc.NOWCAST_URL, page(fc.NOWCAST_URL, fc.nowcast)) or {}, iso(now))
    new, bad = results(events, state, now, get)
    state.update(as_of=iso(now), events=events, ends={k: max(days) for k, days in official.items() if days})
    save(state, path)
    if changes + new:
        with (path.parent / "log.jsonl").open("a", encoding="utf-8") as fh:
            fh.writelines(json.dumps({"logged_at": iso(now), **c}, ensure_ascii=False) + "\n" for c in changes + new)
    return {"changes": changes + new, "failed": failed + bad, "alive": any(src[k]["error"] is None for k in DATES)}


def close_by(events: list[dict], now: float) -> dict | None:
    """The release that is about to come out or just did, and whose result is still missing."""
    return next((e for e in events if e["group"] in READ and -LEAD <= now - ts(e["at"]) < STAY and not any(f.get("actual") for f in e["figures"].values())), None)


def follow(path: Path = FILE, get=s.get, clock=time.time, sleep=time.sleep, schedule: Path = s.SCHEDULE):
    """One look; and when a release is close, stay and look again within seconds of it until its result is there. Yields every look."""
    yield poll(path, clock(), get, schedule)
    while (e := close_by(load(path)["events"], clock())) is not None:
        at = ts(e["at"])
        sleep(max(1.0, at + next_try(max(0.0, e.get("tried_at", at) - at)) - clock()))
        yield poll(path, clock(), get, schedule, quick=True)
