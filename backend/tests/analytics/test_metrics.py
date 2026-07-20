from decimal import Decimal

from app.analytics.metrics import (
    AssetMetricStatus,
    AssetSnapshotValue,
    compute_asset_metrics,
)


def test_computes_latest_and_rolling_metrics_from_four_rounds() -> None:
    # Arrange
    history = [
        _value(8, 240, 100),
        _value(9, 245, 120),
        _value(10, 250, 150),
        _value(11, 256, 175),
    ]

    # Act
    metrics = compute_asset_metrics(history)

    # Assert
    assert metrics.status is AssetMetricStatus.AVAILABLE
    assert metrics.latest_round == 11
    assert metrics.latest_price_tenths == 256
    assert metrics.latest_season_points == 175
    assert metrics.round_points_delta == 25
    assert metrics.round_price_delta_tenths == 6
    assert metrics.rolling_three_points_mean == Decimal("25.0000")
    assert metrics.rolling_three_points_stddev == Decimal("4.0825")
    assert metrics.points_per_million == Decimal("6.8359")


def test_single_snapshot_keeps_latest_value_and_marks_history_insufficient() -> None:
    # Arrange
    history = [_value(11, 256, 401)]

    # Act
    metrics = compute_asset_metrics(history)

    # Assert
    assert metrics.status is AssetMetricStatus.INSUFFICIENT_HISTORY
    assert metrics.latest_round == 11
    assert metrics.round_points_delta is None
    assert metrics.round_price_delta_tenths is None
    assert metrics.rolling_three_points_mean is None
    assert metrics.rolling_three_points_stddev is None
    assert metrics.points_per_million == Decimal("15.6641")


def test_empty_history_returns_no_data_status() -> None:
    # Arrange and Act
    metrics = compute_asset_metrics([])

    # Assert
    assert metrics.status is AssetMetricStatus.NO_DATA
    assert metrics.latest_round is None
    assert metrics.points_per_million is None


def _value(round_number: int, price_tenths: int, points: int) -> AssetSnapshotValue:
    return AssetSnapshotValue(
        round_number=round_number,
        price_tenths=price_tenths,
        season_points=points,
    )
