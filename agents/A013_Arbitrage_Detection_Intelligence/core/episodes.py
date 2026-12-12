"""One episode per gap. Decides when a route may open an episode and when its episode ends.

State that must survive a restart (open episodes, last close time) lives in the store; the tracker only
keeps what is cheap to lose: when a route was last seen and when its books were last checked.
"""
from __future__ import annotations

from agents.A013_Arbitrage_Detection_Intelligence.core.store import Store
from agents.A013_Arbitrage_Detection_Intelligence.core.types import Route


class EpisodeTracker:
    def __init__(self, store: Store, rearm_s: float, recheck_s: float, stale_s: float = 600.0) -> None:
        self._store = store
        self._rearm, self._recheck, self._stale = rearm_s, recheck_s, stale_s
        self._open: dict[Route, int] = {row.route: row.id for row in store.open_episodes()}
        self._seen: dict[Route, float] = {}
        self._checked: dict[Route, float] = {}

    def eligible(self, now: float, screen: dict[Route, float], min_net_pct: float) -> list[Route]:
        """Routes that may open an episode now: gap at or above the threshold, none open, past the re-arm
        cooldown, and their books not looked at (and rejected) within ``recheck_s``."""
        out = []
        for route, net in screen.items():
            if net < min_net_pct or route in self._open:
                continue
            last = self._store.last_closed_at(route)
            if last is not None and now - last < self._rearm:
                continue
            if now - self._checked.get(route, float("-inf")) < self._recheck:
                continue
            out.append(route)
        return out

    def mark_checked(self, route: Route, now: float) -> None:
        self._checked[route] = now

    def opened(self, route: Route, episode_id: int) -> None:
        self._open[route] = episode_id

    def sweep(self, now: float, screen: dict[Route, float]) -> list[int]:
        """Close episodes whose gap fell below the fees (screen < 0), or whose route has not been seen for
        ``stale_s``. A gap between 0 and the threshold keeps its episode open. Returns the closed ids."""
        closed = []
        for route, episode_id in list(self._open.items()):
            if route in screen:
                self._seen[route] = now
            else:
                self._seen.setdefault(route, now)
            net = screen.get(route)
            if (net is not None and net < 0) or now - self._seen[route] > self._stale:
                self._store.close_episode(episode_id, now)
                del self._open[route]
                self._seen.pop(route, None)
                closed.append(episode_id)
        return closed
