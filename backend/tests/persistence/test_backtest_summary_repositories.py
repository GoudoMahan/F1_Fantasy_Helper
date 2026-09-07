import json
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.assets import AssetKind
from app.forecasting.backtest import BacktestMiss, BacktestRoundDetail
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
        round_details=(_round_detail(),),
    )
    first = repository.upsert(first_value)
    second = repository.upsert(
        BacktestSummaryInput(
            **key,
            generated_at=datetime(2026, 8, 31, tzinfo=UTC),
            observation_count=23,
            mae=1.4,
            bias=-0.1,
            interval_coverage=0.9,
            target_rounds=(11, 12),
            latest_bias_direction="neutral",
            round_details=(_round_detail(),),
        )
    )

    # Assert
    assert first.id == second.id
    assert session.scalars(select(BacktestSummaryRecord)).all()[0].observation_count == 23
    assert repository.find(first_value.key) is not None
    assert json.loads(second.round_details_json) == [
        {
            "target_round": 12,
            "observation_count": 2,
            "mae": 3.0,
            "bias": 1.0,
            "interval_coverage": 0.5,
            "price_direction_accuracy": 0.5,
            "top_misses": [
                {
                    "asset_id": 1,
                    "asset_name": "Test Driver",
                    "kind": "driver",
                    "expected": 15.0,
                    "actual": 10,
                    "error": 5.0,
                    "absolute_error": 5.0,
                    "p10": 8.0,
                    "p90": 20.0,
                    "within_interval": True,
                    "predicted_price_direction": "up",
                    "actual_price_direction": "down",
                }
            ],
        }
    ]


def _round_detail() -> BacktestRoundDetail:
    return BacktestRoundDetail(
        target_round=12,
        observation_count=2,
        mae=3.0,
        bias=1.0,
        interval_coverage=0.5,
        price_direction_accuracy=0.5,
        top_misses=(
            BacktestMiss(
                asset_id=1,
                asset_name="Test Driver",
                kind=AssetKind.DRIVER,
                expected=15.0,
                actual=10,
                error=5.0,
                absolute_error=5.0,
                p10=8.0,
                p90=20.0,
                within_interval=True,
                predicted_price_direction="up",
                actual_price_direction="down",
            ),
        ),
    )
