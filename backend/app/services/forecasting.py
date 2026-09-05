from collections import defaultdict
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
from app.seed.import_2026 import (
    CalendarEvent,
    FantasyLockSession,
    load_event_calendar,
    select_next_event,
)
from app.services.assets import SourceStatus, build_source_status
from app.services.next_event import next_unfinished_event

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
    lock_session: FantasyLockSession
    lock_at: datetime
    is_locked: bool
    generated_at: datetime
    model_version: str
    seed: int
    strategy: ForecastStrategy
    input_snapshot_ids: tuple[int, ...]
    drivers: tuple[ForecastView, ...]
    constructors: tuple[ForecastView, ...]
    source: SourceStatus


class ForecastQueryService:
    def __init__(self, session: Session, clock: Callable[[], datetime]) -> None:
        self._repository = AssetQueryRepository(session)
        self._clock = clock
        self._session = session

    def next_forecast(self, strategy: ForecastStrategy) -> ForecastCollection | None:
        generated_at = self._clock()
        target = next_unfinished_event(self._session, generated_at)
        source = self._repository.latest_source(2026)
        if target is None or source is None:
            return None
        rows = self._repository.list_latest(source.id, None)
        histories = _group_history(
            self._repository.history_for_assets(tuple(row.asset_id for row in rows))
        )
        context = _ForecastContext(target=target, strategy=strategy, histories=histories)
        forecasts = tuple(self._forecast_row(row, context) for row in rows)
        drivers = tuple(
            sorted((item for item in forecasts if item.forecast.kind == "driver"), key=_rank)
        )
        constructors = tuple(
            sorted((item for item in forecasts if item.forecast.kind == "constructor"), key=_rank)
        )
        return ForecastCollection(
            target_round=target.round_number,
            event_name=target.event_name,
            lock_session=target.lock_session,
            lock_at=target.lock_at,
            is_locked=generated_at >= target.lock_at,
            generated_at=generated_at,
            model_version=MODEL_VERSION,
            seed=MODEL_SEED,
            strategy=strategy,
            input_snapshot_ids=_input_ids(source.id, histories, target.round_number),
            drivers=drivers,
            constructors=constructors,
            source=build_source_status(source, self._clock),
        )

    def _forecast_row(
        self,
        row: AssetValueRow,
        context: "_ForecastContext",
    ) -> ForecastView:
        history = _latest_per_round(context.histories.get(row.asset_id, []))
        completed = [item for item in history if item.round_number < context.target.round_number]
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
        forecast = forecast_asset(model_input, context.strategy, MODEL_SEED)
        return ForecastView(
            forecast=forecast,
            price_direction=predict_price_direction(price_changes, _momentum(scores)),
        )


def _next_event(as_of: datetime) -> CalendarEvent | None:
    return select_next_event(load_event_calendar().events, as_of)


@dataclass(frozen=True, kw_only=True)
class _ForecastContext:
    target: CalendarEvent
    strategy: ForecastStrategy
    histories: dict[int, list[AssetValueRow]]


def _group_history(rows: list[AssetValueRow]) -> dict[int, list[AssetValueRow]]:
    grouped: dict[int, list[AssetValueRow]] = defaultdict(list)
    for row in rows:
        grouped[row.asset_id].append(row)
    return grouped


def _input_ids(
    current_source_id: int,
    histories: dict[int, list[AssetValueRow]],
    target_round: int,
) -> tuple[int, ...]:
    rows = (row for history in histories.values() for row in _latest_per_round(history))
    ids = {row.source.id for row in rows if row.round_number <= target_round}
    ids.add(current_source_id)
    return tuple(sorted(ids))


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
