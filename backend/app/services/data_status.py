from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime
from enum import StrEnum
from typing import Literal

from sqlalchemy import select
from sqlalchemy.orm import Session, defer

from app.domain.assets import SnapshotPhase
from app.persistence.models import (
    Event,
    ScoreBreakdownRecord,
    Season,
    SessionResult,
    SourceSnapshot,
)
from app.seed.import_2026 import (
    CalendarEvent,
    load_event_calendar,
    select_next_event,
)


class EventLifecycle(StrEnum):
    COMPLETED = "completed"
    CURRENT = "current"
    UPCOMING = "upcoming"


@dataclass(frozen=True, kw_only=True)
class NextEventStatus:
    round_number: int
    event_name: str
    race_date: date
    lock_session: Literal["qualifying", "sprint"]
    lock_at: datetime


@dataclass(frozen=True, kw_only=True)
class EventCoverage:
    round_number: int
    event_name: str
    start_date: date
    race_date: date
    lock_session: Literal["qualifying", "sprint"]
    lock_at: datetime
    lifecycle: EventLifecycle
    can_refresh: bool
    fantasy_phase: SnapshotPhase | None
    fantasy_fetched_at: datetime | None
    latest_attempt_status: Literal["complete", "rejected"] | None
    latest_attempt_at: datetime | None
    has_race_result: bool
    has_score_breakdown: bool


@dataclass(frozen=True, kw_only=True)
class DataCoverageStatus:
    season: int
    checked_at: datetime
    next_event: NextEventStatus | None
    events: tuple[EventCoverage, ...]


@dataclass(frozen=True, kw_only=True)
class _CoverageContext:
    today: date
    next_event_round: int | None
    sources: dict[int, SourceSnapshot]
    attempts: dict[int, SourceSnapshot]
    result_rounds: set[int]
    score_rounds: set[int]


class DataStatusService:
    def __init__(self, session: Session, clock: Callable[[], datetime]) -> None:
        self._session = session
        self._clock = clock

    def status(self) -> DataCoverageStatus:
        calendar = load_event_calendar()
        checked_at = self._clock()
        next_event = select_next_event(calendar.events, checked_at)
        sources = self._latest_sources(calendar.season)
        attempts = self._latest_attempts(calendar.season)
        result_rounds = self._covered_rounds(calendar.season, SessionResult)
        score_rounds = self._covered_rounds(calendar.season, ScoreBreakdownRecord)
        context = _CoverageContext(
            today=checked_at.date(),
            next_event_round=next_event.round_number if next_event else None,
            sources=sources,
            attempts=attempts,
            result_rounds=result_rounds,
            score_rounds=score_rounds,
        )
        events = tuple(
            _coverage(event, context)
            for event in calendar.events
        )
        return DataCoverageStatus(
            season=calendar.season,
            checked_at=checked_at,
            next_event=_next_status(next_event),
            events=events,
        )

    def _latest_sources(self, season: int) -> dict[int, SourceSnapshot]:
        rows = self._session.execute(
            select(Event.round_number, SourceSnapshot)
            .options(defer(SourceSnapshot.raw_content))
            .join(SourceSnapshot, SourceSnapshot.event_id == Event.id)
            .join(Season, Event.season_id == Season.id)
            .where(Season.year == season, SourceSnapshot.parse_status == "complete")
            .order_by(SourceSnapshot.fetched_at, SourceSnapshot.id)
        ).all()
        return {round_number: source for round_number, source in rows}

    def _covered_rounds(self, season: int, record_type: type) -> set[int]:
        statement = (
            select(Event.round_number)
            .join(record_type, record_type.event_id == Event.id)
            .join(Season, Event.season_id == Season.id)
            .where(Season.year == season)
            .distinct()
        )
        if record_type is SessionResult:
            statement = statement.where(SessionResult.session_type == "race")
        return set(self._session.scalars(statement).all())

    def _latest_attempts(self, season: int) -> dict[int, SourceSnapshot]:
        rows = self._session.execute(
            select(Event.round_number, SourceSnapshot)
            .options(defer(SourceSnapshot.raw_content))
            .join(SourceSnapshot, SourceSnapshot.event_id == Event.id)
            .join(Season, Event.season_id == Season.id)
            .where(Season.year == season)
            .order_by(SourceSnapshot.fetched_at, SourceSnapshot.id)
        ).all()
        return {round_number: source for round_number, source in rows}


def _coverage(
    event: CalendarEvent,
    context: _CoverageContext,
) -> EventCoverage:
    source = context.sources.get(event.round_number)
    attempt = context.attempts.get(event.round_number)
    return EventCoverage(
        round_number=event.round_number,
        event_name=event.event_name,
        start_date=event.start_date,
        race_date=event.race_date,
        lock_session=event.lock_session,
        lock_at=event.lock_at,
        lifecycle=_lifecycle(event, context.today),
        can_refresh=(
            event.race_date <= context.today
            or event.round_number == context.next_event_round
        ),
        fantasy_phase=SnapshotPhase(source.snapshot_phase) if source else None,
        fantasy_fetched_at=_aware(source.fetched_at) if source else None,
        latest_attempt_status=attempt.parse_status if attempt else None,
        latest_attempt_at=_aware(attempt.fetched_at) if attempt else None,
        has_race_result=event.round_number in context.result_rounds,
        has_score_breakdown=event.round_number in context.score_rounds,
    )


def _lifecycle(event: CalendarEvent, today: date) -> EventLifecycle:
    if today > event.race_date:
        return EventLifecycle.COMPLETED
    if event.start_date <= today <= event.race_date:
        return EventLifecycle.CURRENT
    return EventLifecycle.UPCOMING


def _next_status(event: CalendarEvent | None) -> NextEventStatus | None:
    if event is None:
        return None
    return NextEventStatus(
        round_number=event.round_number,
        event_name=event.event_name,
        race_date=event.race_date,
        lock_session=event.lock_session,
        lock_at=event.lock_at,
    )


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)
