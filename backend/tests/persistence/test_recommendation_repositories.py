from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.forecasting.models import ForecastStrategy
from app.optimization.models import LineupConstraints
from app.optimization.search import optimize_lineups
from app.persistence.forecast_repositories import ForecastRepository
from app.persistence.recommendation_models import RecommendationRunRecord
from app.persistence.recommendation_repositories import RecommendationRepository
from app.persistence.repositories import SnapshotRepository
from app.seed.load_seed import parse_seed
from app.services.forecasting import ForecastQueryService
from app.services.recommendations import (
    RecommendationSet,
    _candidates,
)
from app.services.recommendations import (
    _recommendation as _build_lineup_recommendation,
)

SEED_PATH = Path(__file__).parents[2] / "app" / "seed" / "2026_round_11.json"


def _clock() -> datetime:
    return datetime(2026, 7, 20, 12, tzinfo=UTC)


def _forecast_run_id(session: Session) -> int:
    SnapshotRepository(session).save_validated(parse_seed(SEED_PATH))
    forecast = ForecastQueryService(session, _clock).next_forecast(ForecastStrategy.BALANCED)
    assert forecast is not None
    return ForecastRepository(session).save(forecast).run_id


def _recommendation(session: Session, constraints: LineupConstraints):
    forecast = ForecastQueryService(session, _clock).next_forecast(ForecastStrategy.BALANCED)
    assert forecast is not None
    candidates = _candidates(forecast)
    optimized = optimize_lineups(candidates, constraints, ForecastStrategy.BALANCED)
    return RecommendationSet(
        target_round=forecast.target_round,
        event_name=forecast.event_name,
        generated_at=forecast.generated_at,
        model_version=forecast.model_version,
        strategy=forecast.strategy,
        lineups=tuple(
            _build_lineup_recommendation(item, candidates, constraints) for item in optimized
        ),
        source=forecast.source,
        recommendation_run_id=0,
        reused=False,
    )


def test_save_same_forecast_and_constraints_reuses_recommendation(session: Session) -> None:
    # Arrange
    forecast_run_id = _forecast_run_id(session)
    constraints = LineupConstraints(budget_tenths=1000, locked_ids=frozenset({1}))
    recommendation = _recommendation(session, constraints)
    assert recommendation is not None
    repository = RecommendationRepository(session)

    # Act
    first = repository.save(forecast_run_id, constraints, recommendation)
    second = repository.save(forecast_run_id, constraints, recommendation)

    # Assert
    assert second.run_id == first.run_id
    assert second.reused is True
    assert session.scalar(select(func.count(RecommendationRunRecord.id))) == 1


def test_save_different_constraints_creates_another_recommendation(session: Session) -> None:
    # Arrange
    forecast_run_id = _forecast_run_id(session)
    base_constraints = LineupConstraints(budget_tenths=1000)
    changed_constraints = LineupConstraints(budget_tenths=990)
    base_recommendation = _recommendation(session, base_constraints)
    changed_recommendation = _recommendation(session, changed_constraints)
    assert base_recommendation is not None
    assert changed_recommendation is not None
    repository = RecommendationRepository(session)

    # Act
    first = repository.save(forecast_run_id, base_constraints, base_recommendation)
    second = repository.save(forecast_run_id, changed_constraints, changed_recommendation)

    # Assert
    assert second.run_id != first.run_id


def test_save_rejects_lineup_that_fails_independent_validation(session: Session) -> None:
    # Arrange
    forecast_run_id = _forecast_run_id(session)
    constraints = LineupConstraints(budget_tenths=1000)
    recommendation = _recommendation(session, constraints)
    assert recommendation is not None
    illegal_recommendation = replace(
        recommendation,
        lineups=(replace(recommendation.lineups[0], legality_verified=False),),
    )
    repository = RecommendationRepository(session)

    # Act / Assert
    with pytest.raises(ValueError, match="recommendation lineup must be legal"):
        repository.save(forecast_run_id, constraints, illegal_recommendation)
    assert session.scalar(select(func.count(RecommendationRunRecord.id))) == 0


def test_save_rejects_lineup_that_violates_constraints_even_if_marked_legal(
    session: Session,
) -> None:
    # Arrange
    forecast_run_id = _forecast_run_id(session)
    constraints = LineupConstraints(budget_tenths=1000)
    recommendation = _recommendation(session, constraints)
    illegal_recommendation = replace(
        recommendation,
        lineups=(
            replace(
                recommendation.lineups[0],
                drivers=recommendation.lineups[0].drivers[1:],
                legality_verified=True,
            ),
        ),
    )
    repository = RecommendationRepository(session)

    # Act / Assert
    with pytest.raises(ValueError, match="recommendation lineup must be legal"):
        repository.save(forecast_run_id, constraints, illegal_recommendation)
    assert session.scalar(select(func.count(RecommendationRunRecord.id))) == 0
