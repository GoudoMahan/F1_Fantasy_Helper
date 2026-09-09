from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlalchemy import create_engine, event, func, select
from sqlalchemy.orm import Session, sessionmaker

from app.db import Base
from app.forecasting.models import ForecastStrategy
from app.optimization.models import CandidateAsset, LineupConstraints
from app.optimization.search import optimize_lineups
from app.persistence.forecast_repositories import ForecastRepository
from app.persistence.models import AssetRecord
from app.persistence.recommendation_models import (
    RecommendationLineupRecord,
    RecommendationRunRecord,
)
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


def test_save_rejects_recommendation_without_lineups(session: Session) -> None:
    # Arrange
    forecast_run_id = _forecast_run_id(session)
    constraints = LineupConstraints(budget_tenths=1000)
    empty = replace(_recommendation(session, constraints), lineups=())

    # Act / Assert
    with pytest.raises(ValueError, match="recommendation lineup must be legal"):
        RecommendationRepository(session).save(forecast_run_id, constraints, empty)
    assert session.scalar(select(func.count(RecommendationRunRecord.id))) == 0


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


def test_save_rejects_forged_asset_price(session: Session) -> None:
    # Arrange
    forecast_run_id = _forecast_run_id(session)
    constraints = LineupConstraints(budget_tenths=1000)
    recommendation = _recommendation(session, constraints)
    lineup = recommendation.lineups[0]
    forged = replace(lineup.drivers[0], price_tenths=lineup.drivers[0].price_tenths + 1)
    illegal_recommendation = _replace_first_driver(recommendation, forged)

    # Act / Assert
    with pytest.raises(ValueError, match="recommendation lineup must be legal"):
        RecommendationRepository(session).save(forecast_run_id, constraints, illegal_recommendation)


def test_save_rejects_forged_asset_kind(session: Session) -> None:
    # Arrange
    forecast_run_id = _forecast_run_id(session)
    constraints = LineupConstraints(budget_tenths=1000)
    recommendation = _recommendation(session, constraints)
    lineup = recommendation.lineups[0]
    forged = replace(lineup.drivers[0], kind=lineup.constructors[0].kind)
    illegal_recommendation = _replace_first_driver(recommendation, forged)

    # Act / Assert
    with pytest.raises(ValueError, match="recommendation lineup must be legal"):
        RecommendationRepository(session).save(forecast_run_id, constraints, illegal_recommendation)


def test_save_rejects_asset_outside_forecast_run(session: Session) -> None:
    # Arrange
    forecast_run_id = _forecast_run_id(session)
    constraints = LineupConstraints(budget_tenths=1000)
    recommendation = _recommendation(session, constraints)
    season_id = session.scalar(select(AssetRecord.season_id).limit(1))
    assert season_id is not None
    foreign_asset = AssetRecord(
        season_id=season_id,
        kind="driver",
        name="Foreign Asset",
        team_name="Foreign Team",
    )
    session.add(foreign_asset)
    session.commit()
    lineup = recommendation.lineups[0]
    forged = replace(lineup.drivers[0], asset_id=foreign_asset.id)
    illegal_recommendation = _replace_first_driver(recommendation, forged)

    # Act / Assert
    with pytest.raises(ValueError, match="recommendation lineup must be legal"):
        RecommendationRepository(session).save(forecast_run_id, constraints, illegal_recommendation)


def test_save_rejects_inconsistent_derived_total_cost(session: Session) -> None:
    # Arrange
    forecast_run_id = _forecast_run_id(session)
    constraints = LineupConstraints(budget_tenths=1000)
    recommendation = _recommendation(session, constraints)
    lineup = recommendation.lineups[0]
    illegal_recommendation = replace(
        recommendation,
        lineups=(replace(lineup, total_cost_tenths=lineup.total_cost_tenths + 1),),
    )

    # Act / Assert
    with pytest.raises(ValueError, match="recommendation lineup must be legal"):
        RecommendationRepository(session).save(forecast_run_id, constraints, illegal_recommendation)


def test_save_rolls_back_parent_when_child_write_fails(session: Session) -> None:
    # Arrange
    forecast_run_id = _forecast_run_id(session)
    constraints = LineupConstraints(budget_tenths=1000)
    recommendation = _recommendation(session, constraints)

    def fail_child_write(_session: Session, *_args: object) -> None:
        if any(isinstance(item, RecommendationLineupRecord) for item in _session.new):
            raise RuntimeError("forced child write failure")

    event.listen(session, "before_flush", fail_child_write)

    # Act / Assert
    try:
        with pytest.raises(RuntimeError, match="forced child write failure"):
            RecommendationRepository(session).save(forecast_run_id, constraints, recommendation)
    finally:
        event.remove(session, "before_flush", fail_child_write)
    assert session.scalar(select(func.count(RecommendationRunRecord.id))) == 0


def test_save_recovers_when_concurrent_recommendation_insert_wins(tmp_path: Path) -> None:
    # Arrange
    factory = _sqlite_factory(tmp_path)
    with factory() as setup:
        forecast_run_id = _forecast_run_id(setup)
        constraints = LineupConstraints(budget_tenths=1000)
        recommendation = _recommendation(setup, constraints)
    with factory() as loser:
        did_insert = False

        def insert_winner(_session: Session, *_args: object) -> None:
            nonlocal did_insert
            if did_insert:
                return
            did_insert = True
            with factory() as winner:
                RecommendationRepository(winner).save(
                    forecast_run_id,
                    constraints,
                    recommendation,
                )

        event.listen(loser, "before_flush", insert_winner)

        # Act
        try:
            summary = RecommendationRepository(loser).save(
                forecast_run_id,
                constraints,
                recommendation,
            )
        finally:
            event.remove(loser, "before_flush", insert_winner)

        # Assert
        assert summary.reused is True
        assert summary.run_id > 0
        assert loser.scalar(select(func.count(RecommendationRunRecord.id))) == 1


def test_save_persists_the_simulated_lineup_median(session: Session) -> None:
    # Arrange
    forecast_run_id = _forecast_run_id(session)
    constraints = LineupConstraints(budget_tenths=1000)
    recommendation = _recommendation(session, constraints)

    # Act
    RecommendationRepository(session).save(forecast_run_id, constraints, recommendation)

    # Assert
    saved_lineup = session.scalar(select(RecommendationLineupRecord))
    assert saved_lineup is not None
    assert float(saved_lineup.median) == recommendation.lineups[0].median


def _sqlite_factory(tmp_path: Path) -> sessionmaker[Session]:
    engine = create_engine(
        f"sqlite+pysqlite:///{(tmp_path / 'recommendations.db').as_posix()}",
        connect_args={"timeout": 1},
    )
    with engine.begin() as connection:
        connection.exec_driver_sql("PRAGMA journal_mode=WAL")
    Base.metadata.create_all(engine)
    return sessionmaker(engine, expire_on_commit=False)


def _replace_first_driver(
    recommendation: RecommendationSet,
    forged: CandidateAsset,
) -> RecommendationSet:
    lineup = recommendation.lineups[0]
    return replace(
        recommendation,
        lineups=(replace(lineup, drivers=(forged, *lineup.drivers[1:])),),
    )
