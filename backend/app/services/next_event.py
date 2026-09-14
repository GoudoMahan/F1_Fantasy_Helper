from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.persistence.models import Event, Season, SourceSnapshot
from app.seed.import_2026 import CalendarEvent, load_event_calendar


def next_unfinished_event(session: Session, as_of: datetime) -> CalendarEvent | None:
    calendar = load_event_calendar()
    completed = set(
        session.scalars(
            select(Event.round_number)
            .join(Season)
            .join(SourceSnapshot, SourceSnapshot.event_id == Event.id)
            .where(
                Season.year == calendar.season,
                SourceSnapshot.snapshot_phase == "final",
                SourceSnapshot.parse_status == "complete",
            )
            .distinct()
        )
    )
    candidates = (
        event
        for event in calendar.events
        if event.round_number not in completed and event.lock_at > as_of
    )
    return min(candidates, key=lambda event: event.lock_at, default=None)
