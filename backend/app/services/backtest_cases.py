from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, defer

from app.domain.assets import AssetKind
from app.forecasting.backtest import BacktestCase, BacktestSnapshot
from app.forecasting.models import ForecastInput
from app.persistence.models import AssetRecord, AssetSnapshot, Event, SourceSnapshot
from app.seed.import_2026 import CalendarEvent, load_event_calendar


@dataclass(frozen=True, kw_only=True)
class HistoryPoint:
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


class BacktestCaseBuilder:
    def __init__(self, session: Session) -> None:
        self._session = session

    def build(self) -> tuple[BacktestCase, ...]:
        return tuple(
            case for event in load_event_calendar().events for case in self._event_cases(event)
        )

    def _event_cases(self, event: CalendarEvent) -> tuple[BacktestCase, ...]:
        lock_time = event.lock_at
        history = self._history_before(event.round_number, lock_time)
        actuals = self._actuals(event.round_number)
        return tuple(
            _case(event.round_number, lock_time, points, actual)
            for asset_id, actual in actuals.items()
            if (points := history.get(asset_id))
            and points[-1].round_number == event.round_number - 1
        )

    def _history_before(
        self, target_round: int, lock_time: datetime
    ) -> dict[int, tuple[HistoryPoint, ...]]:
        rows = self._session.execute(_history_statement(target_round, lock_time)).all()
        latest = {(row[0].id, row[2].round_number): _point(row) for row in rows}
        grouped: dict[int, list[HistoryPoint]] = {}
        for point in latest.values():
            grouped.setdefault(point.asset_id, []).append(point)
        return {
            asset_id: tuple(sorted(points, key=lambda item: item.round_number))
            for asset_id, points in grouped.items()
        }

    def _actuals(self, target_round: int) -> dict[int, tuple[int, int]]:
        rows = self._session.execute(
            select(
                AssetSnapshot.asset_id,
                AssetSnapshot.round_points,
                AssetSnapshot.round_change_tenths,
            )
            .select_from(AssetSnapshot)
            .join(Event, AssetSnapshot.event_id == Event.id)
            .join(SourceSnapshot, AssetSnapshot.source_snapshot_id == SourceSnapshot.id)
            .where(
                Event.round_number == target_round,
                SourceSnapshot.parse_status == "complete",
                AssetSnapshot.round_points.is_not(None),
                SourceSnapshot.snapshot_phase == "final",
            )
            .order_by(SourceSnapshot.fetched_at, SourceSnapshot.id)
        ).all()
        return {asset_id: (points, change) for asset_id, points, change in rows}


def _history_statement(target_round: int, lock_time: datetime):
    return (
        select(AssetRecord, AssetSnapshot, Event, SourceSnapshot)
        .options(defer(SourceSnapshot.raw_content))
        .join(AssetSnapshot, AssetSnapshot.asset_id == AssetRecord.id)
        .join(Event, AssetSnapshot.event_id == Event.id)
        .join(SourceSnapshot, AssetSnapshot.source_snapshot_id == SourceSnapshot.id)
        .where(
            Event.round_number < target_round,
            SourceSnapshot.snapshot_phase == "final",
            AssetSnapshot.round_points.is_not(None),
            SourceSnapshot.fetched_at < lock_time,
            SourceSnapshot.parse_status == "complete",
        )
        .order_by(AssetRecord.id, Event.round_number, SourceSnapshot.fetched_at, SourceSnapshot.id)
    )


def _point(row: tuple[AssetRecord, AssetSnapshot, Event, SourceSnapshot]) -> HistoryPoint:
    asset, value, event, source = row
    return HistoryPoint(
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


def _case(
    target_round: int,
    lock_time: datetime,
    points: tuple[HistoryPoint, ...],
    actual: tuple[int, int],
) -> BacktestCase:
    latest = points[-1]
    return BacktestCase(
        target_round=target_round,
        target_lock_time=lock_time,
        asset=ForecastInput(
            asset_id=latest.asset_id,
            name=latest.name,
            kind=latest.kind,
            price_tenths=latest.price_tenths,
            round_scores=_scores(points),
            price_changes_tenths=tuple(item.price_change_tenths for item in points),
        ),
        actual_points=actual[0],
        actual_price_change_tenths=actual[1],
        input_snapshots=tuple(
            BacktestSnapshot(
                snapshot_id=item.source_id,
                round_number=item.round_number,
                fetched_at=item.fetched_at,
            )
            for item in points
        ),
    )


def _scores(points: tuple[HistoryPoint, ...]) -> tuple[int, ...]:
    scores: list[int] = []
    previous = 0
    for point in points:
        score = point.round_points
        scores.append(score if score is not None else point.season_points - previous)
        previous = point.season_points
    return tuple(scores)


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)
