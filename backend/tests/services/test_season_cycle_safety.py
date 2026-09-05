from dataclasses import replace
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.persistence.models import Season
from app.persistence.season_run_models import SeasonLeaseRecord, SeasonRunStepRecord
from app.persistence.season_run_repositories import SeasonLeaseRepository
from app.services.season_cycle import SeasonCycleService
from app.services.season_cycle_policy import CycleOperations
from app.services.season_lease_heartbeat import LeaseLostError


def _complete(_: int) -> None:
    pass


def _operations() -> CycleOperations:
    return CycleOperations(**{name: _complete for name in CycleOperations.__annotations__})


def _service(session: Session, **overrides) -> SeasonCycleService:
    session.add(Season(year=2026))
    session.commit()
    options = dict(
        session=session,
        clock=lambda: datetime(2026, 9, 5, tzinfo=UTC),
        planner=lambda: (13,),
        operations=_operations(),
        sleeper=lambda _: None,
        notifier=lambda _: None,
    )
    return SeasonCycleService(**(options | overrides))


def test_planner_failure_records_safe_error_and_releases_lease(session: Session) -> None:
    def broken_plan():
        raise RuntimeError("secret-token=/private/path")

    service = _service(session, planner=broken_plan)
    run = service.start(2026, "scheduled")

    assert run.status == "failed"
    assert "secret-token" not in (run.error or "")
    assert session.scalar(select(SeasonLeaseRecord)) is None


def test_network_backoff_keeps_lease_through_longest_wait(session: Session) -> None:
    now = [datetime(2026, 9, 5, tzinfo=UTC)]
    competing_acquisitions = []

    def unavailable(_: int):
        raise httpx.ConnectError("offline")

    def sleep(minutes: int):
        now[0] += timedelta(minutes=minutes)
        competing_acquisitions.append(
            SeasonLeaseRepository(session).acquire(
                2026, "competitor", now[0], timedelta(minutes=10)
            )
        )

    service = _service(
        session,
        clock=lambda: now[0],
        sleeper=sleep,
        operations=replace(_operations(), fantasy_snapshot=unavailable),
    )
    run = service.start(2026, "scheduled")

    assert run.status == "failed"
    assert competing_acquisitions == [False, False, False]
    assert run.retry_count == 3


def test_notifier_failure_does_not_strand_run_or_lease(session: Session) -> None:
    def fail(_: int):
        raise ValueError("invalid source")

    def broken_notice(_: str):
        raise OSError("no desktop session")

    service = _service(
        session, operations=replace(_operations(), fantasy_snapshot=fail), notifier=broken_notice
    )
    run = service.start(2026, "manual")

    assert run.status == "failed"
    assert run.retry_count == 0
    assert session.scalar(select(SeasonLeaseRecord)) is None


def test_empty_scan_is_skipped(session: Session) -> None:
    service = _service(session, planner=lambda: ())
    assert service.start(2026, "scheduled").status == "skipped"


def test_entire_round_plan_is_durable_before_first_operation(session: Session) -> None:
    observed = []

    def inspect_plan(_: int):
        observed.append(set(session.scalars(select(SeasonRunStepRecord.round_number))))

    service = _service(
        session,
        planner=lambda: (12, 13),
        operations=replace(_operations(), fantasy_snapshot=inspect_plan),
    )
    service.start(2026, "manual")

    assert observed == [{12, 13}, {12, 13}]


def test_cycle_rejects_business_write_after_lease_takeover(session: Session) -> None:
    now = [datetime(2026, 9, 5, tzinfo=UTC)]

    def stale_write(_: int):
        from sqlalchemy.orm import sessionmaker

        now[0] += timedelta(minutes=11)
        with sessionmaker(bind=session.get_bind())() as competitor:
            assert SeasonLeaseRepository(competitor).acquire(
                2026, "new-owner", now[0], timedelta(minutes=10)
            )
        session.add(Season(year=2027))
        session.commit()

    service = _service(
        session,
        clock=lambda: now[0],
        operations=replace(_operations(), fantasy_snapshot=stale_write),
    )
    with pytest.raises(LeaseLostError):
        service.start(2026, "manual")
    assert session.scalar(select(Season).where(Season.year == 2027)) is None
    assert session.scalar(select(SeasonLeaseRecord.owner_id)) == "new-owner"
    assert not session.scalar(
        select(SeasonRunStepRecord.id).where(SeasonRunStepRecord.status == "succeeded")
    )


def test_stale_worker_cannot_record_operation_error_after_takeover(session: Session) -> None:
    now = [datetime(2026, 9, 5, tzinfo=UTC)]

    def stale_error(_: int):
        from sqlalchemy.orm import sessionmaker

        now[0] += timedelta(minutes=11)
        with sessionmaker(bind=session.get_bind())() as competitor:
            assert SeasonLeaseRepository(competitor).acquire(
                2026, "new-owner", now[0], timedelta(minutes=10)
            )
        raise ValueError("old operation failed")

    service = _service(
        session,
        clock=lambda: now[0],
        operations=replace(_operations(), fantasy_snapshot=stale_error),
    )

    with pytest.raises(LeaseLostError):
        service.start(2026, "manual")

    step = session.scalar(
        select(SeasonRunStepRecord).where(SeasonRunStepRecord.step_name == "fantasy_snapshot")
    )
    assert step is not None and step.status == "running"
    assert step.error is None
