from collections.abc import Callable
from datetime import datetime, timedelta

from app.persistence.season_run_models import SeasonRunStepRecord
from app.persistence.season_run_repositories import (
    SeasonRunRepository,
    SeasonRunUpdate,
    SeasonStepUpdate,
)
from app.services.season_cycle_policy import (
    RETRY_DELAYS,
    CycleOperations,
    SkipCycleStep,
    error_kind,
    error_outcome,
    safe_error,
)
from app.services.season_lease_heartbeat import LeaseHeartbeat, LeaseLostError


class CycleStepExecutor:
    def __init__(
        self,
        *,
        runs: SeasonRunRepository,
        clock: Callable[[], datetime],
        operations: CycleOperations,
        renew: Callable[[int, int], None],
        sleeper: Callable[[int], None],
        guard: Callable[[int], LeaseHeartbeat],
    ) -> None:
        self.runs, self.clock, self.operations = runs, clock, operations
        self.renew, self.sleeper = renew, sleeper
        self.guard = guard

    def execute(self, step: SeasonRunStepRecord, season: int) -> tuple[str, str | None]:
        for count in range(len(RETRY_DELAYS) + 1):
            self.renew(season, 0)
            try:
                with self.guard(season):
                    self.runs.update_run(
                        SeasonRunUpdate(run_id=step.season_run_id, status="running")
                    )
                    self.runs.update_step(SeasonStepUpdate(step_id=step.id, status="running"))
                    try:
                        self.operations.for_name(step.step_name)(step.round_number)
                    except SkipCycleStep:
                        self._complete(step, "skipped")
                    else:
                        self._complete(step, "succeeded")
            except LeaseLostError:
                raise
            except Exception as error:
                if error_outcome(error) == "retrying" and count < len(RETRY_DELAYS):
                    with self.guard(season):
                        delay = self._record_wait(step, error, count + 1)
                    self.renew(season, delay)
                    self.sleeper(delay)
                    continue
                with self.guard(season):
                    return self._failed(step, error)
            return "succeeded", None
        raise AssertionError("retry loop must return")

    def _complete(self, step: SeasonRunStepRecord, status: str) -> None:
        self.runs.update_step(
            SeasonStepUpdate(step_id=step.id, status=status, finished_at=self.clock())
        )

    def _record_wait(self, step: SeasonRunStepRecord, error: Exception, count: int) -> int:
        delay = RETRY_DELAYS[count - 1]
        self.runs.update_step(
            SeasonStepUpdate(
                step_id=step.id,
                status="retrying",
                error=safe_error(error),
                error_kind="network",
                retry_count=step.retry_count + 1,
                next_retry_at=self.clock() + timedelta(minutes=delay),
            )
        )
        self.runs.update_run(
            SeasonRunUpdate(
                run_id=step.season_run_id,
                status="retrying",
                next_retry_at=self.clock() + timedelta(minutes=delay),
            )
        )
        return delay

    def _failed(self, step: SeasonRunStepRecord, error: Exception) -> tuple[str, str]:
        status = "waiting" if error_outcome(error) == "waiting" else "failed"
        kind = "incomplete" if status == "waiting" else error_kind(error)
        message = safe_error(error)
        self.runs.update_step(
            SeasonStepUpdate(
                step_id=step.id,
                status=status,
                error=message,
                error_kind=kind,
                finished_at=self.clock(),
            )
        )
        return status, message
