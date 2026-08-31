from collections.abc import Callable
from datetime import datetime, timedelta
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.persistence.models import Season
from app.persistence.season_run_models import SeasonRunRecord, SeasonRunStepRecord
from app.persistence.season_run_repositories import (
    SeasonLeaseRepository,
    SeasonRunCreate,
    SeasonRunRepository,
    SeasonRunUpdate,
    SeasonStepCreate,
    SeasonStepUpdate,
)
from app.services.season_cycle_policy import (
    RETRY_DELAYS,
    STEP_NAMES,
    CycleOperations,
    SeasonCycleConflict,
)
from app.services.season_cycle_policy import (
    error_kind as _error_kind,
)
from app.services.season_cycle_policy import (
    error_outcome as _error_outcome,
)
from app.services.season_cycle_policy import (
    fingerprint as _fingerprint,
)
from app.services.season_cycle_policy import (
    merge_outcome as _merge_outcome,
)


class SeasonCycleService:
    lease_duration = timedelta(minutes=10)

    def __init__(
        self,
        *,
        session: Session,
        clock: Callable[[], datetime],
        planner: Callable[[], tuple[int, ...]],
        operations: CycleOperations,
        owner_id: str | None = None,
        sleeper: Callable[[int], None],
        notifier: Callable[[str], None],
    ) -> None:
        self._runs = SeasonRunRepository(session)
        self._leases = SeasonLeaseRepository(session)
        self._session = session
        self._clock, self._planner, self._operations = clock, planner, operations
        self._owner_id = owner_id or str(uuid4())
        self._sleeper, self._notifier = sleeper, notifier

    def start(self, season: int, trigger: str) -> SeasonRunRecord:
        self._acquire(season)
        run = self._runs.create_run(
            SeasonRunCreate(
                season=season,
                round_number=None,
                status="running",
                trigger=trigger,
                started_at=self._clock(),
                input_fingerprint=_fingerprint(season),
            )
        )
        return self._execute(run, season)

    def retry(self, run_id: int) -> SeasonRunRecord:
        run = self._runs.get_run(run_id)
        if run is None:
            raise LookupError("season run not found")
        season = self._session.scalar(select(Season.year).where(Season.id == run.season_id))
        if season is None:
            raise LookupError("season not found")
        self._acquire(season)
        self._runs.update_run(SeasonRunUpdate(run_id=run.id, status="running", error=None))
        return self._execute(run, season)

    def get(self, run_id: int) -> SeasonRunRecord | None:
        return self._runs.get_run(run_id)

    def _acquire(self, season: int) -> None:
        if not self._leases.acquire(season, self._owner_id, self._clock(), self.lease_duration):
            raise SeasonCycleConflict("another season cycle is running")

    def _execute(self, run: SeasonRunRecord, season: int) -> SeasonRunRecord:
        outcome = "succeeded"
        message = None
        for round_number in self._planner():
            result, error = self._run_round(run, round_number, season)
            outcome, message = _merge_outcome(outcome, result, message, error)
        self._finish(run.id, outcome, message)
        self._leases.release(season, self._owner_id)
        self._session.expire_all()
        return self._runs.get_run(run.id) or run

    def _run_round(
        self, run: SeasonRunRecord, round_number: int, season: int
    ) -> tuple[str, str | None]:
        for name in STEP_NAMES:
            step = self._step(run, round_number, name)
            if step.status == "succeeded":
                continue
            result, message = self._run_step(step, name, round_number, season)
            if result != "succeeded":
                return result, message
        return "succeeded", None

    def _step(self, run: SeasonRunRecord, round_number: int, name: str) -> SeasonRunStepRecord:
        existing = next(
            (
                item
                for item in run.steps
                if item.round_number == round_number and item.step_name == name
            ),
            None,
        )
        if existing is not None:
            return existing
        return self._runs.create_step(
            SeasonStepCreate(
                run_id=run.id,
                round_number=round_number,
                name=name,
                status="running",
                started_at=self._clock(),
            )
        )

    def _run_step(
        self, step: SeasonRunStepRecord, name: str, round_number: int, season: int
    ) -> tuple[str, str | None]:
        for retry_count in range(len(RETRY_DELAYS) + 1):
            try:
                self._operations.for_name(name)(round_number)
            except Exception as error:
                outcome = _error_outcome(error)
                if outcome != "retrying" or retry_count == len(RETRY_DELAYS):
                    return self._save_error(step, outcome, error, retry_count)
                self._save_retry(step, error, retry_count + 1)
                self._renew(season)
                self._sleeper(RETRY_DELAYS[retry_count])
                continue
            self._runs.update_step(
                SeasonStepUpdate(step_id=step.id, status="succeeded", finished_at=self._clock())
            )
            return "succeeded", None
        raise AssertionError("retry loop must return")

    def _save_retry(self, step: SeasonRunStepRecord, error: Exception, count: int) -> None:
        self._runs.update_step(
            SeasonStepUpdate(
                step_id=step.id,
                status="retrying",
                error=str(error),
                error_kind="network",
                retry_count=count,
                next_retry_at=self._clock() + timedelta(minutes=RETRY_DELAYS[count - 1]),
            )
        )

    def _save_error(
        self, step: SeasonRunStepRecord, outcome: str, error: Exception, count: int
    ) -> tuple[str, str]:
        status, kind = (
            ("waiting", "incomplete") if outcome == "waiting" else ("failed", _error_kind(error))
        )
        self._runs.update_step(
            SeasonStepUpdate(
                step_id=step.id,
                status=status,
                error=str(error),
                error_kind=kind,
                retry_count=count,
                finished_at=self._clock(),
            )
        )
        return status, str(error)

    def _renew(self, season: int) -> None:
        self._leases.acquire(season, self._owner_id, self._clock(), self.lease_duration)

    def _finish(self, run_id: int, outcome: str, error: str | None) -> None:
        retry_count = len(RETRY_DELAYS) if outcome == "failed" else 0
        self._runs.update_run(
            SeasonRunUpdate(
                run_id=run_id,
                status=outcome,
                error=error,
                retry_count=retry_count,
                finished_at=self._clock(),
            )
        )
        if outcome == "failed":
            self._notifier(error or "season cycle failed")
