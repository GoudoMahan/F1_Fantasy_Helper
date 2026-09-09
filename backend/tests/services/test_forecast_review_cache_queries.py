from datetime import UTC, datetime

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.forecasting.models import ForecastStrategy
from app.persistence.backtest_models import BacktestSummaryRecord
from app.services import backtesting, recommendations
from app.services.backtest_input_signatures import (
    BacktestInputSignature,
    BacktestInputSignatureQuery,
)
from app.services.backtesting import BacktestQueryService
from app.services.forecast_review_queries import ForecastReviewQueryService
from tests.services.forecast_review_fixtures import insert_backtest_history


def test_reviews_read_current_signed_cache_without_computing(
    session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Arrange
    insert_backtest_history(session)
    signature = BacktestInputSignature(
        through_round=12,
        fingerprint="backtest".ljust(64, "0"),
    )
    monkeypatch.setattr(BacktestInputSignatureQuery, "get", lambda _self: signature)

    def fail_if_called(*_args, **_kwargs):
        raise AssertionError("review reads must not compute forecasts or optimization")

    monkeypatch.setattr(BacktestQueryService, "_cases", fail_if_called)
    monkeypatch.setattr(backtesting, "rolling_backtest", fail_if_called)
    monkeypatch.setattr(recommendations, "optimize_lineups", fail_if_called)

    # Act
    result = ForecastReviewQueryService(session, _clock).get(
        ForecastStrategy.BALANCED,
        limit=5,
    )

    # Assert
    assert result.backtest_rounds
    assert result.backtest_stale is False
    assert result.backtest_generated_at == datetime(2026, 8, 30, 12, tzinfo=UTC)
    assert result.backtest_through_round == 12
    assert result.backtest_input_fingerprint == signature.fingerprint


def test_reviews_return_previous_complete_details_as_stale_when_current_cache_is_missing(
    session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Arrange
    insert_backtest_history(session)
    signature = BacktestInputSignature(through_round=13, fingerprint="current".ljust(64, "0"))
    monkeypatch.setattr(BacktestInputSignatureQuery, "get", lambda _self: signature)

    # Act
    result = ForecastReviewQueryService(session, _clock).get(
        ForecastStrategy.BALANCED,
        limit=5,
    )

    # Assert
    assert result.backtest_rounds[0].target_round == 12
    assert result.backtest_stale is True
    assert result.backtest_through_round == 12
    assert result.backtest_input_fingerprint == "backtest".ljust(64, "0")


def test_reviews_ignore_legacy_cache_without_round_details(
    session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Arrange
    insert_backtest_history(session)
    record = session.scalar(select(BacktestSummaryRecord))
    assert record is not None
    record.round_details_json = "[]"
    session.commit()
    signature = BacktestInputSignature(
        through_round=record.through_round,
        fingerprint=record.input_fingerprint,
    )
    monkeypatch.setattr(BacktestInputSignatureQuery, "get", lambda _self: signature)

    # Act
    result = ForecastReviewQueryService(session, _clock).get(ForecastStrategy.BALANCED)

    # Assert
    assert result.backtest_rounds == ()
    assert result.backtest_stale is False
    assert result.backtest_generated_at is None


def _clock() -> datetime:
    return datetime(2026, 9, 8, 12, tzinfo=UTC)
