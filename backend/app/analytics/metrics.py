from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from enum import StrEnum

FOUR_PLACES = Decimal("0.0001")


class AssetMetricStatus(StrEnum):
    AVAILABLE = "available"
    INSUFFICIENT_HISTORY = "insufficient_history"
    NO_DATA = "no_data"


@dataclass(frozen=True, kw_only=True)
class AssetSnapshotValue:
    round_number: int
    price_tenths: int
    season_points: int


@dataclass(frozen=True, kw_only=True)
class AssetMetrics:
    status: AssetMetricStatus
    latest_round: int | None
    latest_price_tenths: int | None
    latest_season_points: int | None
    round_points_delta: int | None
    round_price_delta_tenths: int | None
    rolling_three_points_mean: Decimal | None
    rolling_three_points_stddev: Decimal | None
    points_per_million: Decimal | None


def compute_asset_metrics(history: list[AssetSnapshotValue]) -> AssetMetrics:
    ordered = sorted(history, key=lambda item: item.round_number)
    if not ordered:
        return _empty_metrics()
    _ensure_unique_rounds(ordered)
    latest = ordered[-1]
    point_deltas = _deltas(ordered, "season_points")
    price_deltas = _deltas(ordered, "price_tenths")
    recent_points = point_deltas[-3:]
    status = _metric_status(recent_points)
    return AssetMetrics(
        status=status,
        latest_round=latest.round_number,
        latest_price_tenths=latest.price_tenths,
        latest_season_points=latest.season_points,
        round_points_delta=point_deltas[-1] if point_deltas else None,
        round_price_delta_tenths=price_deltas[-1] if price_deltas else None,
        rolling_three_points_mean=(
            _mean(recent_points) if status is AssetMetricStatus.AVAILABLE else None
        ),
        rolling_three_points_stddev=(
            _population_stddev(recent_points) if status is AssetMetricStatus.AVAILABLE else None
        ),
        points_per_million=_points_per_million(latest),
    )


def _empty_metrics() -> AssetMetrics:
    return AssetMetrics(
        status=AssetMetricStatus.NO_DATA,
        latest_round=None,
        latest_price_tenths=None,
        latest_season_points=None,
        round_points_delta=None,
        round_price_delta_tenths=None,
        rolling_three_points_mean=None,
        rolling_three_points_stddev=None,
        points_per_million=None,
    )


def _ensure_unique_rounds(history: list[AssetSnapshotValue]) -> None:
    rounds = [item.round_number for item in history]
    if len(rounds) != len(set(rounds)):
        raise ValueError("history must contain one value per round")


def _deltas(history: list[AssetSnapshotValue], field: str) -> list[int]:
    values = [getattr(item, field) for item in history]
    return [current - previous for previous, current in zip(values, values[1:], strict=False)]


def _metric_status(recent_points: list[int]) -> AssetMetricStatus:
    if len(recent_points) < 3:
        return AssetMetricStatus.INSUFFICIENT_HISTORY
    return AssetMetricStatus.AVAILABLE


def _mean(values: list[int]) -> Decimal:
    return (sum(Decimal(value) for value in values) / len(values)).quantize(
        FOUR_PLACES,
        rounding=ROUND_HALF_UP,
    )


def _population_stddev(values: list[int]) -> Decimal:
    mean = sum(Decimal(value) for value in values) / len(values)
    variance = sum((Decimal(value) - mean) ** 2 for value in values) / len(values)
    return variance.sqrt().quantize(FOUR_PLACES, rounding=ROUND_HALF_UP)


def _points_per_million(latest: AssetSnapshotValue) -> Decimal | None:
    if latest.price_tenths <= 0:
        return None
    value = Decimal(latest.season_points * 10) / latest.price_tenths
    return value.quantize(FOUR_PLACES, rounding=ROUND_HALF_UP)
