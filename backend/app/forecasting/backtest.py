from dataclasses import dataclass
from datetime import datetime
from statistics import fmean

from app.forecasting.baseline import forecast_asset
from app.forecasting.models import ForecastInput, ForecastStrategy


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
    input_snapshots: tuple[BacktestSnapshot, ...]


@dataclass(frozen=True, kw_only=True)
class BacktestPrediction:
    target_round: int
    asset_id: int
    expected: float
    actual: int
    error: float
    p10: float
    p90: float
    within_interval: bool
    input_snapshot_ids: tuple[int, ...]


@dataclass(frozen=True, kw_only=True)
class BacktestResult:
    observation_count: int
    mae: float
    bias: float
    interval_coverage: float
    predictions: tuple[BacktestPrediction, ...]


def rolling_backtest(
    cases: tuple[BacktestCase, ...],
    strategy: ForecastStrategy,
    seed: int,
) -> BacktestResult:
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
    _validate_cutoff(case)
    forecast = forecast_asset(case.asset, strategy, seed)
    error = round(forecast.expected - case.actual_points, 4)
    return BacktestPrediction(
        target_round=case.target_round,
        asset_id=case.asset.asset_id,
        expected=forecast.expected,
        actual=case.actual_points,
        error=error,
        p10=forecast.p10,
        p90=forecast.p90,
        within_interval=forecast.p10 <= case.actual_points <= forecast.p90,
        input_snapshot_ids=tuple(item.snapshot_id for item in case.input_snapshots),
    )


def _validate_cutoff(case: BacktestCase) -> None:
    for snapshot in case.input_snapshots:
        if snapshot.round_number >= case.target_round:
            raise ValueError("backtest inputs must be before target round")
        if snapshot.fetched_at >= case.target_lock_time:
            raise ValueError("backtest input snapshot was fetched after target lock")
