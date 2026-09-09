from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import datetime

from sqlalchemy.orm import Session

from app.forecasting.models import ForecastStrategy
from app.optimization.models import CandidateAsset, LineupConstraints, OptimizedLineup
from app.optimization.search import optimize_lineups
from app.optimization.validator import validate_lineup
from app.persistence.forecast_repositories import ForecastRepository
from app.persistence.recommendation_repositories import RecommendationRepository
from app.services.assets import SourceStatus
from app.services.forecasting import (
    ForecastCollection,
    ForecastQueryService,
    ForecastView,
)


@dataclass(frozen=True, kw_only=True)
class LineupRecommendation:
    drivers: tuple[CandidateAsset, ...]
    constructors: tuple[CandidateAsset, ...]
    total_cost_tenths: int
    expected: float
    p10: float
    median: float
    p90: float
    objective: float
    explanations: tuple[str, ...]
    legality_verified: bool


@dataclass(frozen=True, kw_only=True)
class RecommendationSet:
    target_round: int
    event_name: str
    generated_at: datetime
    model_version: str
    strategy: ForecastStrategy
    lineups: tuple[LineupRecommendation, ...]
    source: SourceStatus
    recommendation_run_id: int
    reused: bool


class RecommendationLockedError(Exception):
    """Raised when recommendation writes are attempted after the event lock."""


class RecommendationInfeasibleError(Exception):
    """Raised when no lineup can satisfy the requested constraints."""


class RecommendationService:
    def __init__(self, session: Session, clock: Callable[[], datetime]) -> None:
        self._session = session
        self._clock = clock
        self._forecasting = ForecastQueryService(session, clock)

    def optimize(
        self,
        strategy: ForecastStrategy,
        constraints: LineupConstraints,
    ) -> RecommendationSet | None:
        forecast = self._forecasting.next_forecast(strategy)
        if forecast is None:
            return None
        if forecast.is_locked:
            raise RecommendationLockedError()
        candidates = _candidates(forecast)
        optimized = optimize_lineups(candidates, constraints, strategy)
        if not optimized:
            raise RecommendationInfeasibleError()
        lineups = tuple(_recommendation(item, candidates, constraints) for item in optimized)
        recommendation = _recommendation_set(forecast, strategy, lineups)
        return self._persist(forecast, constraints, recommendation)

    def _persist(
        self,
        forecast: ForecastCollection,
        constraints: LineupConstraints,
        recommendation: RecommendationSet,
    ) -> RecommendationSet:
        if self._clock() >= forecast.lock_at:
            raise RecommendationLockedError()
        forecast_summary = ForecastRepository(self._session).save(forecast)
        repository = RecommendationRepository(self._session)
        summary = repository.save(forecast_summary.run_id, constraints, recommendation)
        return replace(
            recommendation,
            generated_at=repository.generated_at(summary.run_id),
            recommendation_run_id=summary.run_id,
            reused=summary.reused,
        )


def _recommendation_set(
    forecast: ForecastCollection,
    strategy: ForecastStrategy,
    lineups: tuple[LineupRecommendation, ...],
) -> RecommendationSet:
    return RecommendationSet(
        target_round=forecast.target_round,
        event_name=forecast.event_name,
        generated_at=forecast.generated_at,
        model_version=forecast.model_version,
        strategy=strategy,
        lineups=lineups,
        source=forecast.source,
        recommendation_run_id=0,
        reused=False,
    )


def _candidates(forecast: ForecastCollection) -> tuple[CandidateAsset, ...]:
    return tuple(_candidate(item) for item in (*forecast.drivers, *forecast.constructors))


def _candidate(view: ForecastView) -> CandidateAsset:
    forecast = view.forecast
    return CandidateAsset(
        asset_id=forecast.asset_id,
        name=forecast.name,
        kind=forecast.kind,
        price_tenths=forecast.price_tenths,
        expected=forecast.expected,
        p10=forecast.p10,
        p90=forecast.p90,
        volatility=forecast.volatility,
        negative_probability=forecast.negative_probability,
    )


def _recommendation(
    optimized: OptimizedLineup,
    candidates: tuple[CandidateAsset, ...],
    constraints: LineupConstraints,
) -> LineupRecommendation:
    lookup = {asset.asset_id: asset for asset in candidates}
    legality = validate_lineup(optimized.lineup, candidates, constraints)
    return LineupRecommendation(
        drivers=tuple(lookup[item] for item in optimized.lineup.driver_ids),
        constructors=tuple(lookup[item] for item in optimized.lineup.constructor_ids),
        total_cost_tenths=optimized.total_cost_tenths,
        expected=optimized.expected,
        p10=optimized.p10,
        median=optimized.median,
        p90=optimized.p90,
        objective=optimized.objective,
        explanations=optimized.explanations,
        legality_verified=legality.is_legal,
    )
