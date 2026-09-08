from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import create_engine, event, func, select
from sqlalchemy.orm import Session, sessionmaker

from app.db import Base
from app.domain.assets import SnapshotPhase
from app.forecasting.models import ForecastStrategy
from app.persistence.forecast_models import (
    ForecastInputSnapshotRecord,
    ForecastPredictionRecord,
    ForecastReviewRecord,
    ForecastRunRecord,
)
from app.persistence.forecast_repositories import ForecastRepository
from app.persistence.forecast_review_repositories import ForecastReviewRepository
from app.persistence.models import Event
from app.persistence.repositories import SnapshotRepository
from app.seed.load_seed import parse_seed
from app.services.forecasting import ForecastQueryService

SEED_PATH = Path(__file__).parents[2] / "app" / "seed" / "2026_round_11.json"


def _clock() -> datetime:
    return datetime(2026, 7, 20, 12, tzinfo=UTC)


def test_save_forecast_reuses_same_versioned_run(session: Session) -> None:
    # Arrange
    SnapshotRepository(session).save_validated(parse_seed(SEED_PATH))
    forecast = ForecastQueryService(session, _clock).next_forecast(ForecastStrategy.BALANCED)
    assert forecast is not None
    repository = ForecastRepository(session)

    # Act
    first = repository.save(forecast)
    second = repository.save(forecast)

    # Assert
    assert first.run_id == second.run_id
    assert second.reused is True
    assert session.scalar(select(func.count(ForecastRunRecord.id))) == 1
    assert session.scalar(select(func.count(ForecastPredictionRecord.id))) == 33
    assert session.scalar(select(func.count(ForecastInputSnapshotRecord.run_id))) == 1


def test_save_forecast_creates_calendar_target_before_its_first_snapshot(
    session: Session,
) -> None:
    # Arrange
    SnapshotRepository(session).save_validated(parse_seed(SEED_PATH))
    forecast = ForecastQueryService(
        session,
        lambda: datetime(2026, 9, 8, 12, tzinfo=UTC),
    ).next_forecast(ForecastStrategy.BALANCED)
    assert forecast is not None
    assert forecast.target_round == 14

    # Act
    summary = ForecastRepository(session).save(forecast)

    # Assert
    event_record = session.scalar(select(Event).where(Event.round_number == 14))
    assert summary.run_id > 0
    assert event_record is not None
    assert event_record.name == "Spanish Grand Prix"


def test_review_completed_forecast_stores_actual_error(session: Session) -> None:
    # Arrange
    seed = parse_seed(SEED_PATH)
    SnapshotRepository(session).save_validated(seed)
    forecast = ForecastQueryService(session, _clock).next_forecast(ForecastStrategy.BALANCED)
    assert forecast is not None
    repository = ForecastRepository(session)
    repository.save(forecast)
    final_assets = tuple(replace(asset, round_points=5) for asset in seed.assets)
    SnapshotRepository(session).save_validated(
        replace(
            seed,
            snapshot_phase=SnapshotPhase.FINAL,
            raw_content="final-round-11",
            assets=final_assets,
        )
    )

    # Act
    summary = ForecastReviewRepository(session).review_completed(_clock())

    # Assert
    assert summary.reviewed_count == 33
    review = session.scalar(select(ForecastReviewRecord))
    assert review is not None
    assert review.actual_points == 5


def test_save_recovers_when_concurrent_forecast_insert_wins(tmp_path: Path) -> None:
    # Arrange
    factory = _sqlite_factory(tmp_path)
    with factory() as setup:
        SnapshotRepository(setup).save_validated(parse_seed(SEED_PATH))
        forecast = ForecastQueryService(setup, _clock).next_forecast(ForecastStrategy.BALANCED)
        assert forecast is not None
    with factory() as loser:
        did_insert = False

        def insert_winner(_session: Session, *_args: object) -> None:
            nonlocal did_insert
            if did_insert:
                return
            did_insert = True
            with factory() as winner:
                ForecastRepository(winner).save(forecast)

        event.listen(loser, "before_flush", insert_winner)

        # Act
        try:
            summary = ForecastRepository(loser).save(forecast)
        finally:
            event.remove(loser, "before_flush", insert_winner)

        # Assert
        assert summary.reused is True
        assert loser.scalar(select(func.count(ForecastRunRecord.id))) == 1


def _sqlite_factory(tmp_path: Path) -> sessionmaker[Session]:
    engine = create_engine(
        f"sqlite+pysqlite:///{(tmp_path / 'forecasts.db').as_posix()}",
        connect_args={"timeout": 1},
    )
    with engine.begin() as connection:
        connection.exec_driver_sql("PRAGMA journal_mode=WAL")
    Base.metadata.create_all(engine)
    return sessionmaker(engine, expire_on_commit=False)
