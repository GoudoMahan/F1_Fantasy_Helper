from collections import defaultdict
from dataclasses import dataclass
from statistics import fmean

from app.domain.assets import AssetKind


@dataclass(frozen=True, kw_only=True)
class BacktestPriceResult:
    predicted_direction: str
    actual_direction: str | None
    correct: bool | None


@dataclass(frozen=True, kw_only=True)
class BacktestPrediction:
    target_round: int
    asset_id: int
    kind: AssetKind
    expected: float
    actual: int
    error: float
    p10: float
    p90: float
    within_interval: bool
    input_snapshot_ids: tuple[int, ...]
    price: BacktestPriceResult


@dataclass(frozen=True, kw_only=True)
class BacktestMiss:
    asset_id: int
    asset_name: str
    kind: AssetKind
    expected: float
    actual: int
    error: float
    absolute_error: float
    p10: float
    p90: float
    within_interval: bool
    predicted_price_direction: str
    actual_price_direction: str | None


@dataclass(frozen=True, kw_only=True)
class BacktestRoundDetail:
    target_round: int
    observation_count: int
    mae: float
    bias: float
    interval_coverage: float
    price_direction_accuracy: float | None
    top_misses: tuple[BacktestMiss, ...]


@dataclass(frozen=True, kw_only=True)
class BacktestResult:
    observation_count: int
    mae: float
    bias: float
    interval_coverage: float
    predictions: tuple[BacktestPrediction, ...]


def summarize_rounds(
    predictions: tuple[BacktestPrediction, ...],
    asset_lookup: dict[int, str],
) -> tuple[BacktestRoundDetail, ...]:
    grouped: dict[int, list[BacktestPrediction]] = defaultdict(list)
    for prediction in predictions:
        grouped[prediction.target_round].append(prediction)
    return tuple(
        _round_detail(target_round, values, asset_lookup)
        for target_round, values in sorted(grouped.items())
    )


def _round_detail(
    target_round: int,
    predictions: list[BacktestPrediction],
    asset_lookup: dict[int, str],
) -> BacktestRoundDetail:
    known_prices = [item.price.correct for item in predictions if item.price.correct is not None]
    errors = [item.error for item in predictions]
    coverage = sum(item.within_interval for item in predictions) / len(predictions)
    return BacktestRoundDetail(
        target_round=target_round,
        observation_count=len(predictions),
        mae=round(fmean(abs(error) for error in errors), 4),
        bias=round(fmean(errors), 4),
        interval_coverage=round(coverage, 4),
        price_direction_accuracy=(
            round(sum(known_prices) / len(known_prices), 4) if known_prices else None
        ),
        top_misses=tuple(
            _miss(prediction, asset_lookup[prediction.asset_id])
            for prediction in sorted(
                predictions,
                key=lambda item: abs(item.error),
                reverse=True,
            )[:5]
        ),
    )


def _miss(prediction: BacktestPrediction, asset_name: str) -> BacktestMiss:
    return BacktestMiss(
        asset_id=prediction.asset_id,
        asset_name=asset_name,
        kind=prediction.kind,
        expected=prediction.expected,
        actual=prediction.actual,
        error=prediction.error,
        absolute_error=round(abs(prediction.error), 4),
        p10=prediction.p10,
        p90=prediction.p90,
        within_interval=prediction.within_interval,
        predicted_price_direction=prediction.price.predicted_direction,
        actual_price_direction=prediction.price.actual_direction,
    )
