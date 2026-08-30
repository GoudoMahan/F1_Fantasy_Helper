from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.domain.assets import DataConfidence, SnapshotPhase
from app.persistence.models import AssetSnapshot, SessionResult
from app.seed.load_seed import parse_seed
from app.services.official_round_refresh import (
    OfficialRefreshAdapters,
    OfficialRoundRefreshService,
)
from app.sources.base import (
    RawSnapshot,
    RawSnapshotMetadata,
    SourceContext,
    ValidationReport,
    validate_asset_batch,
)
from app.sources.official_results import OfficialResultsAdapter, ResultContext

SEED_PATH = Path(__file__).parents[2] / "app" / "seed" / "2026_round_11.json"


def test_upcoming_round_refresh_updates_fantasy_without_requesting_results(
    session: Session,
) -> None:
    # Arrange
    adapters = OfficialRefreshAdapters(
        fantasy=_FixtureFantasyAdapter(),
        results=_UnexpectedResultsAdapter(),
    )
    service = OfficialRoundRefreshService(
        session,
        lambda: datetime(2026, 8, 30, 12, tzinfo=UTC),
        adapters,
    )

    # Act
    result = service.refresh(13)

    # Assert
    assert result.round_number == 13
    assert result.fantasy_status == "imported"
    assert result.result_session_count == 0
    assert result.score_row_count == 0
    assert result.errors == ()
    assert session.scalar(select(func.count(AssetSnapshot.id))) == 33
    assert session.scalar(select(func.count(SessionResult.id))) == 0


class _FixtureFantasyAdapter:
    confidence = DataConfidence.VERIFIED_PUBLIC

    def __init__(self) -> None:
        self._batch = parse_seed(SEED_PATH)

    def fetch(self, context: SourceContext) -> RawSnapshot:
        metadata = RawSnapshotMetadata(
            source_url=f"fixture://fantasy/{context.round_number}",
            fetched_at=datetime(2026, 8, 30, tzinfo=UTC),
            context=context,
        )
        return RawSnapshot.from_text(self._batch.raw_content + "\nround-13", metadata)

    def parse(self, raw: RawSnapshot):
        context = raw.metadata.context
        assets = tuple(replace(asset, round_points=0) for asset in self._batch.assets)
        return replace(
            self._batch,
            season=context.season,
            round_number=context.round_number,
            event_name=context.event_name,
            source_url=raw.metadata.source_url,
            fetched_at=raw.metadata.fetched_at,
            raw_content=raw.text,
            assets=assets,
            snapshot_phase=SnapshotPhase.PRE_EVENT,
        )

    def validate(self, batch) -> ValidationReport:
        return validate_asset_batch(batch)


class _UnexpectedResultsAdapter(OfficialResultsAdapter):
    def fetch(self, context: ResultContext):
        raise AssertionError(f"results should not be fetched for {context.event_name}")
