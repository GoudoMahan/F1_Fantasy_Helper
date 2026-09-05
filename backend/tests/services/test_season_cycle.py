from datetime import UTC, datetime

import pytest
from sqlalchemy.orm import Session

from app.persistence.models import Season
from app.services.official_results import IncompleteOfficialResultsError
from app.services.season_cycle import (
    CycleOperations,
    SeasonCycleConflict,
    SeasonCycleService,
)


def test_run_due_rounds_records_six_succeeded_steps_per_round(session: Session) -> None:
    # Arrange
    session.add(Season(year=2026))
    session.commit()
    calls: list[tuple[str, int]] = []
    service = _service(session, calls, planner=lambda: (4, 5))

    # Act
    run = service.start(season=2026, trigger="manual")

    # Assert
    assert run.status == "succeeded"
    assert {(step.round_number, step.step_name) for step in run.steps} == {
        (round_number, name)
        for round_number in (4, 5)
        for name in (
            "fantasy_snapshot",
            "official_results",
            "score_breakdown",
            "forecast_review",
            "backtest_cache",
            "next_forecasts",
        )
    }
    assert len(calls) == 12


def test_start_when_another_worker_holds_lease_raises_conflict(session: Session) -> None:
    # Arrange
    session.add(Season(year=2026))
    session.commit()
    calls: list[tuple[str, int]] = []
    first = _service(session, calls, owner="worker-a")
    second = _service(session, calls, owner="worker-b")
    first._leases.acquire(2026, "worker-a", first._clock(), first.lease_duration)  # type: ignore[attr-defined]

    # Act / Assert
    with pytest.raises(SeasonCycleConflict):
        second.start(season=2026, trigger="scheduled")


def test_incomplete_official_results_marks_waiting_without_notification(session: Session) -> None:
    # Arrange
    session.add(Season(year=2026))
    session.commit()
    notices: list[str] = []
    service = _service(
        session,
        [],
        operations=CycleOperations(
            fantasy_snapshot=lambda _: None,
            official_results=lambda _: (_ for _ in ()).throw(
                IncompleteOfficialResultsError("race: expected 22 drivers")
            ),
            score_breakdown=lambda _: None,
            forecast_review=lambda _: None,
            backtest_cache=lambda _: None,
            next_forecasts=lambda _: None,
        ),
        notifier=notices.append,
    )

    # Act
    run = service.start(season=2026, trigger="scheduled")

    # Assert
    assert run.status == "waiting"
    assert (
        next(step for step in run.steps if step.step_name == "official_results").status == "waiting"
    )
    assert notices == []


def test_incomplete_results_stop_scan_before_later_rounds(session: Session) -> None:
    session.add(Season(year=2026))
    session.commit()
    calls: list[int] = []

    def results(round_number: int) -> None:
        calls.append(round_number)
        if round_number == 4:
            raise IncompleteOfficialResultsError("not published")

    operations = CycleOperations(
        fantasy_snapshot=lambda _: None,
        official_results=results,
        score_breakdown=lambda _: None,
        forecast_review=lambda _: None,
        backtest_cache=lambda _: None,
        next_forecasts=lambda _: None,
    )
    run = _service(session, [], planner=lambda: (4, 5), operations=operations).start(
        season=2026, trigger="scheduled"
    )

    assert run.status == "waiting"
    assert calls == [4]
    later = [step for step in run.steps if step.round_number == 5]
    assert later and all(step.status == "waiting" for step in later)


def test_network_failures_sleep_with_retry_schedule_then_notify_on_terminal_failure(
    session: Session,
) -> None:
    # Arrange
    session.add(Season(year=2026))
    session.commit()
    delays: list[int] = []
    notices: list[str] = []
    service = _service(
        session,
        [],
        operations=CycleOperations(
            fantasy_snapshot=lambda _: (_ for _ in ()).throw(ConnectionError("offline")),
            official_results=lambda _: None,
            score_breakdown=lambda _: None,
            forecast_review=lambda _: None,
            backtest_cache=lambda _: None,
            next_forecasts=lambda _: None,
        ),
        sleeper=delays.append,
        notifier=notices.append,
    )

    # Act
    run = service.start(season=2026, trigger="retry")

    # Assert
    assert run.status == "failed"
    assert delays == [5, 15, 45]
    assert len(notices) == 1
    step = next(step for step in run.steps if step.step_name == "fantasy_snapshot")
    assert step.error_kind == "network"
    assert step.retry_count == 3


def test_retry_does_not_repeat_succeeded_business_steps(session: Session) -> None:
    # Arrange
    session.add(Season(year=2026))
    session.commit()
    calls: list[tuple[str, int]] = []
    service = _service(session, calls)
    run = service.start(season=2026, trigger="manual")

    # Act
    resumed = service.retry(run.id)

    # Assert
    assert resumed.status == "succeeded"
    assert len(calls) == 6


def _service(
    session: Session,
    calls: list[tuple[str, int]],
    *,
    planner=lambda: (4,),
    operations: CycleOperations | None = None,
    sleeper=None,
    notifier=None,
    owner: str = "worker",
) -> SeasonCycleService:
    return SeasonCycleService(
        session=session,
        clock=lambda: datetime(2026, 8, 31, tzinfo=UTC),
        planner=planner,
        operations=operations or _operations(calls),
        owner_id=owner,
        sleeper=sleeper or (lambda _: None),
        notifier=notifier or (lambda _: None),
    )


def _operations(calls: list[tuple[str, int]]) -> CycleOperations:
    def record(name: str):
        return lambda round_number: calls.append((name, round_number))

    return CycleOperations(
        fantasy_snapshot=record("fantasy_snapshot"),
        official_results=record("official_results"),
        score_breakdown=record("score_breakdown"),
        forecast_review=record("forecast_review"),
        backtest_cache=record("backtest_cache"),
        next_forecasts=record("next_forecasts"),
    )
