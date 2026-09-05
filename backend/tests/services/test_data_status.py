from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy.orm import Session

from app.domain.assets import DataConfidence, RejectedSourceSnapshot
from app.persistence.rejected_snapshots import RejectedSnapshotRepository
from app.persistence.repositories import SnapshotRepository
from app.seed.load_seed import parse_seed
from app.services.data_status import DataStatusService

SEED_PATH = Path(__file__).parents[2] / "app" / "seed" / "2026_round_11.json"


def test_data_status_reports_rejected_attempt_without_hiding_valid_snapshot(
    session: Session,
) -> None:
    # Arrange
    valid = parse_seed(SEED_PATH)
    SnapshotRepository(session).save_validated(valid)
    RejectedSnapshotRepository(session).save(
        RejectedSourceSnapshot(
            season=2026,
            round_number=11,
            event_name="Hungarian Grand Prix",
            source_url="https://fantasy.formula1.com/feeds/drivers/11_en.json",
            fetched_at=datetime(2026, 8, 29, 10, tzinfo=UTC),
            timestamp_precision="instant",
            confidence=DataConfidence.VERIFIED_PUBLIC,
            raw_content="upstream-schema-drift",
            snapshot_phase=valid.snapshot_phase,
        )
    )

    # Act
    status = DataStatusService(
        session, lambda: datetime(2026, 8, 30, 12, tzinfo=UTC)
    ).status()
    event = status.events[10]

    # Assert
    assert event.fantasy_phase == valid.snapshot_phase
    assert event.latest_attempt_status == "rejected"
    assert event.latest_attempt_at == datetime(2026, 8, 29, 10, tzinfo=UTC)
