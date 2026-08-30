from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import pytest

from app.domain.assets import AssetKind
from app.forecasting.backtest import BacktestCase, BacktestSnapshot, rolling_backtest
from app.forecasting.models import ForecastInput, ForecastStrategy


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


@dataclass(frozen=True, kw_only=True)
class _CaseOptions:
    target_round: int
    actual_points: int
    lock_time: datetime
    fetched_at: datetime | None = None
    input_round: int = 2


def _case(options: _CaseOptions) -> BacktestCase:
    asset = ForecastInput(
        asset_id=1,
        name="Test Driver",
        kind=AssetKind.DRIVER,
        price_tenths=100,
        round_scores=(10, 20) if options.target_round == 3 else (10, 20, 24),
        price_changes_tenths=(0, 1),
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
        input_snapshots=(snapshot,),
    )
