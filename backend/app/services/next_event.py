from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.persistence.models import Event, Season, SourceSnapshot
from app.seed.import_2026 import CalendarEvent, load_event_calendar, select_next_event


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
    return select_next_event(
        tuple(event for event in calendar.events if event.round_number not in completed), as_of
    )
