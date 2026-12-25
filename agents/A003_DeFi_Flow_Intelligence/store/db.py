"""SQLite aggregate store (layer: store). Aggregates + provenance; raw bodies live in ingestion.raw."""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from agents.A003_DeFi_Flow_Intelligence.core.models import (
    PegObservation, PoolSnapshot, ProtocolSnapshot, Provenance)
from agents.A003_DeFi_Flow_Intelligence.normalization.incidents import key

SAME_DAYS = 5     # the lists date the same hack by the day it happened, was noticed, or was reported
DEFAULT_DB = Path(__file__).resolve().parents[1] / "memory" / "a003.db"
_SCHEMA = """
CREATE TABLE IF NOT EXISTS proto(protocol TEXT, ts INT, tokens TEXT, source_id TEXT, fetched_at TEXT, hash TEXT, flags TEXT DEFAULT '', PRIMARY KEY(protocol, ts));
CREATE TABLE IF NOT EXISTS pool(pool_id TEXT, ts INT, liquidity REAL, source_id TEXT, fetched_at TEXT, hash TEXT, PRIMARY KEY(pool_id, ts));
CREATE TABLE IF NOT EXISTS peg(asset TEXT, ts INT, venue TEXT, price REAL, source_id TEXT, fetched_at TEXT, hash TEXT, PRIMARY KEY(asset, ts, venue));
CREATE TABLE IF NOT EXISTS observed(source TEXT, subject TEXT, ts INT, PRIMARY KEY(source, subject));
CREATE TABLE IF NOT EXISTS incident(source TEXT, key TEXT, day TEXT, name TEXT, usd REAL, method TEXT, text TEXT, url TEXT, alert_ms INT, bridge INT, coin TEXT, first_seen INT, news INT, fetched_at TEXT, hash TEXT, PRIMARY KEY(source, key, day));
CREATE TABLE IF NOT EXISTS shadow(detector TEXT, subject TEXT, day TEXT, first_seen INT, text TEXT, outcome TEXT, note TEXT, labelled_at INT, PRIMARY KEY(detector, subject, day));
"""


def _prov(sid, fat, h):
    return Provenance(sid, "", fat, h) if sid else None


class Store:
    def __init__(self, path: Path | str = DEFAULT_DB):
        if str(path) != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(str(path), timeout=30)       # a poll and `cli shadow --label` may overlap: wait, don't fail
        if str(path) != ":memory:":
            self.db.execute("PRAGMA journal_mode=WAL")          # readers never block the poller's writes
        self.db.executescript(_SCHEMA)
        try:
            self.db.execute("ALTER TABLE proto ADD COLUMN flags TEXT DEFAULT ''")   # migrate older DBs
        except sqlite3.OperationalError:
            pass

    def _supersede(self, table: str, key: str, rows) -> None:
        """A batch is the source's history from its first ts on: drop older partial-day rows an earlier poll left there."""
        first: dict[str, int] = {}
        for k, ts in rows:
            first[k] = min(ts, first.get(k, ts))
        self.db.executemany(f"DELETE FROM {table} WHERE {key}=? AND ts>=?", list(first.items()))

    def add_snapshots(self, snaps: list[ProtocolSnapshot]) -> None:
        self._supersede("proto", "protocol", [(s.protocol, s.ts) for s in snaps])
        for s in snaps:
            p = s.prov
            self.db.execute("INSERT OR REPLACE INTO proto VALUES(?,?,?,?,?,?,?)",
                            (s.protocol, s.ts, json.dumps(s.tokens), p and p.source_id, p and p.fetched_at,
                             p and p.response_hash, ",".join(sorted(s.flags))))
        self.db.commit()

    def snapshots(self, protocol: str) -> list[ProtocolSnapshot]:
        q = self.db.execute("SELECT ts,tokens,source_id,fetched_at,hash,flags FROM proto WHERE protocol=? ORDER BY ts",
                            (protocol,))
        return [ProtocolSnapshot(protocol, ts, {k: tuple(v) for k, v in json.loads(t).items()}, _prov(a, b, c),
                                 frozenset(f.split(",")) - {""} if (f := fl) else frozenset())
                for ts, t, a, b, c, fl in q]

    def protocols(self) -> list[str]:
        return [r[0] for r in self.db.execute("SELECT DISTINCT protocol FROM proto")]

    def add_pools(self, pools: list[PoolSnapshot]) -> None:
        self._supersede("pool", "pool_id", [(s.pool_id, s.ts) for s in pools])
        for s in pools:
            p = s.prov
            self.db.execute("INSERT OR REPLACE INTO pool VALUES(?,?,?,?,?,?)",
                            (s.pool_id, s.ts, s.liquidity_usd, p and p.source_id, p and p.fetched_at,
                             p and p.response_hash))
        self.db.commit()

    def pools(self, pool_id: str) -> list[PoolSnapshot]:
        q = self.db.execute("SELECT ts,liquidity,source_id,fetched_at,hash FROM pool WHERE pool_id=? ORDER BY ts",
                            (pool_id,))
        return [PoolSnapshot(pool_id, ts, liq, _prov(a, b, c)) for ts, liq, a, b, c in q]

    def pool_ids(self) -> list[str]:
        return [r[0] for r in self.db.execute("SELECT DISTINCT pool_id FROM pool")]

    def add_pegs(self, pegs: list[PegObservation]) -> None:
        for s in pegs:
            p = s.prov
            self.db.execute("INSERT OR REPLACE INTO peg VALUES(?,?,?,?,?,?,?)",
                            (s.asset, s.ts, s.venue, s.price, p and p.source_id, p and p.fetched_at,
                             p and p.response_hash))
        self.db.commit()

    def pegs(self, asset: str) -> list[PegObservation]:
        q = self.db.execute("SELECT ts,venue,price,source_id,fetched_at,hash FROM peg WHERE asset=? ORDER BY ts",
                            (asset,))
        return [PegObservation(asset, ts, v, pr, _prov(a, b, c)) for ts, v, pr, a, b, c in q]

    def peg_assets(self) -> list[str]:
        return [r[0] for r in self.db.execute("SELECT DISTINCT asset FROM peg")]

    def record_shadow(self, findings, now: int) -> int:
        """Shadow ledger: every `deviation` is kept (once per detector/subject/UTC day) with outcome NULL until a human labels it.
        This is the only route to measured precision, hence to `validated` (AGENTS.md section 10). Returns rows added."""
        day, n = datetime.fromtimestamp(now, timezone.utc).date().isoformat(), 0
        for f in findings:
            if f.status == "deviation":
                n += self.db.execute("INSERT OR IGNORE INTO shadow(detector, subject, day, first_seen, text) VALUES(?,?,?,?,?)",
                                     (f.detector, f.subject, day, now, f.text)).rowcount
        self.db.commit()
        return n

    def add_incidents(self, source: str, rows: list[dict], now: int, prov: Provenance, coins: dict[str, str]) -> int:
        """Rows of one hack list (normalization.incidents), `coins` = {key: ticker}. Returns how many are news: not seen before,
        and not from the first look at that list. A later poll may correct loss, method and coin, never the first sighting."""
        first_look = not self.db.execute("SELECT 1 FROM incident WHERE source=? LIMIT 1", (source,)).fetchone()
        n = 0
        for r in rows:
            k = key(r["name"]) or r["name"].lower()
            n += self.db.execute(
                "INSERT OR IGNORE INTO incident VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (source, k, r["day"], r["name"], r["usd"], r["method"], r["text"], r["url"], r["alert_ms"], int(r["bridge"]),
                 coins.get(k), now, int(not first_look), prov.fetched_at, prov.response_hash)).rowcount and not first_look
            self.db.execute("UPDATE incident SET usd=COALESCE(?, usd), method=COALESCE(?, method), coin=COALESCE(?, coin) "
                            "WHERE source=? AND key=? AND day=?", (r["usd"], r["method"], coins.get(k), source, k, r["day"]))
        self.db.commit()
        return n

    def incidents(self, since: int) -> list[dict]:
        """Incidents dated `since` or later, newest first. The same target within SAME_DAYS days in both lists is one incident:
        the earliest sighting counts, and each list keeps its own number."""
        day = datetime.fromtimestamp(since, timezone.utc).date().isoformat()
        cur = self.db.execute("SELECT source, key, day, name, usd, method, text, url, alert_ms, bridge, coin, first_seen, news, fetched_at, hash "
                              "FROM incident WHERE day>=? ORDER BY first_seen, source DESC", (day,))
        out: list[dict] = []
        for source, k, d, name, usd, method, text, url, alert, bridge, coin, seen, news, at, h in cur.fetchall():
            same = next((i for i in out if i["key"] == k and source not in i["sources"]
                         and abs((datetime.fromisoformat(i["day"]) - datetime.fromisoformat(d)).days) <= SAME_DAYS), None)
            if same is None:
                same = {"key": k, "day": d, "name": name, "method": method, "text": text, "url": url, "alert_ms": alert, "bridge": bool(bridge),
                        "coin": coin, "first_seen": seen, "news": True, "sources": [], "usd_by_source": {}, "prov": []}
                out.append(same)
            same["sources"].append(source)
            same["news"] = same["news"] and bool(news)      # known to one list from the start = history
            same["bridge"] = same["bridge"] or bool(bridge)
            for field, value in (("method", method), ("text", text), ("url", url), ("alert_ms", alert), ("coin", coin)):
                same[field] = same[field] or value
            if usd is not None:
                same["usd_by_source"][source] = usd
            same["prov"].append((source, at, h))
        return sorted(out, key=lambda i: (i["day"], i["first_seen"]), reverse=True)

    def label_shadow(self, detector: str, subject: str, day: str, outcome: str, note: str, now: int) -> bool:
        if outcome not in ("confirmed", "false_alarm", "unclear"):
            raise ValueError("outcome must be confirmed | false_alarm | unclear")
        c = self.db.execute("UPDATE shadow SET outcome=?, note=?, labelled_at=? WHERE detector=? AND subject=? AND day=?",
                            (outcome, note, now, detector, subject, day))
        self.db.commit()
        return c.rowcount == 1

    def shadow(self) -> list[dict]:
        cur = self.db.execute("SELECT detector, subject, day, text, outcome, note FROM shadow ORDER BY day, detector, subject")
        return [dict(zip(("detector", "subject", "day", "text", "outcome", "note"), r)) for r in cur]

    def mark_observed(self, source: str, subject: str, ts: int) -> None:
        self.db.execute("INSERT OR REPLACE INTO observed VALUES(?,?,?)", (source, subject, ts))
        self.db.commit()

    def tracked_pools(self, min_liquidity: float = 0.0, cap: int = 120) -> list[str]:
        """Yield-pool ids ever polled (stored as 'yl:<id>'). Aged out: pools whose latest stored liquidity is below
        `min_liquidity` (the detector ignores them anyway), then the set is capped to the `cap` largest."""
        rows = self.db.execute(
            "SELECT o.subject, COALESCE((SELECT liquidity FROM pool p WHERE p.pool_id=o.subject ORDER BY ts DESC LIMIT 1), 0) "
            "FROM observed o WHERE o.source='D002' AND o.subject LIKE 'yl:%'").fetchall()
        keep = sorted((r for r in rows if r[1] >= min_liquidity), key=lambda r: -r[1])[:cap]
        return [r[0][3:] for r in keep]

    def last_observed(self, source: str, subject: str) -> int | None:
        r = self.db.execute("SELECT ts FROM observed WHERE source=? AND subject=?", (source, subject)).fetchone()
        return r[0] if r else None
