from datetime import UTC, datetime, timedelta
from time import perf_counter

import pytest
from sqlalchemy.orm import Session

from app.domain.assets import AssetKind
from app.forecasting.backtest import BacktestCase, BacktestSnapshot
from app.forecasting.models import ForecastInput, ForecastStrategy
from app.services.backtest_input_signatures import BacktestInputSignature
from app.services.backtesting import BacktestQueryService


def test_backtest_cache_hit_with_round_details_stays_under_500ms(
    session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Arrange
    service = BacktestQueryService(session, lambda: datetime(2026, 8, 30, tzinfo=UTC))
    monkeypatch.setattr(
        service,
        "_input_signature",
        lambda: BacktestInputSignature(through_round=12, fingerprint="a" * 64),
    )
    monkeypatch.setattr(service, "_cases", _cases)
    assert service.run(ForecastStrategy.BALANCED) is not None

    def fail_if_cases_are_built() -> tuple[BacktestCase, ...]:
        raise AssertionError("cache hit must not build cases")

    monkeypatch.setattr(service, "_cases", fail_if_cases_are_built)

    # Act
    started = perf_counter()
    cached = service.run(ForecastStrategy.BALANCED)
    elapsed = perf_counter() - started

    # Assert
    assert cached is not None
    assert cached.stale is False
    assert cached.round_details
    assert elapsed < 0.5


def _cases() -> tuple[BacktestCase, ...]:
    lock_time = datetime(2026, 8, 1, tzinfo=UTC)
    return (
        BacktestCase(
            target_round=12,
            target_lock_time=lock_time,
            asset=ForecastInput(
                asset_id=1,
                name="Test Driver",
                kind=AssetKind.DRIVER,
                price_tenths=100,
                round_scores=(10, 20, 30),
                price_changes_tenths=(1, 2, 3),
            ),
            actual_points=21,
            actual_price_change_tenths=2,
            input_snapshots=(
                BacktestSnapshot(
                    snapshot_id=1,
                    round_number=11,
                    fetched_at=lock_time - timedelta(days=1),
                ),
            ),
        ),
    )
