from dataclasses import replace
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.domain.assets import DataConfidence, NormalizedBatch
from app.persistence.models import AssetSnapshot, SourceSnapshot
from app.persistence.repositories import SnapshotRepository
from app.seed.load_seed import parse_seed
from app.services.ingestion import IngestionService, IngestionStatus
from app.sources.base import (
    RawSnapshot,
    RawSnapshotMetadata,
    SourceContext,
    ValidationReport,
    validate_asset_batch,
)

SEED_PATH = Path(__file__).parents[2] / "app" / "seed" / "2026_round_11.json"
CONTEXT = SourceContext(season=2026, round_number=11, event_name="Hungarian Grand Prix")


class _FakeAdapter:
    confidence = DataConfidence.MANUAL

    def __init__(self, mode: str) -> None:
        self._mode = mode
        self._batch = parse_seed(SEED_PATH)

    def fetch(self, context: SourceContext) -> RawSnapshot:
        if self._mode == "fetch_error":
            raise RuntimeError("network unavailable")
        text = self._batch.raw_content + f"\n{self._mode}"
        metadata = RawSnapshotMetadata(
            source_url="fixture://ingestion",
            fetched_at=self._batch.fetched_at,
            context=context,
        )
        return RawSnapshot.from_text(text, metadata)

    def parse(self, raw: RawSnapshot) -> NormalizedBatch:
        if self._mode == "parse_error":
            raise ValueError("malformed payload")
        assets = self._batch.assets[:-1] if self._mode == "incomplete" else self._batch.assets
        return replace(
            self._batch,
            source_url=raw.metadata.source_url,
            raw_content=raw.text,
            assets=assets,
        )

    def validate(self, batch: NormalizedBatch) -> ValidationReport:
        return validate_asset_batch(batch)


def test_fetch_failure_leaves_existing_data_untouched(session: Session) -> None:
    # Arrange
    SnapshotRepository(session).save_validated(parse_seed(SEED_PATH))
    before = _counts(session)

    # Act
    result = IngestionService(session).refresh(_FakeAdapter("fetch_error"), CONTEXT)

    # Assert
    assert result.status is IngestionStatus.FETCH_FAILED
    assert _counts(session) == before


def test_incomplete_payload_records_raw_without_normalized_assets(session: Session) -> None:
    # Arrange
    service = IngestionService(session)

    # Act
    result = service.refresh(_FakeAdapter("incomplete"), CONTEXT)

    # Assert
    snapshot = session.scalar(select(SourceSnapshot))
    assert result.status is IngestionStatus.REJECTED
    assert result.errors == ("unexpected asset counts",)
    assert snapshot is not None and snapshot.parse_status == "rejected"
    assert snapshot.snapshot_phase == "unknown"
    assert session.scalar(select(func.count(AssetSnapshot.id))) == 0


def test_parse_error_preserves_raw_payload_for_diagnosis(session: Session) -> None:
    # Arrange and Act
    result = IngestionService(session).refresh(_FakeAdapter("parse_error"), CONTEXT)

    # Assert
    snapshot = session.scalar(select(SourceSnapshot))
    assert result.status is IngestionStatus.REJECTED
    assert result.errors == ("malformed payload",)
    assert snapshot is not None and snapshot.raw_content.endswith("parse_error")


def test_complete_refresh_is_idempotent(session: Session) -> None:
    # Arrange
    service = IngestionService(session)
    adapter = _FakeAdapter("complete")

    # Act
    first = service.refresh(adapter, CONTEXT)
    second = service.refresh(adapter, CONTEXT)

    # Assert
    assert first.status is IngestionStatus.IMPORTED
    assert second.status is IngestionStatus.REUSED
    assert first.snapshot_id == second.snapshot_id
    assert session.scalar(select(func.count(AssetSnapshot.id))) == 33


def _counts(session: Session) -> tuple[int, int]:
    sources = session.scalar(select(func.count(SourceSnapshot.id))) or 0
    assets = session.scalar(select(func.count(AssetSnapshot.id))) or 0
    return sources, assets
