from dataclasses import dataclass

from app.domain.assets import AssetKind


@dataclass(frozen=True, kw_only=True)
class CandidateAsset:
    asset_id: int
    name: str
    kind: AssetKind
    price_tenths: int
    expected: float
    p10: float
    p90: float
    volatility: float
    negative_probability: float


@dataclass(frozen=True, kw_only=True)
class LineupConstraints:
    budget_tenths: int = 1000
    driver_count: int = 5
    constructor_count: int = 2
    locked_ids: frozenset[int] = frozenset()
    excluded_ids: frozenset[int] = frozenset()
    current_ids: frozenset[int] = frozenset()
    free_transfers: int = 0


@dataclass(frozen=True, kw_only=True)
class ProposedLineup:
    driver_ids: tuple[int, ...]
    constructor_ids: tuple[int, ...]

    @property
    def all_ids(self) -> frozenset[int]:
        return frozenset((*self.driver_ids, *self.constructor_ids))


@dataclass(frozen=True, kw_only=True)
class LegalityReport:
    is_legal: bool
    total_cost_tenths: int
    errors: tuple[str, ...]


@dataclass(frozen=True, kw_only=True)
class OptimizedLineup:
    lineup: ProposedLineup
    total_cost_tenths: int
    expected: float
    p10: float
    median: float
    p90: float
    objective: float
    explanations: tuple[str, ...]
