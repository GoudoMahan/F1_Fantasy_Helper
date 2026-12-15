from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import pytest

from app.domain.assets import AssetKind
from app.forecasting.backtest import (
    BacktestCase,
    BacktestPrediction,
    BacktestPriceResult,
    BacktestSnapshot,
    _predicted_direction,
    reconstructed_backtest,
    rolling_backtest,
    summarize_rounds,
)
from app.forecasting.models import ForecastInput, ForecastStrategy, PriceDirectionForecast


def test_rolling_backtest_reports_error_bias_and_interval_coverage() -> None:
    # Arrange
    lock_time = datetime(2026, 4, 1, 12, tzinfo=UTC)
    cases = (
        _case(_CaseOptions(target_round=3, actual_points=24, lock_time=lock_time)),
        _case(
            _CaseOptions(
                target_round=4,
                actual_points=16,
                lock_time=lock_time + timedelta(days=14),
            )
        ),
    )

    # Act
    result = rolling_backtest(cases, ForecastStrategy.BALANCED, seed=2026)

    # Assert
    assert result.observation_count == 2
    assert result.mae >= 0
    assert result.bias == pytest.approx(
        sum(item.error for item in result.predictions) / 2,
    )
    assert 0 <= result.interval_coverage <= 1


def test_rolling_backtest_rejects_snapshot_fetched_after_target_lock() -> None:
    # Arrange
    lock_time = datetime(2026, 4, 1, 12, tzinfo=UTC)
    case = _case(
        _CaseOptions(
            target_round=3,
            actual_points=24,
            lock_time=lock_time,
            fetched_at=lock_time,
        )
    )

    # Act and Assert
    with pytest.raises(ValueError, match="after target lock"):
        rolling_backtest((case,), ForecastStrategy.BALANCED, seed=2026)


def test_rolling_backtest_rejects_target_round_input() -> None:
    # Arrange
    lock_time = datetime(2026, 4, 1, 12, tzinfo=UTC)
    case = _case(
        _CaseOptions(
            target_round=3,
            actual_points=24,
            lock_time=lock_time,
            input_round=3,
        )
    )

    # Act and Assert
    with pytest.raises(ValueError, match="before target round"):
        rolling_backtest((case,), ForecastStrategy.BALANCED, seed=2026)
    with pytest.raises(ValueError, match="before target round"):
        reconstructed_backtest((case,), ForecastStrategy.BALANCED, seed=2026)


@pytest.mark.parametrize(
    ("price_changes", "actual_change", "expected_direction"),
    (
        ((3, 3, 3), 2, "up"),
        ((0, 0, 0), 0, "stay"),
        ((-3, -3, -3), -2, "down"),
    ),
)
def test_rolling_backtest_reports_price_direction_for_known_target_change(
    price_changes: tuple[int, ...],
    actual_change: int,
    expected_direction: str,
) -> None:
    # Arrange
    lock_time = datetime(2026, 4, 1, 12, tzinfo=UTC)
    case = _case(
        _CaseOptions(
            target_round=3,
            actual_points=24,
            lock_time=lock_time,
            price_changes=price_changes,
            actual_price_change_tenths=actual_change,
        )
    )

    # Act
    prediction = rolling_backtest((case,), ForecastStrategy.BALANCED, seed=2026).predictions[0]

    # Assert
    assert prediction.price.predicted_direction == expected_direction
    assert prediction.price.actual_direction == expected_direction
    assert prediction.price.correct is True


def test_rolling_backtest_without_target_price_change_leaves_price_accuracy_unknown() -> None:
    # Arrange
    lock_time = datetime(2026, 4, 1, 12, tzinfo=UTC)
    case = _case(
        _CaseOptions(
            target_round=3,
            actual_points=24,
            lock_time=lock_time,
            price_changes=(3, 3, 3),
            actual_price_change_tenths=None,
        )
    )

    # Act
    prediction = rolling_backtest((case,), ForecastStrategy.BALANCED, seed=2026).predictions[0]

    # Assert
    assert prediction.price.predicted_direction == "up"
    assert prediction.price.actual_direction is None
    assert prediction.price.correct is None


def test_predicted_price_direction_prefers_stay_when_probabilities_tie() -> None:
    # Arrange
    probabilities = PriceDirectionForecast(
        up_probability=0.4,
        stay_probability=0.4,
        down_probability=0.2,
        confidence="medium",
    )

    # Act
    direction = _predicted_direction(probabilities)

    # Assert
    assert direction == "stay"


def test_summarize_rounds_returns_round_metrics_and_price_accuracy() -> None:
    # Arrange
    predictions = (
        _prediction(asset_id=1, expected=15, actual=10, price_correct=True),
        _prediction(asset_id=2, expected=14, actual=13, price_correct=False),
    )

    # Act
    details = summarize_rounds(predictions, {1: "First Driver", 2: "Second Driver"})

    # Assert
    detail = details[0]
    assert detail.target_round == 12
    assert detail.observation_count == 2
    assert detail.mae == 3.0
    assert detail.price_direction_accuracy == 0.5


def test_summarize_rounds_without_known_price_changes_returns_unknown_accuracy() -> None:
    # Arrange
    prediction = _prediction(asset_id=1, expected=15, actual=10, price_correct=None)

    # Act
    detail = summarize_rounds((prediction,), {1: "First Driver"})[0]

    # Assert
    assert detail.price_direction_accuracy is None


def test_summarize_rounds_returns_five_largest_misses_in_descending_order() -> None:
    # Arrange
    predictions = tuple(
        _prediction(asset_id=asset_id, expected=error, actual=0, price_correct=True)
        for asset_id, error in enumerate((6, 5, 4, 3, 2, 1), start=1)
    )

    # Act
    detail = summarize_rounds(
        predictions,
        {asset_id: f"Driver {asset_id}" for asset_id in range(1, 7)},
    )[0]

    # Assert
    assert len(detail.top_misses) == 5
    assert [miss.absolute_error for miss in detail.top_misses] == [6, 5, 4, 3, 2]
    largest = detail.top_misses[0]
    assert largest.kind == AssetKind.DRIVER
    assert largest.error == 6
    assert largest.p10 == 0
    assert largest.p90 == 20
    assert largest.within_interval is True
    assert largest.predicted_price_direction == "up"
    assert largest.actual_price_direction == "up"


@dataclass(frozen=True, kw_only=True)
class _CaseOptions:
    target_round: int
    actual_points: int
    lock_time: datetime
    fetched_at: datetime | None = None
    input_round: int = 2
    price_changes: tuple[int, ...] = (0, 1)
    actual_price_change_tenths: int | None = 0


def _case(options: _CaseOptions) -> BacktestCase:
    asset = ForecastInput(
        asset_id=1,
        name="Test Driver",
        kind=AssetKind.DRIVER,
        price_tenths=100,
        round_scores=(10, 20) if options.target_round == 3 else (10, 20, 24),
        price_changes_tenths=options.price_changes,
    )
    snapshot = BacktestSnapshot(
        snapshot_id=options.input_round,
        round_number=options.input_round,
        fetched_at=options.fetched_at or options.lock_time - timedelta(days=1),
    )
    return BacktestCase(
        target_round=options.target_round,
        target_lock_time=options.lock_time,
        asset=asset,
        actual_points=options.actual_points,
        actual_price_change_tenths=options.actual_price_change_tenths,
        input_snapshots=(snapshot,),
    )


def _prediction(
    asset_id: int,
    expected: float,
    actual: int,
    price_correct: bool | None,
) -> BacktestPrediction:
    return BacktestPrediction(
        target_round=12,
        asset_id=asset_id,
        kind=AssetKind.DRIVER,
        expected=expected,
        actual=actual,
        error=expected - actual,
        p10=0,
        p90=20,
        within_interval=True,
        input_snapshot_ids=(asset_id,),
        price=BacktestPriceResult(
            predicted_direction="up",
            actual_direction=(None if price_correct is None else "up" if price_correct else "down"),
            correct=price_correct,
        ),
    )
