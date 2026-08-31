from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.persistence.backtest_models import BacktestSummaryRecord
from app.persistence.backtest_summary_repositories import (
    BacktestSummaryInput,
    BacktestSummaryRepository,
)


def test_upsert_backtest_summary_replaces_same_cache_key(session: Session) -> None:
    # Arrange
    repository = BacktestSummaryRepository(session)
    key = dict(
        model_version="baseline-2026.1",
        strategy="balanced",
        through_round=12,
        input_fingerprint="f" * 64,
    )

    # Act
    first_value = BacktestSummaryInput(
        **key,
        generated_at=datetime(2026, 8, 30, tzinfo=UTC),
        observation_count=22,
        mae=1.5,
        bias=-0.2,
        interval_coverage=0.8,
        target_rounds=(11, 12),
        latest_bias_direction="under",
    )
    first = repository.upsert(first_value)
    second = repository.upsert(BacktestSummaryInput(
        **key,
        generated_at=datetime(2026, 8, 31, tzinfo=UTC),
        observation_count=23,
        mae=1.4,
        bias=-0.1,
        interval_coverage=0.9,
        target_rounds=(11, 12),
        latest_bias_direction="neutral",
    ))

    # Assert
    assert first.id == second.id
    assert session.scalars(select(BacktestSummaryRecord)).all()[0].observation_count == 23
    assert repository.find(first_value.key) is not None
