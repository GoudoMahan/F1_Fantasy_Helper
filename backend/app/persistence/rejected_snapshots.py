from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.assets import RejectedSourceSnapshot, SnapshotSummary
from app.persistence.models import Event, Season, SourceSnapshot


class RejectedSnapshotRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def save(self, rejected: RejectedSourceSnapshot) -> SnapshotSummary:
        existing = self._session.scalar(
            select(SourceSnapshot)
            .join(Event)
            .join(Season)
            .where(
                Season.year == rejected.season,
                Event.round_number == rejected.round_number,
                SourceSnapshot.snapshot_phase == rejected.snapshot_phase,
                SourceSnapshot.content_hash == rejected.content_hash,
            )
        )
        if existing is not None:
            return SnapshotSummary(snapshot_id=existing.id, record_count=0, reused=True)
        try:
            summary = self._store(rejected)
            self._session.commit()
            return summary
        except Exception:
            self._session.rollback()
            raise

    def _store(self, rejected: RejectedSourceSnapshot) -> SnapshotSummary:
        season = _get_or_create_season(self._session, rejected.season)
        event = _get_or_create_event(self._session, season, rejected)
        source = SourceSnapshot(
            season_id=season.id,
            event_id=event.id,
            source_url=rejected.source_url,
            fetched_at=rejected.fetched_at,
            timestamp_precision=rejected.timestamp_precision,
            content_hash=rejected.content_hash,
            raw_content=rejected.raw_content,
            parse_status="rejected",
            confidence=rejected.confidence.value,
            snapshot_phase=rejected.snapshot_phase.value,
        )
        self._session.add(source)
        self._session.flush()
        return SnapshotSummary(snapshot_id=source.id, record_count=0, reused=False)


def _get_or_create_season(session: Session, year: int) -> Season:
    season = session.scalar(select(Season).where(Season.year == year))
    if season is None:
        season = Season(year=year)
        session.add(season)
        session.flush()
    return season


def _get_or_create_event(
    session: Session,
    season: Season,
    rejected: RejectedSourceSnapshot,
) -> Event:
    event = session.scalar(
        select(Event).where(
            Event.season_id == season.id,
            Event.round_number == rejected.round_number,
        )
    )
    if event is None:
        event = Event(
            season_id=season.id,
            round_number=rejected.round_number,
            name=rejected.event_name,
        )
        session.add(event)
        session.flush()
    return event
