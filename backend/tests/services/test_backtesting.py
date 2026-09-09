from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.assets import AssetKind
from app.forecasting.backtest import BacktestCase, BacktestSnapshot
from app.forecasting.models import ForecastInput, ForecastStrategy
from app.persistence.backtest_models import BacktestSummaryRecord
from app.services.backtest_input_signatures import BacktestInputSignature
from app.services.backtesting import BacktestQueryService


def test_run_persists_round_details_and_reuses_them_without_building_cases(
    session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Arrange
    service = _service_with_cases(session, monkeypatch)
    first = service.run(ForecastStrategy.BALANCED)
    assert first is not None
    stored = session.scalar(select(BacktestSummaryRecord))
    assert stored is not None
    calls = 0

    def counted_cases() -> tuple[BacktestCase, ...]:
        nonlocal calls
        calls += 1
        return _backtest_cases()

    monkeypatch.setattr(service, "_cases", counted_cases)

    # Act
    cached = service.run(ForecastStrategy.BALANCED)

    # Assert
    assert stored.round_details_json != "[]"
    assert cached is not None
    assert calls == 0
    assert cached.stale is False
    assert cached.round_details == first.round_details


def test_run_with_legacy_empty_round_details_recomputes_once(
    session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Arrange
    service = _service_with_cases(session, monkeypatch)
    assert service.run(ForecastStrategy.BALANCED) is not None
    stored = session.scalar(select(BacktestSummaryRecord))
    assert stored is not None
    stored.round_details_json = "[]"
    session.commit()
    calls = 0
    original_cases = service._cases

    def counted_cases() -> tuple[BacktestCase, ...]:
        nonlocal calls
        calls += 1
        return original_cases()

    monkeypatch.setattr(service, "_cases", counted_cases)

    # Act
    refreshed = service.run(ForecastStrategy.BALANCED)

    # Assert
    assert refreshed is not None
    assert refreshed.round_details
    assert calls == 1


def _service_with_cases(
    session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> BacktestQueryService:
    service = BacktestQueryService(session, lambda: datetime(2026, 8, 30, tzinfo=UTC))
    signature = BacktestInputSignature(through_round=12, fingerprint="a" * 64)
    monkeypatch.setattr(service, "_input_signature", lambda: signature)
    monkeypatch.setattr(service, "_cases", _backtest_cases)
    return service


def _backtest_cases() -> tuple[BacktestCase, ...]:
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
