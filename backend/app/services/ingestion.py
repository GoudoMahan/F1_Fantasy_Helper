from dataclasses import dataclass
from enum import StrEnum

from sqlalchemy.orm import Session

from app.domain.assets import RejectedSourceSnapshot
from app.persistence.rejected_snapshots import RejectedSnapshotRepository
from app.persistence.repositories import SnapshotRepository
from app.sources.base import RawSnapshot, SourceAdapter, SourceContext


class IngestionStatus(StrEnum):
    IMPORTED = "imported"
    REUSED = "reused"
    REJECTED = "rejected"
    FETCH_FAILED = "fetch_failed"


@dataclass(frozen=True, kw_only=True)
class IngestionResult:
    status: IngestionStatus
    snapshot_id: int | None
    record_count: int
    errors: tuple[str, ...] = ()


class IngestionService:
    def __init__(self, session: Session) -> None:
        self._snapshots = SnapshotRepository(session)
        self._rejected = RejectedSnapshotRepository(session)

    def refresh(self, adapter: SourceAdapter, context: SourceContext) -> IngestionResult:
        try:
            raw = adapter.fetch(context)
        except Exception as error:
            return _failure(IngestionStatus.FETCH_FAILED, error)
        try:
            batch = adapter.parse(raw)
        except Exception as error:
            return self._reject_raw(adapter, raw, (str(error),))
        report = adapter.validate(batch)
        if not report.is_complete:
            return self._reject_raw(adapter, raw, report.errors)
        summary = self._snapshots.save_validated(batch)
        status = IngestionStatus.REUSED if summary.reused else IngestionStatus.IMPORTED
        return IngestionResult(
            status=status,
            snapshot_id=summary.snapshot_id,
            record_count=summary.record_count,
        )

    def _reject_raw(
        self,
        adapter: SourceAdapter,
        raw: RawSnapshot,
        errors: tuple[str, ...],
    ) -> IngestionResult:
        context = raw.metadata.context
        rejected = RejectedSourceSnapshot(
            season=context.season,
            round_number=context.round_number,
            event_name=context.event_name,
            source_url=raw.metadata.source_url,
            fetched_at=raw.metadata.fetched_at,
            timestamp_precision="instant",
            confidence=adapter.confidence,
            raw_content=raw.text,
            snapshot_phase=context.snapshot_phase,
        )
        summary = self._rejected.save(rejected)
        return IngestionResult(
            status=IngestionStatus.REJECTED,
            snapshot_id=summary.snapshot_id,
            record_count=0,
            errors=errors,
        )


def _failure(status: IngestionStatus, error: Exception) -> IngestionResult:
    return IngestionResult(
        status=status,
        snapshot_id=None,
        record_count=0,
        errors=(str(error),),
    )
