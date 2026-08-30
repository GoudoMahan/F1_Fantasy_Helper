from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from statistics import fmean

from sqlalchemy.orm import Session

from app.forecasting.baseline import forecast_asset
from app.forecasting.models import (
    AssetForecast,
    ForecastInput,
    ForecastStrategy,
    PriceDirectionForecast,
)
from app.forecasting.pricing import predict_price_direction
from app.persistence.asset_queries import AssetQueryRepository, AssetValueRow
from app.seed.import_2026 import CalendarEvent, load_event_calendar, select_next_event
from app.services.assets import SourceStatus, build_source_status

MODEL_VERSION = "baseline-2026.1"
MODEL_SEED = 2026


@dataclass(frozen=True, kw_only=True)
class ForecastView:
    forecast: AssetForecast
    price_direction: PriceDirectionForecast


@dataclass(frozen=True, kw_only=True)
class ForecastCollection:
    target_round: int
    event_name: str
    generated_at: datetime
    model_version: str
    seed: int
    strategy: ForecastStrategy
    drivers: tuple[ForecastView, ...]
    constructors: tuple[ForecastView, ...]
    source: SourceStatus


class ForecastQueryService:
    def __init__(self, session: Session, clock: Callable[[], datetime]) -> None:
        self._repository = AssetQueryRepository(session)
        self._clock = clock

    def next_forecast(self, strategy: ForecastStrategy) -> ForecastCollection | None:
        target = _next_event(self._clock())
        source = self._repository.latest_source(2026)
        if target is None or source is None:
            return None
        rows = self._repository.list_latest(source.id, None)
        forecasts = tuple(self._forecast_row(row, target, strategy) for row in rows)
        drivers = tuple(
            sorted((item for item in forecasts if item.forecast.kind == "driver"), key=_rank)
        )
        constructors = tuple(
            sorted((item for item in forecasts if item.forecast.kind == "constructor"), key=_rank)
        )
        return ForecastCollection(
            target_round=target.round_number,
            event_name=target.event_name,
            generated_at=self._clock(),
            model_version=MODEL_VERSION,
            seed=MODEL_SEED,
            strategy=strategy,
            drivers=drivers,
            constructors=constructors,
            source=build_source_status(source, self._clock),
        )

    def _forecast_row(
        self,
        row: AssetValueRow,
        target: CalendarEvent,
        strategy: ForecastStrategy,
    ) -> ForecastView:
        history = _latest_per_round(self._repository.history(row.asset_id))
        completed = [item for item in history if item.round_number < target.round_number]
        scores = _round_scores(completed)
        price_changes = tuple(item.round_change_tenths for item in history)
        model_input = ForecastInput(
            asset_id=row.asset_id,
            name=row.name,
            kind=row.kind,
            price_tenths=row.price_tenths,
            round_scores=scores,
            price_changes_tenths=price_changes,
        )
        forecast = forecast_asset(model_input, strategy, MODEL_SEED)
        return ForecastView(
            forecast=forecast,
            price_direction=predict_price_direction(price_changes, _momentum(scores)),
        )


def _next_event(as_of: datetime) -> CalendarEvent | None:
    return select_next_event(load_event_calendar().events, as_of)


def _latest_per_round(rows: list[AssetValueRow]) -> list[AssetValueRow]:
    latest = {row.round_number: row for row in rows}
    return [latest[round_number] for round_number in sorted(latest)]


def _round_scores(rows: list[AssetValueRow]) -> tuple[int, ...]:
    scores: list[int] = []
    previous = 0
    for row in rows:
        scores.append(row.season_points - previous)
        previous = row.season_points
    return tuple(scores)


def _momentum(scores: tuple[int, ...]) -> float:
    if not scores:
        return 0.0
    return fmean(scores[-3:]) - fmean(scores)


def _rank(item: ForecastView) -> float:
    return -item.forecast.expected
