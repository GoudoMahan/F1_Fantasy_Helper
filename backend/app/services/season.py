from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy.orm import Session

from app.domain.assets import AssetKind
from app.persistence.asset_queries import AssetQueryRepository, SourceRow
from app.services.assets import SourceStatus, build_source_status


@dataclass(frozen=True, kw_only=True)
class SeasonStatus:
    season: int
    latest_round: int | None
    event_name: str | None
    driver_count: int
    constructor_count: int
    source: SourceStatus | None


@dataclass(frozen=True, kw_only=True)
class EventSummary:
    round_number: int
    event_name: str
    record_count: int
    fetched_at: datetime


@dataclass(frozen=True, kw_only=True)
class EventCollection:
    items: tuple[EventSummary, ...]
    source: SourceStatus | None


class SeasonQueryService:
    def __init__(self, session: Session, clock: Callable[[], datetime]) -> None:
        self._repository = AssetQueryRepository(session)
        self._clock = clock

    def status(self, season: int) -> SeasonStatus:
        source = self._repository.latest_source(season)
        if source is None:
            return SeasonStatus(
                season=season,
                latest_round=None,
                event_name=None,
                driver_count=0,
                constructor_count=0,
                source=None,
            )
        rows = self._repository.list_latest(source.id, None)
        return SeasonStatus(
            season=season,
            latest_round=source.round_number,
            event_name=source.event_name,
            driver_count=sum(row.kind is AssetKind.DRIVER for row in rows),
            constructor_count=sum(row.kind is AssetKind.CONSTRUCTOR for row in rows),
            source=build_source_status(source, self._clock),
        )

    def events(self, season: int) -> EventCollection:
        sources = _latest_per_round(self._repository.list_sources(season))
        items = tuple(self._event_summary(source) for source in sources)
        latest = sources[-1] if sources else None
        return EventCollection(
            items=items,
            source=build_source_status(latest, self._clock) if latest else None,
        )

    def _event_summary(self, source: SourceRow) -> EventSummary:
        count = len(self._repository.list_latest(source.id, None))
        status = build_source_status(source, self._clock)
        return EventSummary(
            round_number=source.round_number,
            event_name=source.event_name,
            record_count=count,
            fetched_at=status.fetched_at,
        )


def _latest_per_round(sources: list[SourceRow]) -> list[SourceRow]:
    latest = {source.round_number: source for source in sources}
    return [latest[round_number] for round_number in sorted(latest)]
