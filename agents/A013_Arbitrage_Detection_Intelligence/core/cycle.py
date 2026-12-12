"""One recorder cycle: prices in, episodes / rejections / coverage / live.json out.

The order inside ``run_cycle`` is part of the contract (see the plan, Task 7): wallets, prices, confirms,
screen, sweep, verify, signal books, lanes, then write. ``market`` is anything with the ``Market``
interface, so the whole cycle runs against a fake in tests.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Any, NamedTuple

from agents.A013_Arbitrage_Detection_Intelligence.core import books as bk
from agents.A013_Arbitrage_Detection_Intelligence.core import config
from agents.A013_Arbitrage_Detection_Intelligence.core.episodes import EpisodeTracker
from agents.A013_Arbitrage_Detection_Intelligence.core.live import write_live
from agents.A013_Arbitrage_Detection_Intelligence.core.store import Store
from agents.A013_Arbitrage_Detection_Intelligence.core.types import Lane, Route
from agents.A013_Arbitrage_Detection_Intelligence.core.verify import verify_route

_NEVER = float("-inf")


class CycleStats(NamedTuple):
    candidates: int
    opened: int
    confirmed: int
    closed: int
    skipped: int
    failed: list[str]


@dataclass
class Engine:
    market: Any
    store: Store
    tracker: EpisodeTracker
    cfg: dict
    wallets: dict = field(default_factory=dict)          # exchange -> normalised wallet data
    wallets_at: dict = field(default_factory=dict)       # exchange -> when that data was fetched
    wallets_tried_at: float = _NEVER                     # last refresh attempt, successful or not
    lane_books: dict = field(default_factory=dict)       # (coin, a, b) -> {"books": {...}, "fetched": t}
    fees: dict = field(default_factory=dict)             # (exchange, symbol) -> taker fee
    rejected_seen: dict = field(default_factory=dict)    # Route -> reason already counted for this gap
    n: int = 0


def make_engine(market: Any, store: Store, cfg: dict) -> Engine:
    return Engine(market, store, EpisodeTracker(store, cfg["rearm_cooldown_s"], cfg["recheck_s"]), cfg)


def _symbol(coin: str) -> str:
    return f"{coin}/USDT"


def _fee(e: Engine, exchange: str, symbol: str) -> float:
    if (exchange, symbol) not in e.fees:
        e.fees[(exchange, symbol)] = e.market.taker(exchange, symbol)
    return e.fees[(exchange, symbol)]


def _books_for(market: Any, routes: list[Route]) -> dict[Route, dict | None]:
    """Both order books of every route, fetched concurrently; None for a route whose fetch failed."""
    if not routes:
        return {}
    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = {r: (pool.submit(market.book, r.buy, _symbol(r.coin)), pool.submit(market.book, r.sell, _symbol(r.coin)))
                   for r in routes}
    out: dict[Route, dict | None] = {}
    for route, (buy, sell) in futures.items():
        try:
            out[route] = {route.buy: buy.result(), route.sell: sell.result()}
        except Exception:
            out[route] = None
    return out


def _walk(e: Engine, route: Route, books: dict) -> tuple[float | None, float | None]:
    """(pnl in USDT, net in percent) of the probe-size round trip on these books."""
    sym = _symbol(route.coin)
    args = (books[route.buy]["asks"], books[route.sell]["bids"], e.cfg["probe_size_usdt"],
            _fee(e, route.buy, sym), _fee(e, route.sell, sym))
    return bk.pnl_usdt(*args), bk.net_pct(*args)


def _refresh_wallets(e: Engine, now: float) -> None:
    if now - e.wallets_tried_at >= e.cfg["wallet_refresh_min"] * 60:
        e.wallets_tried_at = now
        for name, data in e.market.wallets().items():
            e.wallets[name], e.wallets_at[name] = data, now
    for name in list(e.wallets):                          # a failed refresh keeps old data, but not forever
        if now - e.wallets_at[name] > e.cfg["wallet_max_age_s"]:
            del e.wallets[name], e.wallets_at[name]


def _confirm(e: Engine, now: float) -> int:
    rows = e.store.unconfirmed(now, e.cfg["confirm_delay_s"])
    fresh = [r for r in rows if now - r.opened_at <= e.cfg["confirm_max_age_s"]]
    fetched = _books_for(e.market, [r.route for r in fresh])
    for row in rows:
        books = fetched.get(row.route) if row in fresh else None
        pnl = _walk(e, row.route, books)[0] if books else None
        e.store.set_confirm(row.id, now, books, pnl)
    return len(rows)


def _screen(e: Engine, quotes: dict) -> tuple[dict[Route, float], set[str]]:
    """Top-of-book net gap for every ordered exchange pair that both quote a coin, and the coins at or
    above the episode threshold."""
    by_symbol: dict[str, dict] = defaultdict(dict)
    for exchange, per_symbol in quotes.items():
        for symbol, quote in per_symbol.items():
            by_symbol[symbol][exchange] = quote
    screen: dict[Route, float] = {}
    hits: set[str] = set()
    for symbol, per_exchange in by_symbol.items():
        if len(per_exchange) < 2:
            continue
        coin = symbol[: -len("/USDT")]
        for buy_ex, buy_q in per_exchange.items():
            for sell_ex, sell_q in per_exchange.items():
                if buy_ex == sell_ex:
                    continue
                net = bk.screen_net_pct(buy_q.ask, sell_q.bid, _fee(e, buy_ex, symbol), _fee(e, sell_ex, symbol))
                screen[Route(coin, buy_ex, sell_ex)] = net
                if net >= e.cfg["min_net_pct"]:
                    hits.add(coin)
    return screen, hits


def _refresh_lane_books(e: Engine, tracked: list[Lane], now: float) -> None:
    keys = {(lane.coin, lane.a, lane.b) for lane in tracked}
    e.lane_books = {k: v for k, v in e.lane_books.items() if k in keys}
    fetched_at = lambda lane: e.lane_books.get((lane.coin, lane.a, lane.b), {}).get("fetched", _NEVER)
    due = sorted((lane for lane in tracked if now - fetched_at(lane) >= e.cfg["lane_book_refresh_s"]), key=fetched_at)
    due = due[: e.cfg["max_lane_books_per_cycle"]]
    fetched = _books_for(e.market, [Route(lane.coin, lane.a, lane.b) for lane in due])
    for lane in due:
        books = fetched[Route(lane.coin, lane.a, lane.b)]
        if books:
            e.lane_books[(lane.coin, lane.a, lane.b)] = {"books": books, "fetched": now}


def _live_doc(e: Engine, tracked: list[Lane], quotes: dict, now: float) -> dict:
    names = list(e.cfg["exchanges"]) + list(e.cfg.get("watch_only") or [])
    lanes = []
    for lane in tracked:
        entry = e.lane_books.get((lane.coin, lane.a, lane.b))
        symbol = _symbol(lane.coin)
        lanes.append({
            "coin": lane.coin, "a": lane.a, "b": lane.b, "episodes": lane.episodes, "pnl_usdt": lane.pnl_usdt,
            "books": entry["books"] if entry else None,
            "books_at": min(b["at"] for b in entry["books"].values()) if entry else None,
            "quotes": {ex: [q.bid, q.ask] for ex in (lane.a, lane.b) if (q := quotes.get(ex, {}).get(symbol))},
            "wallets": {ex: e.wallets.get(ex, {}).get(lane.coin) for ex in (lane.a, lane.b)},
        })
    return {"as_of": now, "cycle": e.n, "exchanges": {name: {"ok": name in quotes} for name in names}, "lanes": lanes}


def run_cycle(e: Engine, now: float) -> CycleStats:
    cfg, store = e.cfg, e.store
    e.n += 1
    counts: Counter = Counter()

    _refresh_wallets(e, now)
    quotes, failed = e.market.prices()
    confirmed = _confirm(e, now)
    screen, hits = _screen(e, quotes)
    if hits:
        store.bump_coin_hits(hits, now)
    closed = e.tracker.sweep(now, screen)

    # a rejection is counted once per gap and reason, not once per cycle
    e.rejected_seen = {r: why for r, why in e.rejected_seen.items() if screen.get(r, _NEVER) >= cfg["min_net_pct"]}

    def reject(route: Route, reason: str) -> None:
        if e.rejected_seen.get(route) != reason:
            counts[reason] += 1
        e.rejected_seen[route] = reason

    candidates = e.tracker.eligible(now, screen, cfg["min_net_pct"])
    verified: list[Route] = []
    for route in candidates:
        if route.buy not in cfg["exchanges"] or route.sell not in cfg["exchanges"]:
            reject(route, "unverified")
            continue
        verdict = verify_route(route.coin, e.wallets.get(route.buy, {}).get(route.coin),
                               e.wallets.get(route.sell, {}).get(route.coin), cfg.get("network_aliases") or {})
        if verdict.ok:
            verified.append(route)
        else:
            reject(route, verdict.reason)

    tracked_keys = {(lane.coin, lane.a, lane.b)
                    for lane in store.tracked_lanes(now, cfg["lane_track_days"], cfg["lane_track_cap"])}
    verified.sort(key=lambda r: (r.lane not in tracked_keys, -screen[r]))
    batch, skipped = verified[: cfg["max_books_per_cycle"]], max(0, len(verified) - cfg["max_books_per_cycle"])

    opened = 0
    for route, books in _books_for(e.market, batch).items():
        pnl, net = _walk(e, route, books) if books else (None, None)
        if net is not None and net >= cfg["min_net_pct"]:
            e.tracker.opened(route, store.open_episode(route, now, books, pnl))
            e.rejected_seen.pop(route, None)
            opened += 1
        else:
            e.tracker.mark_checked(route, now)
            reject(route, "book_below_threshold" if books else "book_error")

    store.touch_lanes(store.top_lanes(now, cfg["lane_window_h"], cfg["lane_min_episodes"], cfg["lane_top_n"]), now)
    tracked = store.tracked_lanes(now, cfg["lane_track_days"], cfg["lane_track_cap"])
    _refresh_lane_books(e, tracked, now)

    store.add_rejections(now, dict(counts))
    store.add_coverage(now, list(quotes), failed, skipped)
    write_live(config.LIVE_PATH, _live_doc(e, tracked, quotes, now))
    return CycleStats(len(candidates), opened, confirmed, len(closed), skipped, failed)
