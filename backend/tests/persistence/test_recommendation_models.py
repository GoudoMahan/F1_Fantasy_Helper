from sqlalchemy import UniqueConstraint

from app.persistence.backtest_models import BacktestSummaryRecord
from app.persistence.recommendation_models import (
    RecommendationLineupAssetRecord,
    RecommendationLineupRecord,
    RecommendationRunRecord,
)


def _unique_sets(table) -> list[set[str]]:
    return [
        set(constraint.columns.keys())
        for constraint in table.constraints
        if isinstance(constraint, UniqueConstraint)
    ]


def test_recommendation_schema_has_idempotency_and_slot_constraints() -> None:
    # Arrange and Act
    run = RecommendationRunRecord.__table__
    lineup = RecommendationLineupRecord.__table__
    asset = RecommendationLineupAssetRecord.__table__

    # Assert
    assert {"forecast_run_id", "budget_tenths", "constraints_fingerprint"} in _unique_sets(run)
    assert {"recommendation_run_id", "rank"} in _unique_sets(lineup)
    assert {"lineup_id", "asset_kind", "slot_index"} in _unique_sets(asset)


def test_backtest_summary_has_round_details_cache() -> None:
    # Arrange and Act
    columns = BacktestSummaryRecord.__table__.columns

    # Assert
    assert "round_details_json" in columns


def test_recommendation_lineup_median_is_optional_for_legacy_rows() -> None:
    # Arrange and Act
    median = RecommendationLineupRecord.__table__.columns["median"]

    # Assert
    assert median.nullable is True
