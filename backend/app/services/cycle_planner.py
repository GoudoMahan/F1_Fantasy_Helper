from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.persistence.models import (
    Event,
    ScoreBreakdownRecord,
    Season,
    SessionResult,
    SourceSnapshot,
)
from app.persistence.season_run_models import SeasonRunRecord, SeasonRunStepRecord
from app.seed.import_2026 import load_event_calendar, select_next_event
from app.services.next_event import next_unfinished_event


def due_rounds(clock: Callable[[], datetime], session: Session | None = None) -> tuple[int, ...]:
    now = clock()
    calendar = load_event_calendar()
    upcoming = (
        next_unfinished_event(session, now)
        if session is not None
        else select_next_event(calendar.events, now)
    )
    candidates = [
        event for event in calendar.events if event.race_date <= now.date() or event == upcoming
    ]
    if session is None:
        return tuple(event.round_number for event in candidates)
    complete = _completed_rounds(session, calendar.season)
    recent = _recent_checks(session, calendar.season, now)
    unfinished = _unfinished_rounds(session, calendar.season)
    return tuple(
        event.round_number
        for event in candidates
        if event.round_number not in recent
        and (
            event.round_number in unfinished
            or event.round_number not in complete
            or event.race_date >= now.date() - timedelta(days=2)
        )
    )


def _unfinished_rounds(session: Session, season: int) -> set[int]:
    rows = session.execute(
        select(
            SeasonRunStepRecord.round_number,
            SeasonRunStepRecord.season_run_id,
            SeasonRunStepRecord.status,
        )
        .join(SeasonRunRecord, SeasonRunStepRecord.season_run_id == SeasonRunRecord.id)
        .join(Season, SeasonRunRecord.season_id == Season.id)
        .where(Season.year == season)
        .order_by(SeasonRunStepRecord.season_run_id)
    ).all()
    latest = {number: run_id for number, run_id, _ in rows}
    return {
        number
        for number, run_id, status in rows
        if run_id == latest[number] and status not in ("succeeded", "skipped")
    }


def _completed_rounds(session: Session, season: int) -> set[int]:
    return set(
        session.scalars(
            select(Event.round_number)
            .join(Season)
            .join(SourceSnapshot, SourceSnapshot.event_id == Event.id)
            .join(SessionResult, SessionResult.event_id == Event.id)
            .join(ScoreBreakdownRecord, ScoreBreakdownRecord.event_id == Event.id)
            .where(
                Season.year == season,
                SourceSnapshot.snapshot_phase == "final",
                SourceSnapshot.parse_status == "complete",
                SessionResult.session_type == "race",
            )
            .distinct()
        )
    )


def _recent_checks(session: Session, season: int, now: datetime) -> set[int]:
    return set(
        session.scalars(
            select(SeasonRunStepRecord.round_number)
            .join(SeasonRunRecord, SeasonRunStepRecord.season_run_id == SeasonRunRecord.id)
            .join(Season, SeasonRunRecord.season_id == Season.id)
            .where(
                Season.year == season,
                SeasonRunStepRecord.step_name == "next_forecasts",
                SeasonRunStepRecord.status.in_(("succeeded", "skipped")),
                SeasonRunStepRecord.finished_at > now.astimezone(UTC) - timedelta(hours=2),
            )
        )
    )
