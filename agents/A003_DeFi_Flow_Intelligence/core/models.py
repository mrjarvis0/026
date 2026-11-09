"""A003 data models (layer: core). Plain dataclasses; no I/O."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Provenance:
    source_id: str          # A003-local D### id
    endpoint: str
    fetched_at: str         # UTC ISO-8601
    response_hash: str      # sha256 of the raw body
    family: str = ""        # source family (all DeFiLlama endpoints = one family)


@dataclass(frozen=True)
class ProtocolSnapshot:
    protocol: str
    ts: int                              # unix seconds of the observation
    tokens: dict[str, tuple[float, float]]   # symbol -> (quantity, usd_value)
    prov: Provenance | None = None
    flags: frozenset = frozenset()       # data-quality flags, e.g. negative_balance

    @property
    def tvl_usd(self) -> float:
        return sum(usd for _, usd in self.tokens.values())


@dataclass(frozen=True)
class PoolSnapshot:
    pool_id: str
    ts: int
    liquidity_usd: float
    prov: Provenance | None = None


@dataclass(frozen=True)
class PegObservation:
    asset: str
    ts: int
    venue: str
    price: float                         # USD price of a 1.00 pegged asset
    prov: Provenance | None = None


@dataclass
class Finding:
    detector: str
    subject: str
    status: str                          # "deviation" | "none_observed" | "cannot_be_determined"
    text: str
    metrics: dict = field(default_factory=dict)
    coverage: dict = field(default_factory=dict)
    alternatives: list[str] = field(default_factory=list)
    provenance: list[Provenance] = field(default_factory=list)
    maturity: str = "implemented"
    confidence: str = "withheld"         # until a labelled backtest measures error rate
    alert_allowed: bool = False          # implemented detectors stay muted (AGENTS.md §10)
