"""Events screen data, read-only: what the agents found in a time window, from each agent's own files.

Only a detector that is `validated` in its manifest (for that exchange) lands in `validated`; every other row is a record, not an alert.
Each source is read on its own: a missing or slow store becomes a `coverage` error for that source and the rest still answers.
Never counts or scans big tables: every query is a time-bounded read of the newest rows.
"""
from __future__ import annotations

import json
import os
import sqlite3
import statistics
import time
from datetime import datetime, timezone
from pathlib import Path

import yaml

H, D = 3600, 86400
CAP_KIND = 12  # newest rows shown per source and event type, so frequent noise (wallet switches) cannot crowd out rare events; the rest are counted in coverage[...]["hidden"]
A015 = "agents/A015_Exchange_Listing_Delisting_Intelligence"
A005 = "agents/A005_Market_Data_Intelligence"
DBS = {"A002": "agents/A002_News_Intelligence/data/processed/a002.db", "A003": "agents/A003_DeFi_Flow_Intelligence/memory/a003.db",
       "A001": "agents/A001_Blockchain_Intelligence/data/a001.db", "A013": "data/arb/arb.db", "A007": "data/processed/a007.db"}
NATIVE = {"ethereum": "ETH"}
MACRO, CONTEXT, WAKE = "data/macro/calendar.json", "data/macro/context.json", "data/macro/wake.json"  # A006


def iso(ts: float) -> str:
    return datetime.fromtimestamp(ts, timezone.utc).isoformat()


def parse(s) -> float | None:
    if isinstance(s, (int, float)):
        return float(s)
    try:
        d = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
        return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).timestamp()
    except ValueError:
        return None


def row(t, agent, kind, title, basis, source, validated=False):
    return {"t": iso(t), "agent": agent, "kind": kind, "title": " ".join(str(title).split()), "basis": basis, "validated": validated, "source": source}


def _ro(root: Path, rel: str) -> sqlite3.Connection:
    p = root / rel
    if not p.is_file():
        raise FileNotFoundError(f"{p.name} not found")
    con = sqlite3.connect(f"{p.resolve().as_uri()}?mode=ro", uri=True, timeout=2)
    deadline = time.time() + 5
    con.set_progress_handler(lambda: 1 if time.time() > deadline else 0, 1000)
    return con


def _read_log(folder: Path, since: float):
    """Event-log files are JSON arrays named <UTC time>-...json. Returns (events with their file, newest file time)."""
    if not folder.is_dir():
        raise FileNotFoundError(f"{folder.parent.name}/{folder.name} not found")
    out, newest = [], None
    for name in sorted(os.listdir(folder)):
        try:
            ts = datetime.strptime(name[:15], "%Y%m%dT%H%M%S").replace(tzinfo=timezone.utc).timestamp()
        except ValueError:
            continue
        newest = ts
        if ts < since:
            continue
        try:
            data = json.loads((folder / name).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        out += [(ts, name, e) for e in (data if isinstance(data, list) else [data]) if isinstance(e, dict)]
    return out, newest


def _validated_map(root: Path) -> dict[str, set[str]]:
    try:
        m = yaml.safe_load((root / A015 / "agent.yaml").read_text(encoding="utf-8")) or {}
        dets = (m.get("evidence") or {}).get("detectors") or []
    except (OSError, yaml.YAMLError):
        return {}
    return {d["id"]: set(d.get("validated_for") or []) for d in dets if isinstance(d, dict) and d.get("maturity") == "validated" and d.get("id")}


def _a015_title(e: dict) -> str:
    et, ex, sym = e.get("event_type", "?"), e.get("exchange", "?"), e.get("base") or str(e.get("symbol", "?"))
    if et == "DELISTING_ANNOUNCED":
        return e.get("title") or f"{ex} announced the delisting of {sym}"
    if et == "WALLET_STATUS_CHANGED":
        return f"{ex}: {sym} deposits {'on' if e.get('deposit_enabled') else 'off'}, withdrawals {'on' if e.get('withdraw_enabled') else 'off'}"
    return f"{et.replace('_', ' ').lower()}: {sym} on {ex}"


def _a015(root, now, since, vmap):
    items, newest = _read_log(root / A015 / "memory" / "event_log", now - 30 * D)
    rows, upcoming, seen = [], [], set()
    for ts, name, e in items:
        t = parse(e.get("detected_at") or e.get("observed_at")) or ts
        src = f"{A015}/memory/event_log/{name}"
        et, ex = e.get("event_type", "?"), e.get("exchange", "?")
        eff = parse(e.get("effective_at"))
        if t >= since:
            basis = " · ".join(x for x in (e.get("detected_via"), f"effective {iso(eff)[:16].replace('T', ' ')} UTC" if eff else "") if x)
            r = row(t, "A015", et, _a015_title(e), basis, src, validated=ex in vmap.get(et, ()))
            r["effectiveAt"] = iso(eff) if eff else None  # the time the exchange says it takes effect
            r["exchange"] = ex
            r["base"] = e.get("base") or str(e.get("symbol", "?")).split("/")[0]
            rows.append(r)
        if eff and eff > now and et in ("DELISTING_ANNOUNCED", "DELISTING_SCHEDULED"):
            base = e.get("base") or str(e.get("symbol", "?")).split("/")[0]
            if (ex, base, eff) not in seen:
                seen.add((ex, base, eff))
                u = row(eff, "A015", et, f"{ex}: {base} delisting takes effect", f"announced via {e.get('detected_via', 'its market record')}", src, validated=ex in vmap.get(et, ()))
                u["exchange"], u["base"] = ex, base
                upcoming.append(u)
    return rows, newest, sorted(upcoming, key=lambda r: r["t"])


def _aftermath(root: Path, vmap) -> dict | None:
    try:
        out = json.loads((root / A015 / "memory" / "outcomes.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    pairs = {(t, x) for t, xs in vmap.items() for x in xs}
    num = lambda v, k: isinstance(v.get("returns", {}).get(k), (int, float))  # noqa: E731 - a horizon without a price is None
    mine = [v for v in out.values() if isinstance(v, dict) and (v.get("event_type"), v.get("exchange")) in pairs and isinstance(v.get("returns"), dict) and num(v, "24h")]
    if not mine:
        return None
    med = lambda k: statistics.median(v["returns"][k] for v in mine if num(v, k)) if any(num(v, k) for v in mine) else None  # noqa: E731
    return {"n": len(mine), "median24h": med("24h"), "median7d": med("7d"), "tooFew": len(mine) < 30,
            "basis": "price change after the announcement, from A015 outcomes.json (coins with a measured price)"}


def _a005(root, now, since):
    items, newest = _read_log(root / A005 / "memory" / "event_log", since)
    rows, seen = [], set()
    for ts, name, e in items:
        if e.get("event_id") in seen:  # a restarted A005 may write the same jump again
            continue
        if e.get("event_id"):
            seen.add(e["event_id"])
        m = e.get("measured") if isinstance(e.get("measured"), dict) else {}
        if e.get("event_type") == "OPEN_INTEREST_JUMP" and isinstance(m.get("oi_change_24h_pct"), (int, float)):
            rows.append(row(parse(e.get("observed_at")) or ts, "A005", "OPEN_INTEREST_JUMP", f"{e.get('symbol', '?')}: open interest {m['oi_change_24h_pct']:+.1f}% in 24 h, unusual for this coin",
                            "a bigger day than usual followed in 47 of 100 such cases, against 38 after any hour; no direction", f"{A005}/memory/event_log/{name}"))
            continue
        first = next(iter(m.items()), None)
        basis = (f"{first[0]} = {first[1]:.1f}" if first and isinstance(first[1], (int, float)) else "no measurement recorded") + (f", window {e['observed_window_s']} s" if e.get("observed_window_s") else "")
        rows.append(row(parse(e.get("observed_at")) or ts, "A005", e.get("event_type", "?"), f"{str(e.get('symbol', '?'))}: {str(e.get('event_type', '?')).replace('_', ' ').lower()}", basis, f"{A005}/memory/event_log/{name}"))
    return rows, newest


def _a013(root, now, since):
    con = _ro(root, DBS["A013"])
    qs = con.execute("SELECT coin, buy, sell, opened_at, signal_pnl_usdt, confirm_pnl_usdt FROM episodes WHERE opened_at >= ? ORDER BY opened_at DESC", (since,)).fetchall()
    newest = con.execute("SELECT MAX(opened_at) FROM episodes").fetchone()[0]
    con.close()
    return [row(t, "A013", "ARBITRAGE_GAP", f"{c}: buy on {b}, sell on {s}",
                f"gap worth {sp:.2f} USDT at the signal; " + (f"{cp:.2f} USDT on the confirm order books" if cp is not None else "not confirmed"), DBS["A013"])
            for c, b, s, t, sp, cp in qs], newest


def _a002(root, now, since):
    con = _ro(root, DBS["A002"])
    qs = con.execute("SELECT id, claim_text, status, first_seen, source_count, mention_count FROM narratives WHERE first_seen >= ? ORDER BY first_seen DESC", (iso(since),)).fetchall()
    newest = parse(con.execute("SELECT MAX(first_seen) FROM narratives").fetchone()[0])
    rows = []
    for nid, claim, status, first, sources, mentions in qs:
        try:
            v = con.execute("SELECT epistemic_status FROM impact_events WHERE narrative_id = ? ORDER BY id DESC LIMIT 1", (nid,)).fetchone()
        except sqlite3.Error:
            v = None
        rows.append(row(parse(first) or since, "A002", "CLAIM", claim, f"{mentions} mentions from {sources} source(s), {status}; verdict: {v[0] if v else 'not assessed'}", DBS["A002"]))
    con.close()
    return rows, newest


def _a003(root, now, since):
    con = _ro(root, DBS["A003"])
    qs = con.execute("SELECT detector, subject, first_seen, text FROM shadow WHERE first_seen >= ? ORDER BY first_seen DESC", (since,)).fetchall()
    newest = con.execute("SELECT MAX(first_seen) FROM shadow").fetchone()[0]
    try:
        hacks = con.execute("SELECT key, name, day, usd, method, coin, first_seen, source, alert_ms FROM incident WHERE news = 1 AND first_seen >= ? "
                            "ORDER BY source DESC, first_seen", (since,)).fetchall()
    except sqlite3.OperationalError:  # a store from before the hack lists (2026-12-25)
        hacks = []
    con.close()
    reports, told = [], set()
    for k, name, day, usd, method, coin, t, source, alert in hacks:
        if k in told:  # both lists have it; SlowMist, read first, carries the text and the time
            continue
        told.add(k)
        late = f", {(t - alert / 1000) / 3600:.0f} h after the alert" if alert and t >= alert / 1000 else ""
        r = row(t, "A003", "HACK_REPORTED", f"{name} hacked: {f'${usd / 1e6:.1f}M' if usd and usd >= 1e6 else f'${usd / 1e3:.0f}k' if usd else 'loss not stated'}" + (f" (coin {coin})" if coin else ""),
                f"reported by {'SlowMist' if source == 'slowmist' else 'DefiLlama'} for {day}{late}{', ' + method if method else ''}; not checked on chain", DBS["A003"])
        r["base"] = coin
        reports.append(r)
    newest = max((x for x in (newest, *(h[6] for h in hacks)) if x), default=None)
    return reports + [row(t, "A003", d, f"{d}: {str(text).split('. ')[0][:160]}", f"shadow ledger, the detector is not validated; subject {s}", DBS["A003"]) for d, s, t, text in qs], newest


def _a001(root, now, since):
    con = _ro(root, DBS["A001"])
    qs = con.execute("SELECT chain, hour_start, entity, inflow_value, outflow_value FROM exchange_flow_hourly ORDER BY rowid DESC LIMIT 400").fetchall()
    con.close()
    newest = max((parse(h) for _, h, *_ in qs if parse(h)), default=None)
    rows = []
    for chain, hour, entity, inflow, outflow in qs:
        t = parse(hour)
        if t is None or t < since:
            continue
        i, o, unit = int(inflow or 0) / 1e18, int(outflow or 0) / 1e18, NATIVE.get(chain, "native coin")
        rows.append(row(t, "A001", "EXCHANGE_FLOW", f"{entity} on {chain}: {i:,.1f} {unit} in, {o:,.1f} {unit} out in one hour", "only captured blocks, so totals are floors; not validated", DBS["A001"]))
    return rows, newest


def _a007(root, now, since):
    con = _ro(root, DBS["A007"])
    day = iso(since)[:10]
    rows, newest, failed = [], None, []
    for table, who, cols in (("congress_trades", "politician", "politician, party, ticker, side, transaction_date, filing_date"),
                             ("insider_trades", "insider_name", "insider_name, issuer_name, ticker, side, transaction_date, filing_date")):
        try:
            qs = con.execute(f"SELECT {cols} FROM {table} ORDER BY rowid DESC LIMIT 300").fetchall()
        except sqlite3.Error as exc:  # one dataset missing must not hide the other; all missing is an error
            failed.append(exc)
            continue
        for a, b, ticker, side, traded, filed in qs:
            t = parse(filed)
            newest = max(newest or 0, t or 0) or None
            if t is not None and str(filed)[:10] >= day:
                rows.append(row(t, "A007", table.upper(), f"{a} ({b}): {side or 'side unknown'} {ticker or 'no ticker'}", f"traded {traded}, filed {filed}; public record, not validated", DBS["A007"]))
    con.close()
    if len(failed) == 2:
        raise failed[-1]
    return rows, newest


def _context(root: Path) -> dict | None:
    """Rates, yields, currencies and India's newest figures, each part with the hour it was read; None before the first run."""
    try:
        parts = json.loads((root / CONTEXT).read_text(encoding="utf-8"))["parts"]
        return {k: {"data": v["data"], "readAt": v["read_at"], "error": v["error"]} for k, v in parts.items()}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def _wake(root: Path, now: float) -> dict | None:
    """When Windows wakes the laptop for a release (bootstrap/wake.py); None: that task was never made, or was removed."""
    p = root / WAKE
    if not p.exists():
        return None
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
        return {"renewedAt": d["renewed_at"], "error": d["error"], "times": [t for t in d["times"] if parse(t["start"]) > now - H]}
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return {"renewedAt": None, "error": f"{type(exc).__name__}: {exc}", "times": []}


def _macro(root: Path, now: float, since: float) -> dict:
    """A006's calendar: releases of the window with their results, and the next 30 days. Official dates and figures, not detections."""
    try:
        d = json.loads((root / MACRO).read_text(encoding="utf-8"))
        rows = []
        for e in d["events"]:
            t = parse(e["at"])
            if t is not None and since <= t <= now + 30 * D:
                rows.append({**{k: e.get(k) for k in ("id", "group", "country", "title", "at", "timed", "quiet", "moves", "note", "source")},
                             "figures": [{"name": n, **{k: f.get(k) for k in ("forecast", "forecast_from", "expected", "previous", "actual", "surprise")}} for n, f in e["figures"].items()]})
        as_of = parse(d["as_of"])
        return {"ok": True, "error": None, "asOf": d["as_of"], "stale": as_of is None or now - as_of > D, "failed": sorted(k for k, v in d["sources"].items() if v.get("error")),
                "context": _context(root), "wake": _wake(root, now), "next": [r for r in rows if parse(r["at"]) > now], "past": [r for r in rows if parse(r["at"]) <= now][::-1]}
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        why = "calendar.json not found: A006 has not run yet" if isinstance(exc, FileNotFoundError) else f"{type(exc).__name__}: {exc}"
        return {"ok": False, "error": why, "asOf": None, "stale": True, "failed": [], "context": None, "wake": _wake(root, now), "next": [], "past": []}


def snapshot(root: Path, now: float, window_h: int = 24, include_us: bool = False) -> dict:
    since = now - window_h * H
    vmap = _validated_map(root)
    coverage, validated, unvalidated, upcoming = {}, [], [], []
    sources = {"A015": lambda: _a015(root, now, since, vmap), "A005": lambda: _a005(root, now, since), "A013": lambda: _a013(root, now, since),
               "A002": lambda: _a002(root, now, since), "A003": lambda: _a003(root, now, since), "A001": lambda: _a001(root, now, since)}
    if include_us:
        sources["A007"] = lambda: _a007(root, now, since)
    for agent, read in sources.items():
        try:
            res = read()
            rows, newest = res[0], res[1]
            if agent == "A015":
                upcoming = res[2][:30]
                validated = sorted((r for r in rows if r["validated"]), key=lambda r: r["t"], reverse=True)[:10]
                rows = [r for r in rows if not r["validated"]]
            rows.sort(key=lambda r: r["t"], reverse=True)
            per_kind, kept = {}, []
            for r in rows:
                per_kind[r["kind"]] = per_kind.get(r["kind"], 0) + 1
                if per_kind[r["kind"]] <= CAP_KIND:
                    kept.append(r)
            unvalidated += kept
            coverage[agent] = {"ok": True, "newest": iso(newest) if newest else None, "shown": len(kept), "hidden": len(rows) - len(kept), "error": None}
        except (OSError, ValueError, sqlite3.Error, TypeError) as exc:
            coverage[agent] = {"ok": False, "newest": None, "shown": 0, "hidden": 0, "error": f"{type(exc).__name__}: {exc}"}
    macro = _macro(root, now, since)
    coverage["A006"] = {"ok": macro["ok"], "newest": macro["asOf"], "shown": len(macro["past"]), "hidden": 0, "error": macro["error"]}
    unvalidated.sort(key=lambda r: r["t"], reverse=True)
    return {"asOf": iso(now), "windowH": window_h, "validated": validated, "unvalidated": unvalidated, "upcoming": upcoming,
            "aftermath": _aftermath(root, vmap), "macro": macro, "coverage": coverage}
