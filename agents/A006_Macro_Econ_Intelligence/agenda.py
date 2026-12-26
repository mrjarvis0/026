"""The calendar: official dates, this week's list and the results, put together in one file, data/macro/calendar.json.

A forecast is frozen when its release is out: what was known before is never changed afterwards. Every result and every date that moved is
also a line in data/macro/log.jsonl, with the time it was read here."""
from __future__ import annotations

import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

from agents.A006_Macro_Econ_Intelligence import groups as g, sources as s

ROOT = Path(__file__).resolve().parents[2]
FILE = ROOT / "data" / "macro" / "calendar.json"
H, D = 3600, 86400
KEEP, AHEAD = 90 * D, 400 * D
EVERY = {"fed": 12 * H, "bea": 12 * H, "week": H}   # the weekly list asks for few readers; its forecasts change slowly
RETRY = 15 * 60
WATCH = 3 * D          # how long a missing result is looked for
BLS_PER_DAY = 20       # its open interface allows 25 a day without a key
BY_HAND = {"jolts", "cpi", "jobs", "ppi"}
READ = {"fomc", "pce", "gdp", "retail", *BY_HAND}
NOT_READ = {"ism": "a private survey, no open source for the result", "claims": "result not read", "minutes": "a text, no figure"}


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
            "country": known.country if known else country, "title": known.title if known else title, "move": known.move if known else None,
            "quiet": g.quiet(group, moment) if known else None, "source": source, "note": None, "figures": {}}


def merge(official: dict[str, dict], week: dict | None, old: list[dict], now: float, week_read_at: str | None = None) -> tuple[list[dict], list[dict]]:
    """All events, and what changed since the last look. The weekly list knows the exact hour and a late change of date, so it wins in its week."""
    out: dict[str, dict] = {}
    for group, o in official.items():
        for day in o["days"]:
            e = event(group, g.at(group, day), o["source"])
            if now - KEEP <= ts(e["at"]) <= now + AHEAD:
                out[e["id"]] = e
    if week:
        first, last = week["first"], week["last"]
        seen = {(r["group"], g.day_of(r["group"], datetime.fromtimestamp(r["at"], timezone.utc))) for r in week["rows"] if r["group"]}
        for e in list(out.values()):
            known = g.GROUPS[e["group"]]
            if not (first <= e["day"] <= last) or (e["group"], e["day"]) in seen or not known.feed:
                continue
            elsewhere = [d for grp, d in seen if grp == e["group"] and f"{grp}:{d}" not in out]
            if elsewhere:
                out.pop(e["id"])
                m = event(e["group"], g.at(e["group"], elsewhere[0]), e["source"])
                m["note"] = f"moved: the official list says {e['day']}, this week's list {elsewhere[0]}"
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
                e["figures"][r["name"]] = {"forecast": r["forecast"], "previous": r["previous"], "forecast_read_at": week_read_at, "actual": None}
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


def due(e: dict, now: float) -> bool:
    """A result is looked for from one minute after the release: ten minutes apart for two hours, then every three hours, for three days.
    That stays inside a day's questions to BLS even when nothing comes, as in a shutdown."""
    known = g.GROUPS.get(e["group"])
    if not known or e["group"] not in READ or any(f.get("actual") for f in e["figures"].values()):
        return False
    age = now - ts(e["at"])
    return 60 <= age <= WATCH and now - e.get("tried_at", 0) >= (9 * 60 if age <= 2 * H else 3 * H - 60)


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
            else:
                got, url = s.retail(news(s.CENSUS), e["day"]), s.CENSUS
        except (OSError, ValueError, KeyError, TypeError) as exc:
            failed.append(f"{e['id']}: {type(exc).__name__}: {exc}")
            continue
        for name, value in got.items():
            f = e["figures"].setdefault(name, {"forecast": None, "previous": None})
            f.update(actual=value, read_at=iso(now), result_from=url)
            f["surprise"] = surprise(f)
        if got:
            new.append({"kind": "result", "id": e["id"], "title": e["title"], "at": e["at"], "figures": {n: e["figures"][n] for n in got}})
    return new, failed


def poll(path: Path = FILE, now: float | None = None, get=s.get, schedule: Path = s.SCHEDULE) -> dict:
    """One look: read what is old, put it together, fetch results that are out. Returns {"changes", "failed", "alive"};
    alive = at least one source of dates answers. The file is always written."""
    now = now or time.time()
    state, failed = load(path), []
    src = state["sources"]

    def read(name: str, url: str, parse) -> None:
        me = src.setdefault(name, {"url": url, "read_at": None, "tried_at": None, "error": None, "data": None})
        if me["read_at"] and now - ts(me["read_at"]) < EVERY[name] or me["tried_at"] and me["error"] and now - ts(me["tried_at"]) < RETRY:
            return
        me["tried_at"] = iso(now)
        try:
            me["data"], me["read_at"], me["error"] = parse(get(url)), iso(now), None
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
            me["error"] = f"{type(exc).__name__}: {exc}"[:200]
            failed.append(f"{name}: {me['error']}")
    read("fed", s.FED_DATES, lambda t: s.fed_dates(t, int(iso(now)[:4])))
    read("bea", s.BEA_DATES, s.bea_dates)
    read("week", s.WEEK, s.week)
    official = s.schedule(schedule)
    for name, title in (("fed", "Federal Reserve, meeting calendar"), ("bea", "Bureau of Economic Analysis, release dates")):
        for group, days in (src[name]["data"] or {}).items():
            official[group] = {"days": days, "source": title, "url": src[name]["url"]}
    events, changes = merge(official, src["week"]["data"], state["events"], now, src["week"]["read_at"])
    new, bad = results(events, state, now, get)
    state.update(as_of=iso(now), events=events, ends={k: max(o["days"]) for k, o in official.items() if o["days"]})
    save(state, path)
    if changes + new:
        with (path.parent / "log.jsonl").open("a", encoding="utf-8") as fh:
            fh.writelines(json.dumps({"logged_at": iso(now), **c}, ensure_ascii=False) + "\n" for c in changes + new)
    return {"changes": changes + new, "failed": failed + bad, "alive": any(src[k]["error"] is None for k in EVERY)}
