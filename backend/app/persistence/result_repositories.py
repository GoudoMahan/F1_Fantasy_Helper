from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.assets import AssetKind
from app.domain.enums import SessionStatus
from app.persistence.models import AssetRecord, Event, Season, SessionResult
from app.persistence.result_models import ResultSourceSnapshot
from app.sources.official_results import OfficialResultBatch, OfficialResultEntry, ResultSession


class MissingResultAssetError(ValueError):
    """Raised when an official result cannot be linked to a Fantasy driver."""


@dataclass(frozen=True, kw_only=True)
class ResultImportSummary:
    source_snapshot_id: int
    record_count: int
    reused: bool


@dataclass(frozen=True, kw_only=True)
class _ResultTarget:
    event_id: int
    asset_id: int
    source_id: int
    session: ResultSession


class OfficialResultRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def save(self, batch: OfficialResultBatch) -> ResultImportSummary:
        event = self._event(batch)
        existing = self._existing_source(event.id, batch)
        if existing is not None:
            return ResultImportSummary(
                source_snapshot_id=existing.id,
                record_count=len(batch.entries),
                reused=True,
            )
        try:
            summary = self._store(event, batch)
            self._session.commit()
            return summary
        except Exception:
            self._session.rollback()
            raise

    def _event(self, batch: OfficialResultBatch) -> Event:
        context = batch.raw.context
        event = self._session.scalar(
            select(Event).join(Season).where(
                Season.year == context.season,
                Event.round_number == context.round_number,
            )
        )
        if event is None:
            raise MissingResultAssetError("event must exist before importing official results")
        return event

    def _existing_source(
        self, event_id: int, batch: OfficialResultBatch
    ) -> ResultSourceSnapshot | None:
        return self._session.scalar(
            select(ResultSourceSnapshot).where(
                ResultSourceSnapshot.event_id == event_id,
                ResultSourceSnapshot.session_type == batch.raw.context.session.value,
                ResultSourceSnapshot.content_hash == batch.raw.content_hash,
            )
        )

    def _store(self, event: Event, batch: OfficialResultBatch) -> ResultImportSummary:
        source = _source_record(event.id, batch)
        self._session.add(source)
        self._session.flush()
        for entry in batch.entries:
            asset = self._driver(event.season_id, entry.driver_name)
            target = _ResultTarget(
                event_id=event.id,
                asset_id=asset.id,
                source_id=source.id,
                session=batch.raw.context.session,
            )
            self._upsert_result(target, entry)
        self._session.flush()
        return ResultImportSummary(
            source_snapshot_id=source.id,
            record_count=len(batch.entries),
            reused=False,
        )

    def _driver(self, season_id: int, name: str) -> AssetRecord:
        drivers = select(AssetRecord).where(
            AssetRecord.season_id == season_id,
            AssetRecord.kind == AssetKind.DRIVER,
        )
        asset = self._session.scalar(drivers.where(AssetRecord.name == name))
        if asset is None and name == "Rafael Camara":
            asset = self._session.scalar(drivers.where(AssetRecord.name == "Rafael Câmara"))
        if asset is None:
            raise MissingResultAssetError(f"official result driver is unknown: {name}")
        return asset

    def _upsert_result(
        self,
        target: _ResultTarget,
        entry: OfficialResultEntry,
    ) -> None:
        session_type = _target_session(target.session)
        result = self._session.scalar(
            select(SessionResult).where(
                SessionResult.event_id == target.event_id,
                SessionResult.asset_id == target.asset_id,
                SessionResult.session_type == session_type,
            )
        )
        if result is None:
            result = SessionResult(
                event_id=target.event_id,
                asset_id=target.asset_id,
                session_type=session_type,
                status=SessionStatus.CLASSIFIED,
            )
            self._session.add(result)
        result.result_source_snapshot_id = target.source_id
        if target.session in (ResultSession.STARTING_GRID, ResultSession.SPRINT_GRID):
            result.grid_position = entry.finish_position
            return
        result.finish_position = entry.finish_position
        result.status = entry.status


def _source_record(event_id: int, batch: OfficialResultBatch) -> ResultSourceSnapshot:
    return ResultSourceSnapshot(
        event_id=event_id,
        session_type=batch.raw.context.session.value,
        source_url=batch.raw.context.source_url,
        fetched_at=batch.raw.fetched_at,
        content_hash=batch.raw.content_hash,
        raw_content=batch.raw.text,
        parse_status="complete",
        confidence="verified_public",
    )


def _target_session(session: ResultSession) -> str:
    sessions = {
        ResultSession.QUALIFYING: "qualifying",
        ResultSession.SPRINT_QUALIFYING: "sprint_qualifying",
        ResultSession.SPRINT: "sprint",
        ResultSession.RACE: "race",
        ResultSession.SPRINT_GRID: "sprint",
        ResultSession.STARTING_GRID: "race",
    }
    return sessions[session]
