from dataclasses import dataclass
from datetime import UTC, datetime, time

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.assets import AssetKind
from app.forecasting.backtest import (
    BacktestCase,
    BacktestResult,
    BacktestSnapshot,
    rolling_backtest,
)
from app.forecasting.models import ForecastInput, ForecastStrategy
from app.persistence.models import AssetRecord, AssetSnapshot, Event, SourceSnapshot
from app.seed.import_2026 import CalendarEvent, load_event_calendar
from app.services.forecasting import MODEL_SEED


@dataclass(frozen=True, kw_only=True)
class BacktestReport:
    result: BacktestResult
    target_rounds: tuple[int, ...]
    latest_bias_direction: str


@dataclass(frozen=True, kw_only=True)
class _HistoryPoint:
    asset_id: int
    name: str
    kind: AssetKind
    price_tenths: int
    round_number: int
    season_points: int
    round_points: int | None
    price_change_tenths: int
    source_id: int
    fetched_at: datetime


@dataclass(frozen=True, kw_only=True)
class _CaseContext:
    target_round: int
    lock_time: datetime
    points: tuple[_HistoryPoint, ...]
    actual: int


class BacktestQueryService:
    def __init__(self, session: Session) -> None:
        self._session = session

    def run(self, strategy: ForecastStrategy) -> BacktestReport | None:
        cases: list[BacktestCase] = []
        for event in load_event_calendar().events:
            cases.extend(self._event_cases(event))
        if not cases:
            return None
        result = rolling_backtest(tuple(cases), strategy, MODEL_SEED)
        rounds = tuple(sorted({case.target_round for case in cases}))
        return BacktestReport(
            result=result,
            target_rounds=rounds,
            latest_bias_direction=_latest_bias(result, rounds[-1]),
        )

    def _event_cases(self, event: CalendarEvent) -> tuple[BacktestCase, ...]:
        lock_time = datetime.combine(event.start_date, time.min, tzinfo=UTC)
        history = self._history_before(event.round_number, lock_time)
        actuals = self._actuals(event.round_number)
        return tuple(
            _case(
                _CaseContext(
                    target_round=event.round_number,
                    lock_time=lock_time,
                    points=points,
                    actual=actual,
                )
            )
            for asset_id, actual in actuals.items()
            if (points := history.get(asset_id))
        )

    def _history_before(
        self,
        target_round: int,
        lock_time: datetime,
    ) -> dict[int, tuple[_HistoryPoint, ...]]:
        rows = self._session.execute(
            _history_statement(target_round, lock_time)
        ).all()
        latest = {
            (row[0].id, row[2].round_number): _point(row)
            for row in rows
        }
        grouped: dict[int, list[_HistoryPoint]] = {}
        for point in latest.values():
            grouped.setdefault(point.asset_id, []).append(point)
        return {
            asset_id: tuple(sorted(points, key=lambda item: item.round_number))
            for asset_id, points in grouped.items()
        }

    def _actuals(self, target_round: int) -> dict[int, int]:
        rows = self._session.execute(
            select(AssetSnapshot, SourceSnapshot)
            .join(Event, AssetSnapshot.event_id == Event.id)
            .join(SourceSnapshot, AssetSnapshot.source_snapshot_id == SourceSnapshot.id)
            .where(
                Event.round_number == target_round,
                AssetSnapshot.round_points.is_not(None),
                SourceSnapshot.snapshot_phase == "final",
            )
            .order_by(SourceSnapshot.fetched_at)
        ).all()
        return {value.asset_id: value.round_points for value, _source in rows}


def _history_statement(target_round: int, lock_time: datetime):
    return (
        select(AssetRecord, AssetSnapshot, Event, SourceSnapshot)
        .join(AssetSnapshot, AssetSnapshot.asset_id == AssetRecord.id)
        .join(Event, AssetSnapshot.event_id == Event.id)
        .join(SourceSnapshot, AssetSnapshot.source_snapshot_id == SourceSnapshot.id)
        .where(
            Event.round_number < target_round,
            SourceSnapshot.fetched_at < lock_time,
            SourceSnapshot.parse_status == "complete",
        )
        .order_by(AssetRecord.id, Event.round_number, SourceSnapshot.fetched_at)
    )


def _point(
    row: tuple[AssetRecord, AssetSnapshot, Event, SourceSnapshot],
) -> _HistoryPoint:
    asset, value, event, source = row
    return _HistoryPoint(
        asset_id=asset.id,
        name=asset.name,
        kind=AssetKind(asset.kind),
        price_tenths=value.price_tenths,
        round_number=event.round_number,
        season_points=value.season_points,
        round_points=value.round_points,
        price_change_tenths=value.round_change_tenths,
        source_id=source.id,
        fetched_at=_aware(source.fetched_at),
    )


def _case(context: _CaseContext) -> BacktestCase:
    latest = context.points[-1]
    return BacktestCase(
        target_round=context.target_round,
        target_lock_time=context.lock_time,
        asset=ForecastInput(
            asset_id=latest.asset_id,
            name=latest.name,
            kind=latest.kind,
            price_tenths=latest.price_tenths,
            round_scores=_scores(context.points),
            price_changes_tenths=tuple(
                item.price_change_tenths for item in context.points
            ),
        ),
        actual_points=context.actual,
        input_snapshots=tuple(
            BacktestSnapshot(
                snapshot_id=item.source_id,
                round_number=item.round_number,
                fetched_at=item.fetched_at,
            )
            for item in context.points
        ),
    )


def _scores(points: tuple[_HistoryPoint, ...]) -> tuple[int, ...]:
    scores: list[int] = []
    previous = 0
    for point in points:
        score = point.round_points
        scores.append(score if score is not None else point.season_points - previous)
        previous = point.season_points
    return tuple(scores)


def _latest_bias(result: BacktestResult, latest_round: int) -> str:
    errors = [item.error for item in result.predictions if item.target_round == latest_round]
    average = sum(errors) / len(errors)
    if average > 0.5:
        return "over"
    if average < -0.5:
        return "under"
    return "neutral"


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)
