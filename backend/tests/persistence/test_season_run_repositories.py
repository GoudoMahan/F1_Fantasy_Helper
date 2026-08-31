from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.persistence.models import Season
from app.persistence.season_run_models import SeasonLeaseRecord, SeasonRunRecord
from app.persistence.season_run_repositories import (
    SeasonLeaseRepository,
    SeasonRunCreate,
    SeasonRunRepository,
    SeasonRunUpdate,
    SeasonStepCreate,
    SeasonStepUpdate,
)


def test_acquire_lease_with_expired_lease_transfers_ownership(session: Session) -> None:
    # Arrange
    session.add(Season(year=2026))
    session.commit()
    leases = SeasonLeaseRepository(session)
    now = datetime(2026, 8, 30, tzinfo=UTC)
    assert leases.acquire(2026, "worker-a", now, timedelta(minutes=5)) is True

    # Act
    acquired = leases.acquire(2026, "worker-b", now + timedelta(minutes=6), timedelta(minutes=5))

    # Assert
    assert acquired is True
    lease = session.scalar(select(SeasonLeaseRecord))
    assert lease is not None
    assert lease.owner_id == "worker-b"


def test_run_repository_records_step_status_and_retry_metadata(session: Session) -> None:
    # Arrange
    session.add(Season(year=2026))
    session.commit()
    runs = SeasonRunRepository(session)
    started = datetime(2026, 8, 30, tzinfo=UTC)

    # Act
    run = runs.create_run(SeasonRunCreate(
        season=2026,
        round_number=15,
        status="running",
        trigger="scheduled",
        started_at=started,
        input_fingerprint="a" * 64,
    ))
    step = runs.create_step(
        SeasonStepCreate(
            run_id=run.id,
            round_number=15,
            name="refresh-results",
            status="running",
            started_at=started,
        )
    )
    runs.update_step(
        SeasonStepUpdate(
            step_id=step.id,
            status="failed",
            error="source unavailable",
            error_kind="upstream",
            retry_count=1,
            next_retry_at=started + timedelta(minutes=10),
            finished_at=started,
        )
    )
    runs.update_run(SeasonRunUpdate(
        run_id=run.id,
        status="retrying",
        error="source unavailable",
        retry_count=1,
        next_retry_at=started + timedelta(minutes=10),
    ))

    # Assert
    stored = session.get(SeasonRunRecord, run.id)
    assert stored is not None
    assert stored.retry_count == 1
    assert stored.next_retry_at is not None
    assert stored.next_retry_at.replace(tzinfo=UTC) == started + timedelta(minutes=10)
    assert stored.steps[0].status == "failed"
    assert stored.steps[0].error == "source unavailable"
    assert stored.steps[0].round_number == 15
    assert stored.steps[0].error_kind == "upstream"
    assert stored.steps[0].retry_count == 1
