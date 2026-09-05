from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.persistence.models import Season
from app.persistence.season_run_models import SeasonLeaseRecord
from app.persistence.season_run_repositories import (
    SeasonLeaseRepository,
    SeasonRunCreate,
    SeasonRunRepository,
)
from app.services.season_lease_heartbeat import LeaseHeartbeat, LeaseIdentity, LeaseLostError


def test_heartbeat_renewal_prevents_expired_lease_takeover(session: Session) -> None:
    # Arrange
    session.add(Season(year=2026))
    session.commit()
    now = [datetime(2026, 9, 5, tzinfo=UTC)]
    identity = LeaseIdentity(season=2026, owner_id="worker-a", duration=timedelta(minutes=10))
    leases = SeasonLeaseRepository(session)
    assert leases.acquire(2026, "worker-a", now[0], identity.duration)
    heartbeat = LeaseHeartbeat(session, identity, lambda: now[0])

    # Act
    now[0] += timedelta(minutes=9)
    renewed = heartbeat.renew()
    now[0] += timedelta(minutes=2)
    acquired = leases.acquire(2026, "worker-b", now[0], timedelta(minutes=10))

    # Assert
    assert renewed is True
    assert acquired is False


def test_fencing_rejects_business_commit_after_lease_is_taken_over(session: Session) -> None:
    # Arrange
    session.add(Season(year=2026))
    session.commit()
    now = [datetime(2026, 9, 5, tzinfo=UTC)]
    identity = LeaseIdentity(season=2026, owner_id="worker-a", duration=timedelta(minutes=10))
    leases = SeasonLeaseRepository(session)
    assert leases.acquire(2026, "worker-a", now[0], identity.duration)
    heartbeat = LeaseHeartbeat(session, identity, lambda: now[0])
    heartbeat.start()
    now[0] += timedelta(minutes=11)
    with sessionmaker(bind=session.get_bind())() as competitor:
        assert SeasonLeaseRepository(competitor).acquire(
            2026, "worker-b", now[0], timedelta(minutes=10)
        )

    # Act / Assert
    with pytest.raises(LeaseLostError):
        SeasonRunRepository(session).create_run(
            SeasonRunCreate(
                season=2026,
                round_number=None,
                status="running",
                trigger="scheduled",
                started_at=now[0],
                input_fingerprint="a" * 64,
            )
        )
    heartbeat.stop()

    # The rejected commit did not create a stale writer's run.
    assert session.scalar(select(SeasonLeaseRecord.owner_id)) == "worker-b"
