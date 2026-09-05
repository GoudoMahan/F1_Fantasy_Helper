import json
from dataclasses import replace
from datetime import datetime
from decimal import Decimal

import httpx
from sqlalchemy.orm import Session

from app.domain.assets import SnapshotPhase
from app.persistence.repositories import SnapshotRepository
from app.seed.import_2026 import load_event_calendar
from app.services.official_results import IncompleteOfficialResultsError
from app.sources.base import SourceContext
from app.sources.fantasy_public import FantasyPublicAdapter


def refresh_cycle_fantasy(
    session: Session, number: int, context: tuple[FantasyPublicAdapter, datetime]
) -> bool:
    adapter, now = context
    calendar = load_event_calendar()
    event = next(item for item in calendar.events if item.round_number == number)
    source = SourceContext(season=calendar.season, round_number=number, event_name=event.event_name)
    try:
        raw = adapter.fetch(source)
    except httpx.HTTPStatusError as error:
        if error.response.status_code == 404:
            raise IncompleteOfficialResultsError("Fantasy feed not published") from error
        raise
    batch = adapter.parse(raw)
    report = adapter.validate(batch)
    if not report.is_complete:
        raise ValueError("Fantasy feed validation failed")
    published = race_points_published(raw.text)
    if now.date() > event.race_date and not published:
        raise IncompleteOfficialResultsError("Fantasy race points not published")
    phase = (
        SnapshotPhase.FINAL
        if published and now.date() >= event.race_date
        else SnapshotPhase.PRE_EVENT
    )
    return (
        not SnapshotRepository(session).save_validated(replace(batch, snapshot_phase=phase)).reused
    )


def race_points_published(raw: str) -> bool:
    values = json.loads(raw)["Data"]["Value"]
    active = [value for value in values if value.get("IsActive") == "1"]
    if not active or any(value.get("RacePoints") in (None, "") for value in active):
        return False
    for value in active:
        if not Decimal(str(value["RacePoints"])).is_finite():
            raise ValueError("invalid race points")
    return True
