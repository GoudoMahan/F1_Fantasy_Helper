from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from statistics import fmean

from app.forecasting.backtest_details import (
    BacktestMiss,
    BacktestPrediction,
    BacktestPriceResult,
    BacktestResult,
    BacktestRoundDetail,
    summarize_rounds,
)
from app.forecasting.baseline import forecast_asset
from app.forecasting.models import ForecastInput, ForecastStrategy, PriceDirectionForecast
from app.forecasting.pricing import performance_momentum, predict_price_direction

__all__ = [
    "BacktestCase",
    "BacktestMiss",
    "BacktestMode",
    "BacktestPrediction",
    "BacktestPriceResult",
    "BacktestResult",
    "BacktestRoundDetail",
    "BacktestSnapshot",
    "rolling_backtest",
    "reconstructed_backtest",
    "summarize_rounds",
]


class BacktestMode(StrEnum):
    STRICT = "strict"
    RECONSTRUCTED = "reconstructed"
    ARCHIVE = "archive"


@dataclass(frozen=True, kw_only=True)
class BacktestSnapshot:
    snapshot_id: int
    round_number: int
    fetched_at: datetime


@dataclass(frozen=True, kw_only=True)
class BacktestCase:
    target_round: int
    target_lock_time: datetime
    asset: ForecastInput
    actual_points: int
    actual_price_change_tenths: int | None
    input_snapshots: tuple[BacktestSnapshot, ...]


def rolling_backtest(
    cases: tuple[BacktestCase, ...],
    strategy: ForecastStrategy,
    seed: int,
) -> BacktestResult:
    for case in cases:
        _validate_cutoff(case)
    return reconstructed_backtest(cases, strategy, seed)


def reconstructed_backtest(
    cases: tuple[BacktestCase, ...], strategy: ForecastStrategy, seed: int
) -> BacktestResult:
    """Replay previous rounds, retaining actual capture times even for late imports."""
    if not cases:
        raise ValueError("backtest requires at least one case")
    predictions = tuple(
        _predict(case, strategy, seed + case.target_round * 1_000) for case in cases
    )
    errors = [prediction.error for prediction in predictions]
    coverage = sum(prediction.within_interval for prediction in predictions) / len(predictions)
    return BacktestResult(
        observation_count=len(predictions),
        mae=round(fmean(abs(error) for error in errors), 4),
        bias=round(fmean(errors), 4),
        interval_coverage=round(coverage, 4),
        predictions=predictions,
    )


def _predict(
    case: BacktestCase,
    strategy: ForecastStrategy,
    seed: int,
) -> BacktestPrediction:
    if not case.input_snapshots or any(
        item.round_number >= case.target_round for item in case.input_snapshots
    ):
        raise ValueError("backtest inputs must be before target round")
    forecast = forecast_asset(case.asset, strategy, seed)
    error = round(forecast.expected - case.actual_points, 4)
    return BacktestPrediction(
        target_round=case.target_round,
        asset_id=case.asset.asset_id,
        kind=case.asset.kind,
        expected=forecast.expected,
        actual=case.actual_points,
        error=error,
        p10=forecast.p10,
        p90=forecast.p90,
        within_interval=forecast.p10 <= case.actual_points <= forecast.p90,
        input_snapshot_ids=tuple(item.snapshot_id for item in case.input_snapshots),
        price=_price_result(case),
    )


def _price_result(case: BacktestCase) -> BacktestPriceResult:
    direction = predict_price_direction(
        case.asset.price_changes_tenths,
        performance_momentum(case.asset.round_scores),
    )
    predicted = _predicted_direction(direction)
    change = case.actual_price_change_tenths
    actual = None
    if change is not None:
        actual = "up" if change > 0 else "down" if change < 0 else "stay"
    return BacktestPriceResult(
        predicted_direction=predicted,
        actual_direction=actual,
        correct=predicted == actual if actual is not None else None,
    )


def _predicted_direction(direction: PriceDirectionForecast) -> str:
    candidates = (
        ("stay", direction.stay_probability),
        ("up", direction.up_probability),
        ("down", direction.down_probability),
    )
    return max(candidates, key=lambda item: item[1])[0]


def _validate_cutoff(case: BacktestCase) -> None:
    for snapshot in case.input_snapshots:
        if snapshot.round_number >= case.target_round:
            raise ValueError("backtest inputs must be before target round")
        if snapshot.fetched_at >= case.target_lock_time:
            raise ValueError("backtest input snapshot was fetched after target lock")
